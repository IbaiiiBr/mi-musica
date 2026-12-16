"""Prueba del modo fiesta: mezclas LARGAS con voces separadas (Demucs) y curvas de volumen.

Cada transicion (B sale, C entra), alineada a frases de compases:
  - De C solo entra la MUSICA (sin su voz): primero los agudos, luego los medios y, a mitad de la
    mezcla, cambio de graves en 1 pulso (los graves de B salen y entran los de C).
  - B sigue cantando sobre la base nueva; su musica se va apagando por bandas (medios y agudos).
  - La voz de C entra en su estribillo, justo cuando acaba la mezcla.
  - Estilo "caida": en el ultimo pulso antes del estribillo casi todo se recorta y entra C de golpe.
Todo a tempo de B durante la mezcla (C estirado sin cambiar el tono); despues C va a su tempo.

Uso: python -X utf8 -I tools/dj/demo_fiesta.py
Salida: mezclas/demo_fiesta.m4a + .json (no se sube a ningun sitio)
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import scipy.signal as sig
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezclar as M  # noqa: E402
from mezclar import SR, Cancion, ajustar_largo, desfase_golpes, eco, estirar, rampa  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CANCIONES = [("La Zona", 16, "larga"), ("Taki Taki", 8, "larga"), ("Bandolera", 8, "caida"), ("Candy", None, None)]
LP180 = sig.butter(4, 180, "lowpass", fs=SR, output="sos")
LP2500 = sig.butter(4, 2500, "lowpass", fs=SR, output="sos")
_MODELO = None


def separar(x):
    """(voz, musica) con htdemucs. x: (n, 2) float32 a 44.1 kHz."""
    global _MODELO
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    if _MODELO is None:
        _MODELO = get_model("htdemucs")
        _MODELO.eval()
    with torch.no_grad():
        out = apply_model(_MODELO, torch.from_numpy(x.T.copy())[None], device="cpu", split=True,
                          overlap=0.25, progress=False)[0].numpy()
    voz = out[_MODELO.sources.index("vocals")].T
    return voz.astype(np.float32), (x - voz).astype(np.float32)  # la musica = todo menos la voz


def bandas(x):
    lo = sig.sosfiltfilt(LP180, x, axis=0)
    hi = x - sig.sosfiltfilt(LP2500, x, axis=0)
    return lo.astype(np.float32), (x - lo - hi).astype(np.float32), hi.astype(np.float32)


def sube(x, a, b):
    """0 antes de a, 1 despues de b, curva de igual potencia entre medias."""
    return np.sin(np.pi / 2 * np.clip((x - a) / max(1e-9, b - a), 0, 1)).astype(np.float32)


def baja(x, a, b):
    return np.cos(np.pi / 2 * np.clip((x - a) / max(1e-9, b - a), 0, 1)).astype(np.float32)


def transicion(B, C, L, estilo):
    """Devuelve (audio de la mezcla, continuacion estirada de C para fundir con su cuerpo)."""
    cola = B.trozo(B.bar_t(B.s + B.nb - L), B.bar_t(B.s + B.nb))
    n = len(cola)
    tempo = C.per / B.per
    pad = C.per
    for intento in range(2):
        crudo = C.trozo(C.bar_t(C.s - L) - pad, C.bar_t(C.s) + pad)
        est = estirar(crudo, tempo)
        po = int(round(pad * SR / tempo))
        intro = ajustar_largo(est[po:], n)
        if intento == 0:
            l = desfase_golpes(cola, intro, B.per)
            if l == 0.0:
                break
            C.desp += l * tempo
    fundido = est[po + n:po + n + int(0.025 * SR)].copy()
    vb, mb = separar(cola)
    vc, mc = separar(intro)
    x = np.arange(n) / n
    p = 1 / (4 * L)  # un pulso en fraccion de la mezcla
    mitad = 0.5
    # entrante (solo musica, por bandas)
    c_hi, c_mid = sube(x, 0, 0.25), sube(x, 0.25, mitad)
    c_lo = sube(x, mitad, mitad + p)
    c_voz = sube(x, 1 - p, 1)  # solo el ultimo pulso: por si la frase empieza un poco antes
    # saliente
    b_lo = baja(x, mitad, mitad + p)
    b_mid = baja(x, mitad, 1 - p)
    b_hi = baja(x, mitad + 0.125, 1 - p)
    b_voz = baja(x, 1 - p, 1)
    blo, bmid, bhi = bandas(mb)
    clo, cmid, chi = bandas(mc)
    sal = blo * b_lo[:, None] + bmid * b_mid[:, None] + bhi * b_hi[:, None] + vb * b_voz[:, None]
    ent = clo * c_lo[:, None] + cmid * c_mid[:, None] + chi * c_hi[:, None] + vc * c_voz[:, None]
    if estilo == "caida":
        # ultimo pulso: se recortan graves y voz de B y baja todo; despues entra C entero de golpe
        k = int(np.argmax(x >= 1 - p))
        m = int(0.01 * SR)  # 10 ms de fundido para que el recorte no chasquee
        hueco = (cmid[k:] + chi[k:]) * 0.6
        # eco del ultimo pulso de B (sin graves) para que la bajada no se quede vacia
        nb = len(hueco)
        golpe = cola[max(0, k - nb):k]
        golpe = (golpe - sig.sosfiltfilt(LP180, golpe, axis=0)).astype(np.float32)
        golpe = np.vstack([golpe, np.zeros((nb - len(golpe), 2), np.float32)])[:nb]
        hueco = hueco + golpe * rampa(nb, 0.55, 0.15)[:, None]
        r = rampa(m, 1, 0)[:, None]
        ent[k:k + m] = ent[k:k + m] * r + hueco[:m] * (1 - r)
        ent[k + m:] = hueco[m:]
        sal[k:k + m] *= r
        sal[k + m:] = 0
    return sal + ent, fundido


def main():
    G = {g["t"]: g for g in json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))}
    canc = []
    for t, _, _ in CANCIONES:
        k = next(x for x in G if x.startswith(t))
        canc.append(Cancion(G[k], 60))
    salida = RAIZ / "mezclas" / "demo_fiesta.m4a"
    temporal = RAIZ / "mezclas" / "demo_fiesta.tmp.m4a"
    trozos, capitulos = [], []
    escrito = 0

    def escribir(a):
        nonlocal escrito
        trozos.append(a.astype(np.float32))
        escrito += len(a)

    fundido = None
    for k, B in enumerate(canc):
        L, estilo = CANCIONES[k][1], CANCIONES[k][2]
        if k == 0:
            capitulos.append({"inicio": 0.0})
            intro = B.trozo(B.bar_t(B.s - 4), B.bar_t(B.s))
            m = int(4 * B.per * SR)
            intro[:m] *= rampa(m, 0, 1)[:, None]
            escribir(intro)
        capitulos[-1]["dominante"] = escrito / SR
        fin = B.bar_t(B.s + B.nb - L) if L else B.bar_t(B.s + B.nb)
        cuerpo = B.trozo(B.bar_t(B.s), fin)
        if fundido is not None:
            m = min(len(cuerpo), len(fundido))
            r = rampa(m, 0, 1)[:, None]
            cuerpo[:m] = cuerpo[:m] * r + fundido[:m] * (1 - r)
        escribir(cuerpo)
        if L:
            C = canc[k + 1]
            mez, fundido = transicion(B, C, L, estilo)
            capitulos.append({"inicio": escrito / SR})
            escribir(mez)
            print(f"{B.e['t'][:20]} -> {C.e['t'][:20]}: mezcla {L} compases ({L * 4 * B.per:.0f} s), estilo {estilo}, "
                  f"empieza en {capitulos[-1]['inicio'] / 60:.0f}:{capitulos[-1]['inicio'] % 60:04.1f}")
        else:
            cola = B.trozo(B.bar_t(B.s + B.nb) - B.per, B.bar_t(B.s + B.nb))
            f = eco(cola, B.per, int(round(16 * B.per * SR)))
            f *= rampa(len(f), 1, 0)[:, None]
            escribir(f)
        B.soltar()
    audio = np.vstack(trozos)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-af", "alimiter=limit=0.89:attack=5:release=60:level=false", "-c:a", "aac", "-b:a", "192k",
                    str(temporal)], input=np.clip(audio, -4, 4).tobytes(), check=True)
    lista = [{"n": i + 1, "videoId": B.e["videoId"], "t": B.e["t"], "a": B.e["a"], "genero": B.e["genero"],
              "anio": B.e["anio"], "bpm": round(B.an["bpm"], 1), "inicio": round(c["inicio"], 3),
              "dominante": round(c["dominante"], 3), "entrada": "mezcla" if i else "inicio"}
             for i, (B, c) in enumerate(zip(canc, capitulos))]
    sesion = {"nombre": "demo_fiesta", "version": "prueba", "duracion": round(escrito / SR, 3), "canciones": lista}
    (RAIZ / "mezclas" / "demo_fiesta.json").write_text(json.dumps(sesion, ensure_ascii=False, indent=1),
                                                       encoding="utf-8")
    M.incrustar_lista(temporal, salida, sesion)
    temporal.unlink()
    print(f"listo: {salida.name} {escrito / SR / 60:.1f} min")


if __name__ == "__main__":
    main()
