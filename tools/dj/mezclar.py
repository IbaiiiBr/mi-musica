"""Renderiza la sesion DJ completa en un solo archivo de audio + lista de canciones.

Entrada: data/sesion_orden.json, data/analisis/<id>.json, musica/<id>.m4a
Salida:  mezclas/<nombre>.m4a  y  mezclas/<nombre>.json (capitulos: donde empieza cada cancion)

Cada cancion suena su "mejor parte" (desde el estribillo, ~1 minuto, cortado en compases).
Transiciones:
  mezcla : tempos compatibles (+-6%). Los 8 compases previos al estribillo de la entrante
           suenan (ajustados al tempo de la saliente con rubberband) bajo los 8 ultimos de la
           saliente; graves cortados en la entrante e intercambio de graves a mitad de frase.
           El estribillo de la entrante cae justo cuando acaba la frase de la saliente.
  eco    : tempos incompatibles. Ultimo compas de la saliente con filtro que sube (tension),
           la entrante entra de golpe en su estribillo y la saliente se va en eco al ritmo.
  seco   : corte en el "1" con un eco corto (golpe tipico de sesion de reggaeton).
Nunca hay silencio: siempre suena algo de una u otra.

Uso: python -X utf8 -I tools/dj/mezclar.py [--n 8] [--nombre sesion] [--seg 60]
"""
import argparse
import json
import os
import random
import subprocess
from pathlib import Path

import librosa
import numpy as np
import scipy.signal as sig

RAIZ = Path(__file__).resolve().parents[2]
SR = 44100
OBJ_DB = -15.0  # volumen objetivo (RMS de la parte que suena)
LO_SOS = sig.butter(4, 180, "lowpass", fs=SR, output="sos")
LO800_SOS = sig.butter(2, 800, "lowpass", fs=SR, output="sos")


def decodificar(ruta):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-ac", "2", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).reshape(-1, 2).copy()


def estirar(x, tempo):
    """Cambia la velocidad sin cambiar el tono (rubberband). tempo>1 = mas rapido."""
    if abs(tempo - 1) < 1e-4:
        return x
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
         "-af", f"rubberband=tempo={tempo:.6f}:transients=crisp:detector=percussive:pitchq=quality",
         "-f", "f32le", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).reshape(-1, 2).copy()


def ajustar_largo(x, n):
    if len(x) >= n:
        return x[:n]
    return np.vstack([x, np.zeros((n - len(x), 2), np.float32)])


def graves(x):
    return sig.sosfiltfilt(LO_SOS, x, axis=0).astype(np.float32)


def rampa(n, a, b, curva="cos"):
    t = np.linspace(0, 1, n, dtype=np.float32)
    if curva == "cos":
        t = 0.5 - 0.5 * np.cos(np.pi * t)
    return a + (b - a) * t


