"""Portadas de las canciones (las de YouTube Music) y meterlas dentro de los archivos de la app.

  python -X utf8 -I tools/dj/portadas.py bajar          -> data/portadas/<videoId>.jpg (320 px, privado)
  python -X utf8 -I tools/dj/portadas.py meter normal   -> mete las portadas en mezclas/normal.m4a
  python -X utf8 -I tools/dj/portadas.py meter fiesta   -> idem en mezclas/fiesta.m4a

Las portadas van dentro de la lista de canciones del archivo (base64), asi la app las tiene sin internet.
"""
import base64
import io
import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "data" / "portadas"
LADO = 320


def bajar():
    from ytmusicapi import YTMusic
    yt = YTMusic()
    CARPETA.mkdir(parents=True, exist_ok=True)
    canc = json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))
    faltan = []
    for c in canc:
        f = CARPETA / f"{c['videoId']}.jpg"
        if f.exists():
            continue
        try:
            t = yt.get_watch_playlist(c["videoId"], limit=1)["tracks"][0]
            url = t["thumbnail"][-1]["url"]
            datos = urllib.request.urlopen(url, timeout=30).read()
            im = Image.open(io.BytesIO(datos)).convert("RGB")
            w, h = im.size
            lado = min(w, h)  # recorte cuadrado (por si es un fotograma de video)
            im = im.crop(((w - lado) // 2, (h - lado) // 2, (w + lado) // 2, (h + lado) // 2)).resize((LADO, LADO), Image.LANCZOS)
            im.save(f, quality=82, optimize=True)
            print("ok", c["t"][:40], flush=True)
        except Exception as e:  # noqa: BLE001
            faltan.append(c["t"])
            print("FALTA", c["t"][:40], e, flush=True)
        time.sleep(1.0)
    print("faltan:", faltan)


def meter(nombre):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from mezclar import incrustar_lista
    m4a = RAIZ / "mezclas" / f"{nombre}.m4a"
    sesion = json.loads((RAIZ / "mezclas" / f"{nombre}.json").read_text(encoding="utf-8"))
    n = 0
    for c in sesion["canciones"]:
        f = CARPETA / f"{c['videoId']}.jpg"
        if f.exists():
            c["portada"] = "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode()
            n += 1
    copia = m4a.with_suffix(".sin_portadas.m4a")
    shutil.move(m4a, copia)
    incrustar_lista(copia, m4a, sesion)
    copia.unlink()
    print(f"{nombre}: {n}/{len(sesion['canciones'])} portadas metidas; {m4a.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    if sys.argv[1] == "bajar":
        bajar()
    else:
        meter(sys.argv[2])
