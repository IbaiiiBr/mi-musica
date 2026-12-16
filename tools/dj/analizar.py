"""Analiza cada cancion descargada para poder mezclarla como un DJ.

Para cada musica/<videoId>.m4a guarda data/analisis/<videoId>.json con:
  - bpm y rejilla de pulsos (ajuste lineal: las producciones van a tempo fijo)
  - fase del compas (donde cae el "1") y limites de seccion (en compases)
  - tonalidad (Krumhansl) y su codigo Camelot
  - volumen (RMS dB) por compas
  - "mejor parte": inicio en el compas mas repetido y con mas energia (estribillo)

Uso: python -X utf8 -I tools/dj/analizar.py [videoId ...]
"""
import json
import subprocess
import sys
from pathlib import Path

import librosa
import numpy as np
import scipy.ndimage as ndi
import scipy.signal as sig

RAIZ = Path(__file__).resolve().parents[2]
MUSICA = RAIZ / "musica"
SALIDA = RAIZ / "data" / "analisis"
SALIDA.mkdir(parents=True, exist_ok=True)
SR = 22050

MAYOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MENOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Camelot: numero por tonica (mayor = B, menor = A)
CAM_MAYOR = {0: 8, 7: 9, 2: 10, 9: 11, 4: 12, 11: 1, 6: 2, 1: 3, 8: 4, 3: 5, 10: 6, 5: 7}
CAM_MENOR = {9: 8, 4: 9, 11: 10, 6: 11, 1: 12, 8: 1, 3: 2, 10: 3, 5: 4, 0: 5, 7: 6, 2: 7}