class Cancion:
    def __init__(self, entrada, seg_obj):
        self.e = entrada
        an = json.loads((RAIZ / f"data/analisis/{entrada['videoId']}.json").read_text(encoding="utf-8"))
        self.an = an
        self.per = an["periodo"]
        self.fb = an["primer_compas"]
        self.audio = None
        self.desp = 0.0  # correccion de fase (s) decidida al mezclar con la anterior
        self.d_in = self.d_out = 0.0  # correccion local (IA) en la entrada y en la salida
        dur = an["duracion"]
        bar_s = 4 * self.per
        self.s = an["estribillo_compas"]
        # largo del cuerpo: el elegido por elegir_parte.py (acaba en frase) o ~seg_obj
        nb = an.get("cuerpo_compases") or max(12, int(round(seg_obj / bar_s / 4)) * 4)
        if entrada.get("parte") == 2 and "estribillo2_compas" in an:  # segunda vez: otra parte
            self.s, nb = an["estribillo2_compas"], an["cuerpo2_compases"]
        # que quepa en la cancion (dejando 1 s al final); aqui aun sin correccion local
        self.nb = nb
        while self.bar_t(self.s + self.nb) > dur - 1 and self.nb > 12:
            self.nb -= 4
        while self.bar_t(self.s + self.nb) > dur - 1 and self.s > 0:
            self.s -= 1
        nb = self.nb
        # la rejilla es una recta para toda la cancion; en el tramo exacto de entrada y de salida
        # se cuadra con los golpes que oye la IA (tempo no del todo constante, compas desplazado)
        fg = RAIZ / f"data/cache/golpes_ia_{entrada['videoId']}.json"
        self.ia = json.loads(fg.read_text(encoding="utf-8")) if fg.exists() else None
        self.nota_local = []
        if self.ia:
            self.d_in = self.ajuste_local(self.fb + self.s * bar_s, "entrada")
            self.d_out = self.ajuste_local(self.fb + (self.s + nb) * bar_s, "salida")
        fl = RAIZ / f"data/cache/lrcdj_{entrada['videoId']}.json"
        letra = json.loads(fl.read_text(encoding="utf-8")) if fl.exists() else None
        self.lineas = [t for t, _ in (letra or {}).get("lineas") or []]

    def voz(self, t0, t1):
        """Fraccion de [t0, t1] (tiempo de la cancion) en la que se esta cantando (segun la letra)."""
        if not self.lineas:
            return 0.6  # sin letra: suponemos que puede haber voz
        cubierto = 0.0
        for i, a in enumerate(self.lineas):
            b = min(self.lineas[i + 1] if i + 1 < len(self.lineas) else a + 5, a + 5)
            cubierto += max(0.0, min(b, t1) - max(a, t0))
        return cubierto / max(1e-6, t1 - t0)

    def ajuste_local(self, t, donde):
        """Desplazamiento (s) que cuadra la rejilla con los golpes de la IA alrededor de t."""
        per, bar = self.per, 4 * self.per
        b = np.array(self.ia["b"])
        b = b[(b > t - 20) & (b < t + 10)]
        if len(b) < 10:
            return 0.0
        z = np.exp(2j * np.pi * (b - self.fb) / per)
        R = float(np.abs(z.mean()))
        if R < 0.6:  # la IA tampoco ve un pulso claro aqui: no tocar
            self.nota_local.append(f"{donde}: sin pulso claro (R {R:.2f})")
            return 0.0
        off = float(np.angle(z.mean()) / (2 * np.pi) * per)  # entre -per/2 y +per/2
        # compas: los primeros tiempos de la IA cerca de t, a que pulso de nuestro compas caen
        d = np.array(self.ia["d"])
        d = d[(d > t - 20) & (d < t + 10)]
        golpe = 0
        if len(d) >= 4:
            k = np.round(((d - self.fb - off) % bar) / per).astype(int) % 4
            cuenta = np.bincount(k, minlength=4)
            if cuenta.argmax() != 0 and cuenta.max() >= 0.75 * len(d):
                golpe = int(cuenta.argmax())
                golpe = golpe - 4 if golpe == 3 else golpe  # 3 -> un pulso antes
        total = off + golpe * per
        if abs(off) > 0.012 or golpe:
            self.nota_local.append(f"{donde}: {off * 1000:+.0f} ms" + (f", {golpe:+d} pulso(s)" if golpe else ""))
        return total if (abs(off) > 0.012 or golpe) else 0.0

    def bar_t(self, b):
        local = self.d_in if b < self.s + self.nb / 2 else self.d_out
        return self.fb + b * 4 * self.per + self.desp + local

    def cargar(self):
        if self.audio is None:
            ruta = next((RAIZ / "musica").glob(f"{self.e['videoId']}.*"))
            self.audio = decodificar(ruta)
            ini, fin = self.muestra(self.bar_t(self.s)), self.muestra(self.bar_t(self.s + self.nb))
            rms = np.sqrt(np.mean(self.audio[ini:fin] ** 2) + 1e-12)
            db = 20 * np.log10(rms)
            self.ganancia = float(10 ** (np.clip(OBJ_DB - db, -12, 9) / 20))
            self.audio *= self.ganancia
        return self.audio

    def soltar(self):
        self.audio = None

    @staticmethod
    def muestra(t):
        return int(round(t * SR))

    def trozo(self, t0, t1):
        a = self.cargar()
        i0, i1 = self.muestra(t0), self.muestra(t1)
        pre = max(0, -i0)
        x = a[max(0, i0):max(0, min(len(a), i1))]
        if pre:
            x = np.vstack([np.zeros((pre, 2), np.float32), x])
        return ajustar_largo(x, i1 - i0)


REJILLA = json.loads((RAIZ / "data/analisis/_rejilla.json").read_text(encoding="utf-8"))


def pulso_claro(c, lado):
    """La IA oye un pulso claro en la entrada o en la salida de la cancion."""
    fiable = bool(REJILLA.get(c.e["videoId"], {}).get("ok")) and c.an.get("ia_concordancia", 0) >= 0.7
    return fiable and c.ia is not None and not any(x.startswith(lado) and "sin pulso" in x for x in c.nota_local)


def distancia_camelot(a, b):
    na, la = int(a[:-1]), a[-1]
    nb, lb = int(b[:-1]), b[-1]
    return min((na - nb) % 12, (nb - na) % 12) + (0 if la == lb else 1)


def armonia_ok(B, C):
    """Tonos que casan (rueda Camelot: mismo, vecino o relativo mayor/menor)."""
    return distancia_camelot(B.an["tonalidad"]["camelot"], C.an["tonalidad"]["camelot"]) <= 1


def largo_mezcla(B, C):
    """Compases que se pisan las dos canciones (como los DJs: 8 si tonos y tempos casan, si no 4).
    Ha de caber: C tiene esos compases antes de su estribillo y a B le quedan >= 8 compases solos."""
    r = abs(C.an["bpm"] / B.an["bpm"] - 1)
    quiero = (8, 4) if armonia_ok(B, C) and r <= 0.04 else (4,)
    return next((L for L in quiero if L <= C.s and L <= B.nb - 8), 0)


def plan_tempo(canc, max_estira=0.08, lam=0.05):
    """Como Alvama Ice: un tempo comun que cambia lo minimo (cada cancion se estira como mucho +-8 %).
    Minimiza los saltos de tempo entre canciones seguidas (y un poco lo que se aleja de su tempo propio).
    Deja en cada cancion c.f = factor de velocidad (tempo que suena / tempo original)."""
    from scipy.optimize import lsq_linear
    nat = np.array([c.an["bpm"] for c in canc], float)
    n = len(nat)
    u0 = np.log(nat)
    d = np.log(1 + max_estira)
    if n == 1:
        canc[0].f = 1.0
        return
    D = np.zeros((n - 1, n))
    D[np.arange(n - 1), np.arange(n - 1)] = -1
    D[np.arange(n - 1), np.arange(1, n)] = 1
    A = np.vstack([D, np.sqrt(lam) * np.eye(n)])
    b = np.concatenate([np.zeros(n - 1), np.sqrt(lam) * u0])
    u = lsq_linear(A, b, bounds=(u0 - d, u0 + d)).x
    for c, ui, u0i in zip(canc, u, u0):
        c.f = float(np.exp(ui - u0i))


