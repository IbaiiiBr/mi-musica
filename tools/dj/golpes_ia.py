"""Golpes y primeros tiempos de cada cancion entera segun el modelo de IA "Beat This!".

Se guardan en data/cache/golpes_ia_<videoId>.json ({"b": [...], "d": [...]}, segundos) para que el
mezclador corrija su rejilla EN EL TRAMO EXACTO de cada entrada y salida (las canciones con tempo
no del todo constante se desvian de una rejilla perfecta en algunos tramos).

Uso: python -X utf8 -I tools/dj/golpes_ia.py            (las que falten)
     python -X utf8 -I tools/dj/golpes_ia.py <videoId>.. (rehacer esas)
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analizar import cargar, pulsos_ia  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


def ruta_cache(vid):
    return RAIZ / f"data/cache/golpes_ia_{vid}.json"


def main():
    pedidas = sys.argv[1:]
    ids = pedidas or [x["videoId"] for x in json.loads((RAIZ / "data/mi_playlist_generos.json")
                                                         .read_text(encoding="utf-8"))]
    hechas = 0
    for i, vid in enumerate(ids):
        if not pedidas and ruta_cache(vid).exists():
            continue
        ruta = next((RAIZ / "musica").glob(f"{vid}.*"), None)
        if ruta is None:
            print("sin audio:", vid)
            continue
        t = time.time()
        b, d = pulsos_ia(cargar(ruta))
        ruta_cache(vid).write_text(json.dumps({"b": [round(float(x), 3) for x in b],
                                               "d": [round(float(x), 3) for x in d]}), encoding="utf-8")
        hechas += 1
        print(f"{i + 1}/{len(ids)} {vid} {len(b)} golpes {time.time() - t:.1f}s", flush=True)
    print("hechas:", hechas)


if __name__ == "__main__":
    main()
