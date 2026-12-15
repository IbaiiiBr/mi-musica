"""Crea un archivo .playlist que Demus (iPhone) puede importar.

Formato descubierto el 15/12/2026 a partir de una lista exportada desde Demus:
JSON en UTF-8 comprimido con XZ sin suma de control (lzma.CHECK_NONE).
Ver docs/FORMATO_DEMUS.md.

Uso:
    python tools/demus_playlist.py entrada.json salida.playlist "Mi lista"
donde entrada.json es una lista de canciones con al menos "id" (videoId de YouTube Music),
"title", "artistName" y "duration" (segundos). Campos opcionales: albumTitle, albumId,
artistId, artwork, artistImage, releaseDate (ISO).
    python tools/demus_playlist.py --leer archivo.playlist   -> muestra el JSON de dentro
"""
import json
import lzma
import sys
from datetime import datetime, timezone

CAMPOS = ["title", "duration", "albumTitle", "id", "albumIndex", "genre", "artistId",
          "albumId", "artistImage", "lyrics", "releaseDate", "artistName", "artwork"]


def ahora_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + \
        f"{datetime.now(timezone.utc).microsecond // 1000:03d}Z"


def cancion_demus(c):
    """Rellena una canción con todos los campos que usa Demus (los que falten, a null)."""
    if not c.get("id") or not c.get("title"):
        raise ValueError(f"Cancion sin id o titulo: {c}")
    s = {k: None for k in CAMPOS}
    s.update({k: v for k, v in c.items() if k in CAMPOS})
    s["albumIndex"] = s["albumIndex"] or 0
    s["duration"] = int(s["duration"] or 0)
    if not s["albumTitle"]:
        s["albumTitle"] = s["title"]
    return s


def crear(canciones, titulo):
    datos = {
        "createdDate": ahora_iso(),
        "title": titulo,
        "itemCount": len(canciones),
        "songs": [cancion_demus(c) for c in canciones],
        "thumbnailUrl": None,
        "thumbnailData": None,
    }
    crudo = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return lzma.compress(crudo, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE)


def leer(ruta):
    with open(ruta, "rb") as f:
        return json.loads(lzma.decompress(f.read()).decode("utf-8"))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--leer":
        print(json.dumps(leer(sys.argv[2]), ensure_ascii=False, indent=2))
    elif len(sys.argv) == 4:
        with open(sys.argv[1], encoding="utf-8") as f:
            canciones = json.load(f)
        with open(sys.argv[2], "wb") as f:
            f.write(crear(canciones, sys.argv[3]))
        print(f"OK: {len(canciones)} canciones -> {sys.argv[2]}")
    else:
        print(__doc__)
        sys.exit(1)
