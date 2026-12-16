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


def tipo_transicion(A, B, rnd):
    """Mezcla larga solo si los tempos encajan y las dos rejillas son fiables."""
    r = B.an["bpm"] / A.an["bpm"]
    def fiable(c):  # rejilla sin deriva y confirmada por el modelo de IA
        v = c.an.get("ia_votos_1") or [0]
        seguro_1 = c.an.get("fase_fuente") == "ia" and max(v) >= 0.6 * max(1, sum(v))
        return bool(REJILLA.get(c.e["videoId"], {}).get("ok")) and c.an.get("ia_concordancia", 0) >= 0.7 and seguro_1
    fiables = fiable(A) and fiable(B)
    if abs(r - 1) <= 0.06 and B.s >= 2 and fiables:
        return "mezcla" if rnd.random() < 0.75 else "seco"
    return "eco"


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


def largo_mezcla(B, C):
    """Compases de mezcla: 8 si no se pisan dos voces; si no, 4 o 2 (transicion rapida)."""
    for L in (8, 4, 2):
        if L > C.s or L > B.nb // 2:
            continue
        vb = B.voz(B.bar_t(B.s + B.nb - L), B.bar_t(B.s + B.nb))
        vc = C.voz(C.bar_t(C.s - L), C.bar_t(C.s))
        if vb * vc <= 0.2 or L == 2:
            return L
    return 2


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
    ap.add_argument("--nombre", default="sesion")
    ap.add_argument("--seg", type=float, default=60, help="segundos objetivo por cancion")
    ap.add_argument("--semilla", type=int, default=3)
    args = ap.parse_args()
    rnd = random.Random(args.semilla)

    orden = json.loads((RAIZ / "data/sesion_orden.json").read_text(encoding="utf-8"))
    if args.n:
        orden = orden[:args.n]
    canc = [Cancion(e, args.seg) for e in orden]
    tipos = [tipo_transicion(canc[k], canc[k + 1], rnd) for k in range(len(canc) - 1)]
    # uniones que la revision (revisar_mezcla.py) encontro descuadradas: entran con eco
    fa = RAIZ / "data/sesion_forzar_eco.json"
    forzar = set(json.loads(fa.read_text(encoding="utf-8"))) if fa.exists() else set()
    tipos = ["eco" if canc[k + 1].e["videoId"] in forzar else t for k, t in enumerate(tipos)]

    (RAIZ / "mezclas").mkdir(exist_ok=True)
    salida = RAIZ / "mezclas" / f"{args.nombre}.m4a"
    temporal = RAIZ / "mezclas" / f"{args.nombre}.tmp.m4a"
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
         "-af", "alimiter=limit=0.89:attack=5:release=60:level=false",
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

    L = 8  # compases de mezcla
    for k, B in enumerate(canc):
        t_in = tipos[k - 1] if k > 0 else None
        t_out = tipos[k] if k < len(tipos) else None
        A = canc[k - 1] if k > 0 else None
        ini_cuerpo = B.bar_t(B.s)
        fin_cuerpo = B.bar_t(B.s + B.nb)
        lout = largo_mezcla(B, canc[k + 1]) if t_out == "mezcla" else min(L, B.nb // 2)
        if t_out == "mezcla":
            largos.append(lout)

        if k == 0:
            # arranque: 4 compases antes del estribillo con subida de volumen de 1 compas
            capitulos.append({"inicio": 0.0})
            pre = min(4, B.s)
            intro = B.trozo(B.bar_t(B.s - pre), ini_cuerpo)
            if len(intro):
                m = min(len(intro), int(4 * B.per * SR))
                intro[:m] *= rampa(m, 0, 1)[:, None]
                escribir(intro)
        if k > 0 and t_in == "mezcla":
            pass  # la mezcla ya se escribio al final de A
        if k > 0 and t_in in ("eco", "seco"):
            capitulos.append({"inicio": escrito / SR})
        capitulos[-1].update({"dominante": escrito / SR})

        # cuerpo de B (sin la cola si la siguiente transicion es mezcla)
        corte_fin = B.bar_t(B.s + B.nb - lout) if t_out == "mezcla" else fin_cuerpo
        cuerpo = B.trozo(ini_cuerpo, corte_fin)
        m3 = int(0.003 * SR)  # 3 ms: quita el chasquido de un corte en seco sin que se oiga fundido
        if t_in in ("eco", "seco"):
            cuerpo[:m3] *= rampa(m3, 0, 1)[:, None]
        if fundido is not None:
            m = min(len(cuerpo), len(fundido))
            r = rampa(m, 0, 1)[:, None]
            cuerpo[:m] = cuerpo[:m] * r + fundido[:m] * (1 - r)
            fundido = None
        if t_out in ("eco", "seco"):
            # ultimo compas: tension (en eco); la cola de 1 pulso se repite en eco sobre la siguiente
            nb1 = int(round(4 * B.per * SR))
            if t_out == "eco":
                cuerpo[-nb1:] = tension(cuerpo[-nb1:])
            cola = B.trozo(fin_cuerpo - B.per, fin_cuerpo)
            if t_out == "seco":
                cola = cola[:len(cola) // 2]
            cuerpo[-m3:] *= rampa(m3, 1, 0)[:, None]
            escribir(cuerpo)
            n_eco = int(round((8 if t_out == "eco" else 3) * B.per * SR))
            pendiente = eco(cola, B.per, n_eco) * (1.0 if t_out == "eco" else 0.7)
        elif t_out == "mezcla":
            escribir(cuerpo)
            C = canc[k + 1]
            cola_b = B.trozo(B.bar_t(B.s + B.nb - lout), fin_cuerpo)
            n = len(cola_b)
            # intro de C: lout compases antes de su estribillo, con 1 pulso de margen a cada lado
            lin = min(lout, C.s)
            pad = C.per
            tempo = C.per / B.per
            n_in = min(n, int(round(lin * 4 * B.per * SR)))
            for intento in range(2):
                crudo = C.trozo(C.bar_t(C.s - lin) - pad, C.bar_t(C.s) + pad)
                est = estirar(crudo, tempo)
                pad_out = int(round(pad * SR / tempo))
                intro_c = ajustar_largo(est[pad_out:], n_in)
                if intento == 0:
                    # cuadrar golpes como un DJ: la entrante se adelanta/retrasa hasta coincidir
                    l = desfase_golpes(cola_b[n - n_in:], intro_c, B.per)
                    correcciones.append(round(l * 1000))
                    if l == 0.0:
                        break
                    C.desp += l * tempo
            fundido = est[pad_out + n_in:pad_out + n_in + int(0.025 * SR)].copy()
            if n_in < n:  # C tiene menos intro: entra mas tarde
                intro_c = np.vstack([np.zeros((n - n_in, 2), np.float32), intro_c])
            x = np.arange(n) / n
            beat = 1 / (lout * 4)
            a_lo = np.clip((0.5 + beat - x) / beat, 0, 1).astype(np.float32)  # graves de B fuera en 1 pulso
            c_lo = 1 - a_lo
            a_hi = np.where(x < 0.5, 1, np.cos(np.pi / 2 * np.clip((x - 0.5) / 0.5, 0, 1))).astype(np.float32)
            c_hi = np.where(x < 0.5, np.sin(np.pi / 2 * np.clip(x / 0.5, 0, 1)), 1).astype(np.float32)
            bl, cl = graves(cola_b), graves(intro_c)
            mezcla = (cola_b - bl) * a_hi[:, None] + bl * a_lo[:, None] \
                + (intro_c - cl) * c_hi[:, None] + cl * c_lo[:, None]
            capitulos.append({"inicio": escrito / SR})
            escribir(mezcla)
        else:
            # ultima cancion: termina en eco largo
            escribir(cuerpo)
            cola = B.trozo(fin_cuerpo - B.per, fin_cuerpo)
            fin = eco(cola, B.per, int(round(16 * B.per * SR)))
            fin *= rampa(len(fin), 1, 0)[:, None]
            escribir(fin)
        if k > 0:
            A.soltar()
        print(f"{k + 1:3}/{len(canc)} {B.e['t'][:38]:38} bpm {B.an['bpm']:6.1f} "
              f"compases {B.s}+{B.nb} ({fin_cuerpo - ini_cuerpo:4.0f}s) salida={t_out}"
              + (f"  [IA {'; '.join(B.nota_local)}]" if B.nota_local else "")
              + (f"  [ajuste fino {correcciones[-1]} ms]" if t_out == "mezcla" and correcciones else ""), flush=True)
    enc.stdin.close()
    enc.wait()

    total = escrito / SR
    lista = []
    for k, (B, c) in enumerate(zip(canc, capitulos)):
        lista.append({"n": k + 1, "videoId": B.e["videoId"], "t": B.e["t"], "a": B.e["a"],
                      "genero": B.e["genero"], "anio": B.e["anio"], "bpm": round(B.an["bpm"], 1),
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