def cargar(ruta):
    """Decodifica con ffmpeg a mono 22050 Hz (librosa no lee m4a sin backend)."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ruta), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def _afinar(o, tt, dur, per, t0):
    """Ajusta periodo y origen: desfase en ventanas de 12 s (modulo medio pulso, porque el
    contratiempo del reggaeton es muy fuerte) y recta de ajuste. Devuelve (per, t0, residuo_s)."""
    res = 1.0
    for _ in range(4):
        semi = per / 2
        d = np.linspace(-semi / 2, semi / 2, 121)
        cs, ds, ws = [], [], []
        for w0 in np.arange(5, dur - 15, 12):
            k = np.arange(np.ceil((w0 - t0) / per), np.floor((w0 + 12 - t0) / per))
            g = t0 + k * per
            s = np.array([(np.interp(g + x, tt, o) + np.interp(g + x + semi, tt, o)).mean() for x in d])
            if s.max() <= 0:
                continue
            cs.append(w0 + 6)
            ds.append(d[int(np.argmax(s))])
            ws.append(s.max() / (np.median(s) + 1e-9))
        if len(ds) < 4:
            return per, t0, 1.0
        ds = np.unwrap(np.array(ds) * 2 * np.pi / semi) * semi / (2 * np.pi)
        cs, ws = np.array(cs), np.array(ws)
        b, a = np.polyfit(cs, ds, 1, w=ws)
        res = float(np.percentile(np.abs(ds - (a + b * cs)), 80))
        t0 = t0 + a + b * t0
        per = per * (1 + b)
    return per, t0, res


def _nitidez(o, tt, dur, per, t0):
    """Lo bien que caen los golpes en la rejilla (solo pulsos): pico frente a mediana de desfases."""
    d = np.linspace(-per / 2, per / 2, 61)
    vals = []
    for w0 in np.arange(5, dur - 15, 12):
        k = np.arange(np.ceil((w0 - t0) / per), np.floor((w0 + 12 - t0) / per))
        g = t0 + k * per
        s = np.array([np.interp(g + x, tt, o).mean() for x in d])
        c = s[len(d) // 2 - 2:len(d) // 2 + 3].max()  # en la rejilla (+-2 pasos)
        vals.append(c / (np.median(s) + 1e-9))
    return float(np.median(vals)) if vals else 0.0


def rejilla(y):
    """Tempo y pulsos. Prueba varios multiplos del tempo inicial (el dembow engana al detector
    con 2/3 o 3/4) y se queda con el que mejor encaja. Devuelve (periodo_s, t0, bpm, ajuste_ok)."""
    oenv = librosa.onset.onset_strength(y=y, sr=SR, hop_length=256)
    _, beats = librosa.beat.beat_track(onset_envelope=oenv, sr=SR, hop_length=256,
                                       start_bpm=96, tightness=120, units="time")
    beats = np.asarray(beats)
    if len(beats) < 16:
        return None
    per0 = float(np.median(np.diff(beats)))
    idx = np.round((beats - beats[0]) / per0)
    (per0, t00), *_ = np.linalg.lstsq(np.vstack([idx, np.ones_like(idx)]).T, beats, rcond=None)
    hop = 128
    o = librosa.onset.onset_strength(y=y, sr=SR, hop_length=hop)
    tt = np.arange(len(o)) * hop / SR
    dur = len(y) / SR
    candidatos = []
    for m in (1, 0.5, 2, 2 / 3, 3 / 2, 3 / 4, 4 / 3):
        bpm = 60 / per0 * m
        if not 70 <= bpm <= 150:
            continue
        per, t0, res = _afinar(o, tt, dur, 60 / bpm, t00)
        candidatos.append((_nitidez(o, tt, dur, per, t0) - (0.0 if res < 0.02 else 0.5), per, t0, res, m))
    candidatos.sort(key=lambda c: -c[0])
    _, per, t0, res, _ = candidatos[0]
    ok = res < 0.02
    # golpe o contratiempo: el bombo (graves) cae en el pulso
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    fq = librosa.fft_frequencies(sr=SR, n_fft=2048)
    kick = np.maximum(0, np.diff(S[fq < 130].sum(0), prepend=0))
    g = t0 + np.arange(0, int((dur - t0) / per)) * per
    if np.interp(g + per / 2, tt, kick).mean() > np.interp(g, tt, kick).mean():
        t0 += per / 2
    t0 = t0 - np.floor(t0 / per) * per  # primer pulso >= 0
    return float(per), float(t0), float(60 / per), bool(ok)


def caracteristicas_por_pulso(y, per, t0, n):
    hop = 512
    chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=SR, hop_length=hop, n_mfcc=13)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    graves = S[freqs < 150].sum(axis=0)
    frames = librosa.time_to_frames(t0 + np.arange(n + 1) * per, sr=SR, hop_length=hop)
    frames = np.clip(frames, 0, chroma.shape[1] - 1)
    sync = lambda X: librosa.util.sync(X, frames, aggregate=np.mean)[..., :n]  # noqa: E731
    return sync(chroma), sync(mfcc), sync(rms[None])[0], sync(graves[None])[0]


def novedad(F, k):
    """Novedad tipo Foote sobre matriz de autosimilitud (F: dims x tiempo)."""
    Fn = F / (np.linalg.norm(F, axis=0, keepdims=True) + 1e-9)
    Ssm = Fn.T @ Fn
    g = sig.windows.gaussian(2 * k, k / 2)
    ker = np.outer(g, g) * np.kron([[1, -1], [-1, 1]], np.ones((k, k)))
    n = Ssm.shape[0]
    P = np.pad(Ssm, k, mode="edge")
    nov = np.array([(P[i:i + 2 * k, i:i + 2 * k] * ker).sum() for i in range(n)])
    return np.maximum(nov, 0), Ssm


def tonalidad(chroma):
    c = chroma.mean(axis=1)
    mejor = None
    for t in range(12):
        for modo, perfil in (("mayor", MAYOR), ("menor", MENOR)):
            r = np.corrcoef(c, np.roll(perfil, t))[0, 1]
            if mejor is None or r > mejor[0]:
                mejor = (r, t, modo)
    r, t, modo = mejor
    cam = f"{CAM_MAYOR[t]}B" if modo == "mayor" else f"{CAM_MENOR[t]}A"
    return {"tonica": NOTAS[t], "modo": modo, "camelot": cam, "confianza": round(float(r), 3)}


_MODELO = None


def pulsos_ia(y):
    """Pulsos y compases del modelo "Beat This!" (CPJKU, ISMIR 2024), en segundos."""
    global _MODELO
    if _MODELO is None:
        from beat_this.inference import Audio2Beats
        _MODELO = Audio2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    b, d = _MODELO(y, SR)
    return np.asarray(b), np.asarray(d)


def concordancia(b, per, t0):
    ang = 2 * np.pi * (((b - t0) / per) % 1)
    z = np.mean(np.exp(1j * ang))
    return float(np.abs(z)), float(np.angle(z) / (2 * np.pi))


def corregir_con_ia(y, per, t0):
    """Usa el modelo para (0) rehacer el tempo si no coincide con el suyo, (1) golpe/contratiempo
    y (2) cual de los 4 tiempos es el "1". Devuelve (per, t0, fase o None, info)."""
    b, d = pulsos_ia(y)
    info = {"ia_pulsos": int(len(b)), "ia_compases": int(len(d))}
    if len(b) > 16:
        info["ia_bpm"] = round(float(60 / np.median(np.diff(b))), 2)
        conc, _ = concordancia(b, per, t0)
        if conc < 0.5:
            # mi tempo no cuadra con el del modelo: afinar partiendo del suyo
            hop = 128
            o = librosa.onset.onset_strength(y=y, sr=SR, hop_length=hop)
            tt = np.arange(len(o)) * hop / SR
            per2, t02, _ = _afinar(o, tt, len(y) / SR, float(np.median(np.diff(b))), float(b[0]))
            conc2, _ = concordancia(b, per2, t02)
            info["tempo_rehecho_con_ia"] = conc2 > conc
            if conc2 > conc:
                per, t0 = per2, t02 - np.floor(t02 / per2) * per2
    if len(b) > 16:
        # desfase circular de sus pulsos respecto a mi rejilla (en fraccion de pulso)
        ang = 2 * np.pi * (((b - t0) / per) % 1)
        m = np.angle(np.mean(np.exp(1j * ang))) / (2 * np.pi)
        conc = float(np.abs(np.mean(np.exp(1j * ang))))
        info.update({"ia_desfase_pulso": round(float(m), 3), "ia_concordancia": round(conc, 3)})
        if conc > 0.5 and abs(abs(m) - 0.5) < 0.15:
            t0 = (t0 + per / 2) % per  # mis pulsos estaban en el contratiempo
            info["ia_media_vuelta"] = True
    info["periodo_final"] = per
    fase = None
    if len(d) > 8:
        votos = np.bincount(np.round(((d - t0) / per) % 4).astype(int) % 4, minlength=4)
        orden = np.argsort(votos)[::-1]
        info["ia_votos_1"] = votos.tolist()
        if votos[orden[0]] >= 0.5 * votos.sum() and votos[orden[0]] >= 1.5 * votos[orden[1]]:
            fase = int(orden[0])
    return per, t0, fase, info


def analizar(vid):
    ruta = next(MUSICA.glob(f"{vid}.*"), None)
    if ruta is None:
        return None
    y = cargar(ruta)
    dur = len(y) / SR
    rj = rejilla(y)
    if rj is None:
        return {"id": vid, "error": "sin pulsos"}
    per, t0, bpm, ajuste_ok = rj
    per, t0, fase_ia, info_ia = corregir_con_ia(y, per, t0)
    bpm = 60 / per
    n = int((dur - t0) / per)
    chroma, mfcc, rms, graves = caracteristicas_por_pulso(y, per, t0, n)

    # fase del compas: los cambios de armonia/timbre caen en el "1"
    cambio = np.r_[0, np.linalg.norm(np.diff(chroma, axis=1), axis=0)] \
        + 0.5 * np.r_[0, np.linalg.norm(np.diff(mfcc, axis=1), axis=0)] / (np.std(mfcc) + 1e-9)
    puntos = [cambio[f::4].mean() for f in range(4)]
    fase = fase_ia if fase_ia is not None else int(np.argmax(puntos))
    # por compases (4 pulsos)
    nb = (n - fase) // 4
    b0 = fase
    bar = lambda X: X[..., b0:b0 + nb * 4].reshape(*X.shape[:-1], nb, 4).mean(-1)  # noqa: E731
    cb, mb, rb, gb = bar(chroma), bar(mfcc), bar(rms), bar(graves)
    feats = np.vstack([cb / (cb.max() + 1e-9), (mb - mb.mean(1, keepdims=True)) / (mb.std(1, keepdims=True) + 1e-9) * 0.3])
    nov, Ssm = novedad(feats, 4)
    picos, _ = sig.find_peaks(nov, distance=4, height=np.percentile(nov, 60))
    limites = sorted(set([0] + [int(p) for p in picos] + [nb]))

    # repeticion: cuanto se parece un bloque de 8 compases a otro lugar de la cancion
    W = 8
    rep = np.zeros(nb)
    for s in range(nb - W):
        mejor = 0.0
        for s2 in range(nb - W):
            if abs(s2 - s) < W:
                continue
            mejor = max(mejor, np.mean([Ssm[s + j, s2 + j] for j in range(W)]))
        rep[s] = mejor
    db = 20 * np.log10(rb + 1e-6)
    energia = ndi.uniform_filter1d(db, W, origin=-(W // 2))
    gr = ndi.uniform_filter1d(gb, W, origin=-(W // 2))
    norm = lambda v: (v - v.min()) / (np.ptp(v) + 1e-9)  # noqa: E731
    puntos = 0.45 * norm(rep) + 0.4 * norm(energia) + 0.15 * norm(gr)
    # candidatos: limites de seccion o multiplos de 4 compases, ni intro ni final
    seg_bar = 4 * per
    validos = [s for s in range(nb - 16)
               if s * seg_bar + t0 + fase * per > 8 and (s in limites or s % 4 == 0)]
    if not validos:
        validos = [0]
    prefer = np.array([puntos[s] + (0.08 if s in limites else 0) for s in validos])
    mejor_inicio = int(validos[int(np.argmax(prefer))])

    return {
        "id": vid,
        "duracion": round(dur, 3),
        "bpm": round(bpm, 3),
        "periodo": per,
        "t0": t0,
        "ajuste_ok": ajuste_ok,
        "fase_compas": fase,
        "fase_fuente": "ia" if fase_ia is not None else "armonia",
        **info_ia,
        "primer_compas": t0 + fase * per,
        "n_compases": int(nb),
        "limites": limites,
        "db_compas": [round(float(v), 2) for v in db],
        "repeticion": [round(float(v), 3) for v in rep],
        "tonalidad": tonalidad(chroma),
        "estribillo_compas": mejor_inicio,
        "estribillo_s": round(t0 + fase * per + mejor_inicio * 4 * per, 3),
    }


def main():
    ids = sys.argv[1:] or sorted(p.stem for p in MUSICA.glob("*.m4a"))
    for vid in ids:
        f = SALIDA / f"{vid}.json"
        if f.exists() and len(sys.argv) == 1:
            continue
        try:
            r = analizar(vid)
        except Exception as e:  # noqa: BLE001
            r = {"id": vid, "error": repr(e)}
        if r is None:
            continue
        f.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        print(vid, r.get("bpm"), r.get("tonalidad", {}).get("camelot"),
              "estribillo", r.get("estribillo_s"), "/", r.get("duracion"), r.get("error", ""), flush=True)


if __name__ == "__main__":
    main()
