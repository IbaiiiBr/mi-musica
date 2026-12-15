"""Paso 1 de las candidatas: descarga de YouTube Music los datos de cada artista.

Por cada artista de data/artistas.json:
  - su lista "Canciones" (todas sus canciones y colaboraciones, ordenadas por YouTube Music
    de más a menos escuchada) -> data/cache/artista_<id>.json
  - los álbumes/singles de sus primeras TOP canciones, que dan el AÑO y las REPRODUCCIONES
    reales de cada pista -> data/cache/album_<id>.json
Todo queda en caché: si se corta, se vuelve a lanzar y sigue donde iba.
"""
import json
import os
import sys
import time

from ytmusicapi import YTMusic

CACHE = "data/cache"
TOP = 120         # canciones por artista de las que se mira el álbum
PAUSA = 0.25


def guardar(ruta, datos):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    os.replace(tmp, ruta)


def cargar(ruta):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    return None


def reintentar(fn, *a, **k):
    for i in range(4):
        try:
            return fn(*a, **k)
        except Exception as e:  # red o cambios puntuales de YouTube
            print("   fallo:", str(e)[:120], "- reintento", i + 1, flush=True)
            time.sleep(3 * (i + 1))
    return None


def limpiar_pista(t):
    return {
        "videoId": t.get("videoId"),
        "title": t.get("title"),
        "artists": [{"name": a.get("name"), "id": a.get("id")} for a in (t.get("artists") or [])],
        "album": t.get("album"),
        "duration_seconds": t.get("duration_seconds"),
        "isExplicit": t.get("isExplicit"),
        "videoType": t.get("videoType"),
        "views": t.get("views"),
        "trackNumber": t.get("trackNumber"),
        "thumbnails": t.get("thumbnails"),
        "isAvailable": t.get("isAvailable"),
    }


def main():
    os.makedirs(CACHE, exist_ok=True)
    yt = YTMusic(language="en", location="ES")
    artistas = json.load(open("data/artistas.json", encoding="utf-8"))
    vistos = set()
    for n, a in enumerate(artistas, 1):
        if a.get("mismo_canal_que") or a.get("excluido") or a["id"] in vistos:
            continue
        vistos.add(a["id"])
        ruta = f"{CACHE}/artista_{a['id']}.json"
        datos = cargar(ruta)
        if datos is None:
            info = reintentar(yt.get_artist, a["id"])
            if not info:
                print(f"[{n}] {a['nombre']}: NO se pudo leer el artista", flush=True)
                continue
            pistas = []
            b = (info.get("songs") or {}).get("browseId")
            if b:
                pl = reintentar(yt.get_playlist, b, limit=None)
                pistas = [limpiar_pista(t) for t in (pl or {}).get("tracks", [])]
            if not pistas:
                pistas = [limpiar_pista(t) for t in (info.get("songs") or {}).get("results", [])]
            datos = {
                "nombre": a["nombre"], "id": a["id"], "nombreYT": info.get("name"),
                "imagen": (info.get("thumbnails") or [{}])[-1].get("url"),
                "suscriptores": info.get("subscribers"),
                "oyentesMensuales": info.get("monthlyListeners"),
                "canciones": pistas,
            }
            guardar(ruta, datos)
            time.sleep(PAUSA)
        print(f"[{n}] {a['nombre']}: {len(datos['canciones'])} canciones", flush=True)

        albums = []
        for t in datos["canciones"][:TOP]:
            al = (t.get("album") or {})
            if al.get("id") and al["id"] not in albums:
                albums.append(al["id"])
        nuevos = 0
        for aid in albums:
            r = f"{CACHE}/album_{aid}.json"
            if os.path.exists(r):
                continue
            al = reintentar(yt.get_album, aid)
            if al is None:
                guardar(r, {"error": True})
                continue
            guardar(r, {
                "id": aid, "title": al.get("title"), "type": al.get("type"),
                "year": al.get("year"),
                "artists": [{"name": x.get("name"), "id": x.get("id")} for x in (al.get("artists") or [])],
                "thumbnails": al.get("thumbnails"),
                "tracks": [limpiar_pista(t) for t in al.get("tracks", [])],
            })
            nuevos += 1
            time.sleep(PAUSA)
        print(f"     albumes: {len(albums)} ({nuevos} nuevos)", flush=True)
    print("FIN", flush=True)


if __name__ == "__main__":
    sys.exit(main())
