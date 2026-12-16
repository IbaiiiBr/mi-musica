"""Comprueba que la rejilla de pulsos encaja con los golpes de la cancion de principio a fin.

Para cada ventana de 16 s busca el desfase (+-120 ms) que mejor alinea los golpes con la rejilla.
Si el desfase se mueve mas de ~25 ms a lo largo de la cancion, la rejilla deriva (tempo no fijo).
Salida: data/analisis/_rejilla.json  {id: {"deriva_ms", "nitidez", "ok"}}
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from analizar import SR, cargar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


def revisar(vid):
    an = json.loads((RAIZ / f"data/analisis/{vid}.json").read_text(encoding="utf-8"))
    y = cargar(next((RAIZ / "musica").glob(f"{vid}.*")))
    hop = 128
    oenv = librosa.onset.onset_strength(y=y, sr=SR, hop_length=hop)
    tt = np.arange(len(oenv)) * hop / SR
    per, t0 = an["periodo"], an["t0"]
    desf = np.linspace(-0.12, 0.12, 97)
    res, nit = [], []
    for w0 in np.arange(10, an["duracion"] - 20, 16):
        k = np.arange(np.ceil((w0 - t0) / per), np.floor((w0 + 16 - t0) / per))
        g = t0 + k * per
        s = np.array([np.interp(g + d, tt, oenv).mean() for d in desf])
        if s.max() <= 0:
            continue
        res.append(desf[int(np.argmax(s))])
        nit.append(s.max() / (np.median(s) + 1e-9))
    res = np.array(res) * 1000
    deriva = float(np.percentile(res, 90) - np.percentile(res, 10)) if len(res) > 2 else 999
    centro = float(np.median(res)) if len(res) else 0
    return {"deriva_ms": round(deriva, 1), "desfase_ms": round(centro, 1),
            "nitidez": round(float(np.median(nit)), 2), "ok": deriva < 30 and abs(centro) < 25}


if __name__ == "__main__":
    f = RAIZ / "data/analisis/_rejilla.json"
    R = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    ids = [p.stem for p in (RAIZ / "data/analisis").glob("*.json") if not p.stem.startswith("_")]
    for vid in ids:
        if vid in R:
            continue
        R[vid] = revisar(vid)
        print(vid, R[vid], flush=True)
    f.write_text(json.dumps(R), encoding="utf-8")
    ok = sum(r["ok"] for r in R.values())
    print(f"rejilla buena: {ok}/{len(R)}")