def tempo_suena(c):
    return c.an["bpm"] * getattr(c, "f", 1.0)


def estirar_trozo(c, t0, t1, f):
    """Trozo [t0, t1) de la cancion c (tiempo de la cancion) sonando f veces mas rapido, sin bordes raros."""
    pad = c.per
    n = int(round((t1 - t0) * SR / f))
    est = estirar(c.trozo(t0 - pad, t1 + pad), f)
    i = int(round(pad * SR / f))
    return ajustar_largo(est[i:], n)


def tipo_transicion(A, B, rnd):
    """Todas las uniones son degradados (el usuario no quiere ecos ni cortes):
    - "mezcla": tempos parecidos (+-8 %) y pulso claro en las dos: baterias cuadradas y solapadas;
    - "suave": golpes no seguros: degradado igual de largo, pero las baterias no se pisan;
    - "corto": tempos muy distintos (>15 %) o sin sitio: degradado de 2 compases sin pisar baterias."""
    r = tempo_suena(B) / tempo_suena(A)  # con el plan de tempo, casi siempre ~1
    L = largo_degradado(A, B, "suave")
    if abs(r - 1) > 0.15 or L < 4:
        return "corto" if largo_degradado(A, B, "corto") >= 2 else "eco"  # eco: solo si no hay sitio
    if abs(r - 1) <= 0.08 and pulso_claro(A, "salida") and pulso_claro(B, "entrada"):
        return "mezcla"
    return "suave"


def largo_degradado(B, C, tipo):
    """Compases del degradado: 8 si caben (C tiene 8 compases antes de su estribillo y a B le quedan
    8 solos), si no 4; en "corto", 2."""
    quiero = (2,) if tipo == "corto" else (8, 4)
    return next((L for L in quiero if L <= C.s and L <= B.nb - 8), 0)


