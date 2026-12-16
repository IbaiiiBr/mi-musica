"""Revisa una sesion renderizada sin escucharla (en silencio, solo numeros).

  1. Silencios: volumen en ventanas de 50 ms; avisa si alguna baja de -40 dBFS.
  2. Saturacion: picos por encima de -0.3 dBFS.
  3. Chasquidos: saltos bruscos de muestra a muestra en las uniones (comparado con lo normal).
  4. Cuadre de golpes en cada union: la IA (Beat This!) detecta los golpes del audio final antes y
     despues de la union; la rejilla de antes, prolongada, debe caer sobre la de despues.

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

    # 4. cuadre de golpes en cada union, medido por la IA en el audio FINAL (independiente del
    #    analisis): rejilla de golpes antes de la union (solo la saliente) extrapolada hasta despues
    #    (solo la entrante). Desfase en ms y si el primer tiempo del compas cae donde toca.
    from beat_this.inference import Audio2Beats
    modelo = Audio2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    canc = meta["canciones"]
    res = []
    for k in range(1, len(canc)):
        c, prev = canc[k], canc[k - 1]
        t0, t1 = c["inicio"], c["dominante"]
        a0 = max(prev["dominante"], t0 - 12)
        b1 = min(t1 + 12, canc[k + 1]["inicio"] if k + 1 < len(canc) else dur)
        if t0 - a0 < 5 or b1 - t1 < 5:
            continue
        beats, downs = modelo(y[int(a0 * SR):int(b1 * SR)], SR)
        beats, downs = np.asarray(beats) + a0, np.asarray(downs) + a0
        A = beats[(beats > a0 + 0.3) & (beats < t0 - 0.1)]
        B = beats[(beats > t1 + 0.1) & (beats < b1 - 0.3)]
        if len(A) < 6 or len(B) < 6:
            continue
        kk = np.round((A - A[0]) / np.median(np.diff(A)))
        pa, ta = np.polyfit(kk, A, 1)
        des = (B[0] - (ta + np.round((B[0] - ta) / pa) * pa)) * 1000
        DA = downs[(downs > a0 + 0.3) & (downs < t0 - 0.1)]
        DB = downs[(downs > t1 + 0.1) & (downs < b1 - 0.3)]
        comp = int(np.round((DB[0] - DA[-1]) / pa) % 4) if len(DA) and len(DB) else None
        res.append((c["entrada"], float(des), comp, c["n"], c["t"]))
    for tipo in ("mezcla", "seco", "eco"):
        r = [x for x in res if x[0] == tipo]
        if not r:
            continue
        d = np.abs([x[1] for x in r])
        print(f"cuadre {tipo:6} n={len(r):3}: desfase mediana {np.median(d):5.1f} ms | <30 ms {np.mean(d < 30) * 100:3.0f}% "
              f"| 30-80 {np.mean((d >= 30) & (d < 80)) * 100:3.0f}% | >80 {np.mean(d >= 80) * 100:3.0f}% "
              f"| compas cuadra {sum(1 for x in r if x[2] == 0)}/{sum(1 for x in r if x[2] is not None)}")
    (base.parent / (base.name + ".cuadre.json")).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    malas = [x for x in res if x[0] in ("mezcla", "seco") and abs(x[1]) > 80]
    print("mezclas/cortes secos con mas de 80 ms:", [(x[3], x[4][:25], round(x[1])) for x in malas])
    print("uniones con mas desfase:")
    for x in sorted(res, key=lambda x: -abs(x[1]))[:12]:
        print(f"  {x[3]:3} {x[4][:34]:34} {x[0]:6} {x[1]:+7.1f} ms  compas {'ok' if x[2] == 0 else x[2]}")


if __name__ == "__main__":
    main(sys.argv[1])
