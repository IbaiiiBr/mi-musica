"""Revisa una sesion renderizada sin escucharla (en silencio, solo numeros).

  1. Silencios: volumen en ventanas de 50 ms; avisa si alguna baja de -40 dBFS.
  2. Saturacion: picos por encima de -0.3 dBFS.
  3. Chasquidos: saltos bruscos de muestra a muestra en las uniones (comparado con lo normal).
  4. Cuadre de golpes en las mezclas: en cada mezcla larga, la envolvente de golpes debe
     encajar en UNA sola rejilla (la de la saliente). Se mide la nitidez del peine.

Uso: python -X utf8 -I tools/dj/revisar_mezcla.py mezclas/prueba
"""
import json
import subprocess
import sys
from pathlib import Path

import librosa
import numpy as np

SR = 22050


def main(base):
    base = Path(base)
    meta = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(base.with_suffix(".m4a")), "-ac", "2", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    st = np.frombuffer(raw, np.float32).reshape(-1, 2)
    y = st.mean(1)
    dur = len(y) / SR
    print(f"duracion {dur / 60:.2f} min (esperada {meta['duracion'] / 60:.2f})")

    # 1. silencios (se ignoran los 2 s primeros y los 3 ultimos: entrada y salida)
    w = int(0.05 * SR)
    n = len(y) // w
    db = 20 * np.log10(np.sqrt((y[:n * w].reshape(n, w) ** 2).mean(1)) + 1e-9)
    zona = db[int(2 / 0.05):n - int(3 / 0.05)]
    bajos = np.where(zona < -40)[0]
    print(f"volumen minimo (50 ms) {zona.min():.1f} dBFS; ventanas bajo -40 dBFS: {len(bajos)}"
          + (f" en {[round((b + 40) * 0.05, 1) for b in bajos[:10]]} s" if len(bajos) else ""))
    huecos = np.where(zona < -30)[0]
    print(f"ventanas bajo -30 dBFS: {len(huecos)}"
          + (f" en {[round((b + 40) * 0.05, 1) for b in huecos[:10]]} s" if len(huecos) else ""))

    # 2. saturacion
    pico = float(np.abs(st).max())
    print(f"pico {20 * np.log10(pico):.2f} dBFS; muestras > -0.3 dBFS: {int((np.abs(st) > 0.966).sum())}")

    # 3. chasquidos: salto de muestra a muestra frente a su entorno
    d = np.abs(np.diff(y))
    loc = np.convolve(d, np.ones(441) / 441, mode="same") + 1e-6
    ratio = d / loc
    sosp = np.where(ratio > 25)[0]
    print(f"posibles chasquidos (salto >25x su entorno): {len(sosp)}"
          + (f" en {sorted(set(round(i / SR, 1) for i in sosp[:20]))} s" if len(sosp) else ""))

    # 4. cuadre de golpes en las mezclas largas
    hop = 128
    o = librosa.onset.onset_strength(y=y, sr=SR, hop_length=hop)
    tt = np.arange(len(o)) * hop / SR
    canc = meta["canciones"]
    for k in range(1, len(canc)):
        c = canc[k]
        if c["entrada"] != "mezcla":
            continue
        t0, t1 = c["inicio"], c["dominante"]
        per = 60 / canc[k - 1]["bpm"]
        # nitidez del peine en la mezcla frente al trozo anterior (solo saliente)
        def nit(a, b):
            g = np.arange(a, b, per)
            dd = np.linspace(-per / 2, per / 2, 81)
            s = np.array([np.interp(g + x, tt, o).mean() for x in dd])
            return s.max() / (np.median(s) + 1e-9), dd[int(np.argmax(s))]
        n_mez, off_mez = nit(t0 + 0.5, t1 - 0.5)
        n_ant, off_ant = nit(max(0, t0 - (t1 - t0)), t0 - 0.5)
        print(f"  mezcla -> {c['t'][:34]:34} {t0:7.1f}-{t1:7.1f}s nitidez {n_mez:4.1f} (antes {n_ant:4.1f}) "
              f"desfase {abs(off_mez - off_ant) * 1000:5.1f} ms")


if __name__ == "__main__":
    main(sys.argv[1])