def fundir_bordes(x, ms=5):
    m = min(len(x) // 2, int(ms / 1000 * SR))
    x = x.copy()
    x[:m] *= rampa(m, 0, 1)[:, None]
    x[len(x) - m:] *= rampa(m, 1, 0)[:, None]
    return x


def golpes(x):
    """Envolvente de golpes (todo el espectro + graves reforzados), 1 valor cada 256 muestras."""
    m = x.mean(1)
    o = librosa.onset.onset_strength(y=m, sr=SR, hop_length=256)
    S = np.abs(librosa.stft(m, n_fft=2048, hop_length=256))
    fq = librosa.fft_frequencies(sr=SR, n_fft=2048)
    k = np.maximum(0, np.diff(S[fq < 150].sum(0), prepend=0))
    n = min(len(o), len(k))
    return o[:n] / (o.max() + 1e-9) + 1.5 * k[:n] / (k.max() + 1e-9)


def desfase_golpes(a, c, per):
    """Retraso (s) de los golpes de c respecto a los de a, dentro de +-1/8 de pulso."""
    ea, ec = golpes(a), golpes(c)
    n = min(len(ea), len(ec))
    ea, ec = ea[:n] - ea[:n].mean(), ec[:n] - ec[:n].mean()
    fr = 256 / SR
    lmax = int(per / 8 / fr)  # solo ajuste fino: un salto de medio pulso seria un error
    lags = np.arange(-lmax, lmax + 1)
    sc = np.array([np.dot(ea[max(0, -L):n - max(0, L)], ec[max(0, L):n - max(0, -L)]) for L in lags])
    mejor = int(np.argmax(sc))
    if sc[lmax] >= 0.92 * sc[mejor]:  # si 0 ya casi es lo mejor, no tocar
        return 0.0
    return float(lags[mejor] * fr)


_DEMUCS = None
LP2500 = sig.butter(4, 2500, "lowpass", fs=SR, output="sos")


def separar(x):
    """(voz, musica) con la IA htdemucs (separa la voz del resto). x: (n, 2) a 44.1 kHz."""
    global _DEMUCS
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    if _DEMUCS is None:
        _DEMUCS = get_model("htdemucs")
        _DEMUCS.eval()
    with torch.no_grad():
        out = apply_model(_DEMUCS, torch.from_numpy(x.T.copy())[None], device="cpu", split=True,
                          overlap=0.25, progress=False)[0].numpy()
    voz = out[_DEMUCS.sources.index("vocals")].T.astype(np.float32)
    return voz, (x - voz).astype(np.float32)


def separar4(x):
    """(bateria, bajo, resto, voz) con la IA htdemucs. x: (n, 2) a 44.1 kHz."""
    global _DEMUCS
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    if _DEMUCS is None:
        _DEMUCS = get_model("htdemucs")
        _DEMUCS.eval()
    with torch.no_grad():
        out = apply_model(_DEMUCS, torch.from_numpy(x.T.copy())[None], device="cpu", split=True,
                          overlap=0.25, progress=False)[0].numpy()
    d = {k: out[i].T.astype(np.float32) for i, k in enumerate(_DEMUCS.sources)}
    # el bajo "de verdad" es lo que no es voz, bateria ni resto (asi la suma es exacta)
    bajo = (x - d["drums"] - d["other"] - d["vocals"]).astype(np.float32)
    return d["drums"], bajo, d["other"], d["vocals"]


BOMBO_SOS = sig.butter(4, 150, "lowpass", fs=SR, output="sos")


def sin_bombo(bateria):
    """La bateria sin su parte grave (el bombo): quedan cajas, palmas y platos."""
    return (bateria - sig.sosfiltfilt(BOMBO_SOS, bateria, axis=0)).astype(np.float32)


def corta_graves(x):
    """El EQ de graves de un DJ a cero: fuera todo lo que este por debajo de ~150 Hz."""
    return (x - sig.sosfiltfilt(BOMBO_SOS, x, axis=0)).astype(np.float32)


def actividad_voz(v, n_trozos):
    """Por cada trozo (p. ej. cada pulso), si hay voz cantando."""
    m = np.abs(v).mean(1)
    L = len(m) // n_trozos
    e = np.array([np.sqrt(np.mean(m[i * L:(i + 1) * L] ** 2)) for i in range(n_trozos)])
    return e > max(1e-4, 0.25 * np.percentile(e, 90))


def bandas(x):
    lo = sig.sosfiltfilt(LO_SOS, x, axis=0)
    hi = x - sig.sosfiltfilt(LP2500, x, axis=0)
    return lo.astype(np.float32), (x - lo - hi).astype(np.float32), hi.astype(np.float32)


def sube(x, a, b):
    return np.sin(np.pi / 2 * np.clip((x - a) / max(1e-9, b - a), 0, 1)).astype(np.float32)


def baja(x, a, b):
    return np.cos(np.pi / 2 * np.clip((x - a) / max(1e-9, b - a), 0, 1)).astype(np.float32)


def mezcla_larga(cola, intro, L):
    """B (cola) sale y C (intro, ya a tempo de B) entra, en L compases:
    de C solo entra la musica (agudos, luego medios, graves a mitad en 1 pulso); B sigue cantando
    sobre la base nueva mientras su musica se apaga; la voz de C entra en su estribillo."""
    n = len(cola)
    vb, mb = separar(cola)
    vc, mc = separar(intro)
    x = np.arange(n) / n
    p = 1 / (4 * L)
    blo, bmid, bhi = bandas(mb)
    clo, cmid, chi = bandas(mc)
    sal = (blo * baja(x, 0.5, 0.5 + p)[:, None] + bmid * baja(x, 0.5, 1 - p)[:, None]
           + bhi * baja(x, 0.625, 1 - p)[:, None] + vb * baja(x, 1 - p, 1)[:, None])
    ent = (clo * sube(x, 0.5, 0.5 + p)[:, None] + cmid * sube(x, 0.25, 0.5)[:, None]
           + chi * sube(x, 0, 0.25)[:, None] + vc * sube(x, 1 - p, 1)[:, None])
    return sal + ent


def mezcla_drop(cola, intro, L, tonos_ok):
    """Transicion como los DJs de reggaeton (medido en sesiones de Alvama Ice):
    B (cola) sigue sonando mientras C (intro, ya a tempo de B) entra SIN bajo ni bombo;
    a mitad B pierde su bajo y su bombo: unos compases sin graves (la tension), la voz pasa de B a C
    sin pisarse; en el primer golpe del estribillo de C (justo despues de este trozo) entran
    de golpe su bajo y su bombo (el "drop")."""
    n = len(cola)
    dB, bB, oB, vB = separar4(cola)
    dC, bC, oC, vC = separar4(intro)
    x = np.arange(n) / n
    p = 1 / (4 * L)  # un pulso
    q = 0.5 if L >= 8 else 0.25  # desde aqui, sin graves (4 compases con 8; 3 con 4: ~8-11 s, como Alvama)
    # la voz pasa de B a C cuando C empieza a cantar (en la segunda mitad); si C no canta, B sigue
    pulsos = 4 * L
    canta = actividad_voz(vC, pulsos)
    h = 1 - p
    for i in range(int(pulsos * q), pulsos):
        if canta[i:i + 2].all():
            h = i / pulsos
            break
    # bateria sin bombo de B: hasta el final, bajando en el ultimo cuarto
    dB_alto = sin_bombo(dB)
    sal = (bB * baja(x, q, q + p)[:, None]
           + (dB - dB_alto) * baja(x, q, q + p)[:, None]
           + dB_alto * baja(x, 0.75, 1)[:, None]
           + oB * (baja(x, q, 1 - p) if tonos_ok else baja(x, q / 2, q + p))[:, None]
           + vB * baja(x, h - p / 2, h)[:, None])
    ent = (sin_bombo(dC) * sube(x, q / 2, q + p)[:, None]
           + oC * (sube(x, q / 2, q + p) if tonos_ok else sube(x, q, q + 2 * p))[:, None]
           + vC * sube(x, h - p / 2, h)[:, None])
    # la entrante nunca lleva graves antes de su estribillo; la saliente los pierde todos desde q
    ent = corta_graves(ent)
    mezcla = sal + ent
    w = sube(x, q, q + p)[:, None]
    return mezcla * (1 - w) + corta_graves(sal) * w + ent * w


def sube_oido(x, a, b):
    """Subida pareja PARA EL OIDO: lineal en decibelios (-36 dB -> -3 dB a mitad -> 0 dB).
    Con una rampa lineal en amplitud el oido la oye subir casi entera de golpe al principio."""
    t = np.clip((x - a) / max(1e-9, b - a), 0, 1)
    db = np.where(t < 0.5, -36 + 33 * (t / 0.5), -3 + 3 * ((t - 0.5) / 0.5))
    g = 10 ** (db / 20)
    return np.where(t <= 0, 0.0, g).astype(np.float32)


def baja_oido(x, a, b):
    """Bajada pareja para el oido (espejo de sube_oido): 0 dB -> -3 dB a mitad -> -36 dB -> nada.
    Cruzada con sube_oido en el mismo tramo, el volumen total se mantiene (a mitad, -3 + -3 dB = 0 dB)."""
    t = np.clip((x - a) / max(1e-9, b - a), 0, 1)
    return sube_oido(1 - t, 0, 1)


def mezcla_degradado(cola, intro, L, tonos_ok, golpes_ok):
    """Degradado largo y enlazado (lo que pidio el usuario tras probar las mezclas "drop"):
    B (cola) baja poco a poco mientras C (intro, ya a tempo de B) sube, durante L compases.
    - musica de C: entra sin graves y va subiendo durante la primera mitad;
    - bajo y bombo: se cambian de B a C a lo largo de 1 compas, a mitad (sin dos bajos a la vez mucho rato);
    - voz: cuando C empieza a cantar, su voz sube poco a poco (~1,5 compases) mientras la de B baja
      igual de despacio; si C no canta antes de su estribillo, la voz de B se apaga en la segunda mitad;
    - si los golpes no son seguros (golpes_ok False), baterias y bajos se cambian en 1 solo pulso.
    Curvas "para el oido" (lineales en dB) y, por seguridad, rellenar_huecos: el volumen total no cae."""
    n = len(cola)
    dB, bB, oB, vB = separar4(cola)
    dC, bC, oC, vC = separar4(intro)
    x = np.arange(n) / n
    c = 1 / L  # un compas
    p = c / 4  # un pulso
    m = 0.5  # centro del cambio de graves
    kB, hB = dB - sin_bombo(dB), sin_bombo(dB)
    kC, hC = dC - sin_bombo(dC), sin_bombo(dC)
    if golpes_ok:
        g_graves_b = baja_oido(x, m - c / 2, m + c / 2)
        g_graves_c = sube_oido(x, m - c / 2, m + c / 2)
        g_bat_b = baja_oido(x, m, 1)          # platos y cajas de B se van despacio
        g_bat_c = sube_oido(x, 0.25, m)       # los de C entran antes, poco a poco
    else:
        # golpes no seguros: las baterias (y los bajos) se cambian en 1 solo pulso alrededor del cambio,
        # cruzadas en el mismo tramo (antes B se iba en el compas anterior y C entraba despues: quedaba
        # ~1 s sin bateria ni bajo, un hueco que se oia como si la musica se cayera)
        g_graves_b = g_bat_b = baja_oido(x, m - p / 2, m + p / 2)
        g_graves_c = g_bat_c = sube_oido(x, m - p / 2, m + p / 2)
    if tonos_ok:
        g_mus_b, g_mus_c = baja_oido(x, m, 1), sube_oido(x, 0, m)
    else:  # tonos que chocan: el cruce de melodias, mas corto
        g_mus_b, g_mus_c = baja_oido(x, m - c, m + c), sube_oido(x, m - c, m + c)
    # voz: cuando empieza a cantar C (2 pulsos seguidos con voz, desde 1/4 del trozo)
    pulsos = 4 * L
    canta = actividad_voz(vC, pulsos)
    h = None
    for i in range(int(pulsos * 0.25), pulsos - 1):
        if canta[i:i + 2].all():
            h = i / pulsos
            break
    if h is not None:
        fin_v = min(1.0, h + 2 * c)
        g_voz_c = sube_oido(x, h, fin_v)                     # la voz nueva sube durante 2 compases
        g_voz_b = baja_oido(x, max(0.0, h - c / 2), fin_v)   # la vieja baja igual de despacio
    else:
        g_voz_c = sube_oido(x, 1 - p, 1)
        g_voz_b = baja_oido(x, m + c, 1)
    sal = ((kB + bB) * g_graves_b[:, None] + hB * g_bat_b[:, None] + oB * g_mus_b[:, None]
           + vB * g_voz_b[:, None])
    ent = ((kC + bC) * g_graves_c[:, None] + hC * g_bat_c[:, None] + oC * g_mus_c[:, None]
           + vC * g_voz_c[:, None])
    # EQ de graves: hasta el cambio solo B lleva graves (en la musica y voz de C tambien); despues solo C
    w = (g_graves_c ** 2)[:, None]
    ent = corta_graves(ent) * (1 - w) + ent * w
    sal = sal * (1 - w) + corta_graves(sal) * w
    relleno = rellenar_huecos(sal + ent, cola, intro, x)
    sal = sal + relleno
    if os.environ.get("DJ_CURVAS"):  # para revisar: nivel de la que sale y la que entra (y de cada voz)
        q = int(0.25 * SR); k = n // q
        def db(z): return [round(float(v), 1) for v in 20 * np.log10(np.sqrt((z[:k * q].mean(1).reshape(k, q) ** 2).mean(1)) + 1e-6)]
        with open(os.environ["DJ_CURVAS"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"L": L, "h": h, "golpes_ok": golpes_ok, "tonos_ok": tonos_ok, "sale": db(sal), "entra": db(ent),
                                "voz_sale": db(vB * g_voz_b[:, None]), "voz_entra": db(vC * g_voz_c[:, None]),
                                "sale_orig": db(cola), "entra_orig": db(intro), "total": db(sal + ent),
                                "relleno": db(relleno)}) + "\n")
    return sal + ent


