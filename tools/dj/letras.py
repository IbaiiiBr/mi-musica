"""Letra sincronizada (LRCLIB) de cada cancion, para saber donde empieza el estribillo.

Solo se acepta una letra si su duracion coincide con la del audio descargado (+-2.5 s):
asi los tiempos valen para NUESTRO archivo. Cache: data/cache/lrcdj_<videoId>.json
(null = no hay letra fiable; si falla la red no se guarda y se reintenta otro dia).
"""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_entry import lrclib_all, parse_lrc, structure  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CACHE = RAIZ / "data" / "cache"


def titulo_limpio(t):
    t = re.sub(r"[\(\[].*?[\)\]]", " ", t)
    t = re.split(r"\s[-–—]\s", t)[0]
    return re.sub(r"\s+", " ", t).strip()


def letra(c, dur):
    f = CACHE / f"lrcdj_{c['videoId']}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    artista = re.split(r",| y ", c["a"])[0].strip()
    res = None
    for i in range(5):
        try:
            res = lrclib_all(artista, titulo_limpio(c["t"]))
            break
        except Exception as e:  # noqa: BLE001
            print("   fallo LRCLIB:", str(e)[:80], flush=True)
            time.sleep(15 * (i + 1))
    if res is None:
        return None
    buenas = [r for r in res if r.get("syncedLyrics") and r.get("duration") and abs(r["duration"] - dur) <= 2.5]
    datos = None
    if buenas:
        mejor = min(buenas, key=lambda r: abs(r["duration"] - dur))
        lineas = parse_lrc(mejor["syncedLyrics"])
        est = structure(lineas, dur)
        datos = {"lrclibId": mejor["id"], "duracion_letra": mejor["duration"], "lineas": lineas,
                 "estribillos": est.get("chorusStarts"), "linea_estribillo": est.get("chorusLine")}
    f.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    time.sleep(0.7)
    return datos


def main():
    canc = json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))
    con = 0
    for c in canc:
        fa = RAIZ / f"data/analisis/{c['videoId']}.json"
        if not fa.exists():
            continue
        dur = json.loads(fa.read_text(encoding="utf-8"))["duracion"]
        d = letra(c, dur)
        con += bool(d and d.get("estribillos"))
        print(f"{'SI' if d and d.get('estribillos') else '--'} {c['t'][:40]:40} "
              f"{(d or {}).get('estribillos', '')}", flush=True)
    print("con estribillo por letra:", con)


if __name__ == "__main__":
    main()