def rellenar_huecos(mezcla, cola, intro, x, margen_db=6.0):
    """Red de seguridad: si en algun momento la mezcla queda mucho mas baja que un degradado simple de
    las dos canciones originales (p. ej. B esta en un parón solo con voz y su voz ya se va, y C aun no
    canta), se rellena con la propia B original (o C si B calla) hasta quedar a 'margen_db' de ese
    degradado. Asi nunca hay un hueco de casi silencio en mitad de una union. Devuelve lo que se suma."""
    n = len(mezcla)
    hop, win = int(0.05 * SR), int(0.2 * SR)
    k = max(1, (n - win) // hop + 1)
    idx = np.minimum(np.arange(k) * hop, max(0, n - win))
    def pot(z):
        m2 = (z.mean(1) ** 2).astype(np.float64)
        cs = np.concatenate(([0.0], np.cumsum(m2)))
        return (cs[np.minimum(idx + win, n)] - cs[idx]) / win + 1e-12
    pm, pb, pc = pot(mezcla), pot(cola), pot(intro)
    xc = (idx + win / 2) / n
    rb, rc = baja_oido(xc, 0, 1), sube_oido(xc, 0, 1)
    pref = pb * rb ** 2 + pc * rc ** 2
    falta = np.maximum(0.0, pref * 10 ** (-margen_db / 10) - pm)
    ab = np.minimum(np.sqrt(falta / pb), rb)
    falta_c = np.maximum(0.0, falta - pb * ab ** 2)
    ac = np.minimum(np.sqrt(falta_c / pc), rc)
    if ab.max() < 1e-3 and ac.max() < 1e-3:
        return np.zeros_like(mezcla)
    # suave: se mantiene un poco y se reparte (sin bombeos ni cortes)
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    ab = uniform_filter1d(maximum_filter1d(ab, 5), 7)
    ac = uniform_filter1d(maximum_filter1d(ac, 5), 7)
    t = np.arange(n)
    gb = np.interp(t, idx + win / 2, ab).astype(np.float32)
    gc = np.interp(t, idx + win / 2, ac).astype(np.float32)
    return cola * gb[:, None] + intro * gc[:, None]


def tiene_paron(x, seg=0.3, umbral=None):
    """Hay un tramo de >= seg casi en silencio (20 dB bajo lo normal del trozo, o bajo umbral dBFS)?"""
    m = x.mean(1)
    w = int(0.05 * SR)
    n = len(m) // w
    if n < 4:
        return False
    db = 20 * np.log10(np.sqrt((m[:n * w].reshape(n, w) ** 2).mean(1)) + 1e-9)
    q = db < (umbral if umbral is not None else np.percentile(db, 70) - 20)
    run = best = 0
    for v in q:
        run = run + 1 if v else 0
        best = max(best, run)
    return best * 0.05 >= seg


def sin_graves(x):
    """Trozo de C sin bajo ni bombo (la tension antes del drop), con su voz; sube un poco al final."""
    d, b, o, v = separar4(x)
    out = corta_graves(d + o + v)
    t = np.arange(len(out)) / len(out)
    out = out * (0.85 + 0.15 * t)[:, None]
    m = int(0.005 * SR)
    out[:m] *= rampa(m, 0, 1)[:, None]
    return out


def entrada_filtrada(B, pre):
    """Tras un corte con eco, B entra por los compases de antes de su estribillo SIN bajo ni bombo
    (con su voz); en el estribillo cae todo de golpe. Si ese trozo tiene un paron, sin subida."""
    if pre < 2:
        return np.zeros((0, 2), np.float32), None
    out = sin_graves(B.trozo(B.bar_t(B.s - pre), B.bar_t(B.s)))
    if tiene_paron(out, 0.45, OBJ_DB - 23):
        return np.zeros((0, 2), np.float32), None
    return out, False


def eco_voz(cola, per, n_total):
    """Eco del final: si en el ultimo pulso se canta, solo la voz (la ultima palabra rebota);
    si no, todo el sonido."""
    d, b, o, v = separar4(cola)
    if actividad_voz(v, 1)[0] and np.sqrt(np.mean(v ** 2)) > 0.3 * np.sqrt(np.mean(cola ** 2)):
        return eco(v, per, n_total) * 1.4
    return eco(cola, per, n_total)


def eco(cola, per, n_total):
    """Eco al ritmo (medio pulso) de la cola, cada repeticion mas fina y mas baja."""
    d = int(round(per / 2 * SR))
    out = np.zeros((max(n_total, len(cola) + d * 9), 2), np.float32)
    x = fundir_bordes(cola)
    for k in range(1, 9):
        x = x - sig.sosfiltfilt(sig.butter(2, min(300 * 1.45 ** k, 6000), "lowpass", fs=SR, output="sos"),
                                x, axis=0).astype(np.float32)
        x *= 0.62
        out[k * d:k * d + len(x)] += x
    return out[:n_total]


def tension(x):
    """Filtro de paso alto que sube a lo largo del trozo (quita graves poco a poco)."""
    lo = sig.sosfiltfilt(LO800_SOS, x, axis=0).astype(np.float32)
    w = rampa(len(x), 0, 0.95, "lin")[:, None] ** 1.5
    return x - w * lo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=0, help="solo las n primeras (prueba)")
    ap.add_argument("--desde", type=int, default=1, help="empezar en la cancion numero (prueba)")
    ap.add_argument("--nombre", default="sesion")
    ap.add_argument("--seg", type=float, default=60, help="segundos objetivo por cancion")
    ap.add_argument("--semilla", type=int, default=3)
    args = ap.parse_args()
    rnd = random.Random(args.semilla)

    orden = json.loads((RAIZ / "data/sesion_orden.json").read_text(encoding="utf-8"))
    orden = orden[args.desde - 1:]
    if args.n:
        orden = orden[:args.n]
    canc = [Cancion(e, args.seg) for e in orden]
    plan_tempo(canc)
    tipos = [tipo_transicion(canc[k], canc[k + 1], rnd) for k in range(len(canc) - 1)]
    # uniones que la revision (revisar_mezcla.py) encontro descuadradas: entran con eco
    fa = RAIZ / "data/sesion_forzar_eco.json"
    forzar = set(json.loads(fa.read_text(encoding="utf-8"))) if fa.exists() else set()
    # uniones cuyos golpes no cuadraron en revisiones anteriores: degradado sin pisar baterias
    tipos = ["suave" if t == "mezcla" and canc[k + 1].e["videoId"] in forzar else t for k, t in enumerate(tipos)]
    FUNDE = ("mezcla", "suave", "corto")

    (RAIZ / "mezclas").mkdir(exist_ok=True)
    salida = RAIZ / "mezclas" / f"{args.nombre}.m4a"
    temporal = RAIZ / "mezclas" / f"{args.nombre}.tmp.m4a"
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
         "-af", "alimiter=limit=0.85:attack=5:release=60:level=false",
         "-c:a", "aac", "-b:a", "160k", str(temporal)],
        stdin=subprocess.PIPE)
    escrito = 0
    capitulos = []
    pendiente = np.zeros((0, 2), np.float32)  # eco que se suma a lo siguiente
    fundido = None  # continuacion estirada de la intro, para fundir con el cuerpo (sin chasquido)
    correcciones = []
    largos = []

    def escribir(x):
        nonlocal escrito, pendiente
        x = x.copy()
        m = min(len(x), len(pendiente))
        x[:m] += pendiente[:m]
        pendiente = pendiente[m:]
        enc.stdin.write(np.clip(x, -4, 4).astype(np.float32).tobytes())
        escrito += len(x)

    for k, B in enumerate(canc):
        t_in = tipos[k - 1] if k > 0 else None
        t_out = tipos[k] if k < len(tipos) else None
        A = canc[k - 1] if k > 0 else None
        ini_cuerpo = B.bar_t(B.s)
        fin_cuerpo = B.bar_t(B.s + B.nb)
        lout = largo_degradado(B, canc[k + 1], t_out) if t_out in FUNDE else 0
        if t_out in FUNDE:
            largos.append(lout)

        if k == 0:
            # arranque: 4 compases antes del estribillo con subida de volumen de 1 compas
            capitulos.append({"inicio": 0.0})
            pre = min(4, B.s)
            intro = (sin_graves(estirar_trozo(B, B.bar_t(B.s - pre), ini_cuerpo, B.f)) if pre >= 2
                     else np.zeros((0, 2), np.float32))
            if len(intro):
                m = min(len(intro), int(4 * B.per * SR))
                intro[:m] *= rampa(m, 0, 1)[:, None]
                escribir(intro)
        if k > 0 and t_in == "eco":
            # tras el eco de la anterior: la intro de B entra filtrada (solo musica) hasta su estribillo
            capitulos.append({"inicio": escrito / SR})
            intro, bucle = entrada_filtrada(B, min(4, B.s))
            B.nota_local.append("sin subida (con huecos)" if bucle is None else "entra sin graves")
            if len(intro):
                escribir(intro)
        capitulos[-1].update({"dominante": escrito / SR})

        # cuerpo de B (sin la cola si la siguiente transicion es mezcla)
        # todo el cuerpo se estira de una vez al tempo del plan (B.f) y luego se parte: sin costuras
        corte_fin = B.bar_t(B.s + B.nb - lout) if t_out in FUNDE else fin_cuerpo
        todo = estirar_trozo(B, ini_cuerpo, fin_cuerpo, B.f)
        i_corte = int(round((corte_fin - ini_cuerpo) * SR / B.f))
        cuerpo, cola_b = todo[:i_corte].copy(), todo[i_corte:].copy()
        m3 = int(0.003 * SR)  # 3 ms: quita el chasquido de un corte sin que se oiga fundido
        if t_in == "eco":
            cuerpo[:m3] *= rampa(m3, 0, 1)[:, None]
        if fundido is not None:
            m = min(len(cuerpo), len(fundido))
            r = rampa(m, 0, 1)[:, None]
            cuerpo[:m] = cuerpo[:m] * r + fundido[:m] * (1 - r)
            fundido = None
        if t_out == "eco":
            # ultimo compas con tension; la cola de 1 pulso se repite en eco sobre la intro siguiente
            nb1 = int(round(4 * B.per * SR))
            cuerpo[-nb1:] = tension(cuerpo[-nb1:])
            cola = B.trozo(fin_cuerpo - B.per, fin_cuerpo)
            cuerpo[-m3:] *= rampa(m3, 1, 0)[:, None]
            escribir(cuerpo)
            pendiente = eco_voz(B.trozo(fin_cuerpo - B.per, fin_cuerpo), B.per, int(round(8 * B.per * SR)))
        elif t_out in FUNDE:
            escribir(cuerpo)
            C = canc[k + 1]
            n = len(cola_b)
            pad = C.per
            corto = t_out == "corto"
            # la intro de C suena al tempo de B (para cuadrar golpes); en "corto" (tempos muy distintos,
            # sin pisar baterias) suena a su propio tempo del plan y solo se cuida que su estribillo llegue justo
            tempo = C.f if corto else tempo_suena(B) / C.an["bpm"]
            for intento in range(2):
                ini_c = C.bar_t(C.s) - n / SR * tempo if corto else C.bar_t(C.s - lout)
                crudo = C.trozo(ini_c - pad, C.bar_t(C.s) + pad)
                est = estirar(crudo, tempo)
                pad_out = int(round(pad * SR / tempo))
                intro_c = ajustar_largo(est[pad_out:], n)
                if corto:
                    break
                if intento == 0:
                    # cuadrar golpes como un DJ: la entrante se adelanta/retrasa hasta coincidir
                    l = desfase_golpes(cola_b, intro_c, B.per)
                    correcciones.append(round(l * 1000))
                    if l == 0.0:
                        break
                    C.desp += l * tempo
            fundido = est[pad_out + n:pad_out + n + int(0.025 * SR)].copy()
            capitulos.append({"inicio": escrito / SR})
            escribir(mezcla_degradado(cola_b, intro_c, lout, armonia_ok(B, C), t_out == "mezcla"))
        else:
            # ultima cancion: sigue 8 compases mas bajando muy despacio
            escribir(cuerpo)
            fin = estirar_trozo(B, fin_cuerpo, fin_cuerpo + 32 * B.per, B.f)
            fin *= rampa(len(fin), 1, 0)[:, None]
            escribir(fin)
        if k > 0:
            A.soltar()
        print(f"{k + 1:3}/{len(canc)} {B.e['t'][:38]:38} bpm {B.an['bpm']:6.1f}->{tempo_suena(B):6.1f} "
              f"compases {B.s}+{B.nb} ({fin_cuerpo - ini_cuerpo:4.0f}s) salida={t_out}"
              + (f"  [IA {'; '.join(B.nota_local)}]" if B.nota_local else "")
              + (f"  [ajuste fino {correcciones[-1]} ms]" if t_out in FUNDE and correcciones else ""), flush=True)
    enc.stdin.close()
    enc.wait()

    total = escrito / SR
    lista = []
    for k, (B, c) in enumerate(zip(canc, capitulos)):
        lista.append({"n": k + 1, "videoId": B.e["videoId"], "t": B.e["t"], "a": B.e["a"],
                      "genero": B.e["genero"], "anio": B.e["anio"], "bpm": round(tempo_suena(B), 1),
                      "inicio": round(c["inicio"], 3), "dominante": round(c["dominante"], 3),
                      "entrada": tipos[k - 1] if k > 0 else "inicio"})
    import base64
    import time
    sesion = {"nombre": args.nombre, "version": time.strftime("%Y-%m-%d %H:%M"),
              "duracion": round(total, 3), "canciones": lista}
    (RAIZ / "mezclas" / f"{args.nombre}.json").write_text(json.dumps(sesion, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    incrustar_lista(temporal, salida, sesion)
    temporal.unlink()
    print(f"listo: {salida.name} {total / 60:.1f} min, {len(lista)} canciones, "
          f"transiciones: { {t: tipos.count(t) for t in set(tipos)} }; correcciones de fase (ms): {correcciones}; compases de mezcla: { {x: largos.count(x) for x in set(largos)} }")


def incrustar_lista(temporal, salida, sesion):
    """La lista va DENTRO del audio (metadato comment): la app solo necesita este archivo.
    Se pasa por un archivo de metadatos porque en la linea de comandos de Windows no cabe."""
    import base64
    marca = "DJSESION:" + base64.b64encode(json.dumps(sesion, ensure_ascii=False, separators=(",", ":"))
                                           .encode()).decode() + ":FIN"

    def esc(v):
        for ch in "\\=;#\n":
            v = v.replace(ch, "\\" + ch)
        return v
    meta = Path(str(salida) + ".meta.txt")
    meta.write_text(f";FFMETADATA1\ncomment={esc(marca)}\ntitle={esc('Sesion DJ ' + sesion['version'])}\n",
                    encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(temporal), "-i", str(meta), "-map", "0",
                    "-map_metadata", "1", "-c", "copy", "-movflags", "+faststart", str(salida)], check=True)
    meta.unlink()


if __name__ == "__main__":
    main()
