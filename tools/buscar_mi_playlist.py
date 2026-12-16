"""Busca en YouTube Music cada cancion de data/mi_playlist.json.

Usa la busqueda filtrada a "songs" (pistas de estudio, audio limpio sin intros de
videoclip). Puntua por parecido de titulo y artistas y marca las dudosas.
Salida: data/mi_playlist_yt.json (una entrada por cancion, mismo orden).
Cache: data/cache/busq_<hash>.json
"""
import hashlib
import json
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from ytmusicapi import YTMusic

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "data" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)

# Correcciones revisadas a mano (titulo exacto de mi_playlist.json -> videoId).
_F = RAIZ / "data" / "mi_playlist_fijas.json"  # privado (no se sube): titulo -> videoId elegido a mano
FIJAS = {k: (v["videoId"], v["nota"]) for k, v in json.loads(_F.read_text(encoding="utf-8")).items()} if _F.exists() else {}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


def base(titulo):
    """Titulo sin (feat...), [..], ' - Remix' etc. y marca si es remix."""
    t = titulo.lower()
    remix = bool(re.search(r"remix|rmx", t))
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t)
    t = re.sub(r" - .*$", " ", t)
    t = re.sub(r"\b(remix|rmx)\b.*$", " ", t)
    return " ".join(norm(t)), remix


def artistas(s):
    partes = re.split(r",| y | & |\bx\b", s.lower())
    return {" ".join(norm(p)) for p in partes if norm(p)}


def puntuar(c, r):
    bt, remix = base(c["t"])
    rt, rremix = base(r.get("title") or "")
    sim = SequenceMatcher(None, bt, rt).ratio()
    if bt and (bt in rt or rt in bt):
        sim = max(sim, 0.9)
    ra = {" ".join(norm(a["name"])) for a in r.get("artists") or []}
    ca = artistas(c["a"])
    comunes = sum(1 for a in ca if any(a in x or x in a for x in ra if x))
    p = sim * 2 + min(comunes, 3) * 0.6
    if remix != rremix:
        p -= 1.5
    return p, sim, comunes, remix == rremix


def buscar(yt, c):
    q = f'{c["t"]} {c["a"]}'
    h = hashlib.md5(q.encode()).hexdigest()[:16]
    f = CACHE / f"busq_{h}.json"
    if f.exists():
        res = json.loads(f.read_text(encoding="utf-8"))
    else:
        res = None
        for intento in range(4):
            try:
                res = yt.search(q, filter="songs", limit=10)
                break
            except Exception as e:  # noqa: BLE001
                print("  reintento", intento, e, file=sys.stderr)
                time.sleep(3 * (intento + 1))
        if res is None:
            return None, []
        f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        time.sleep(0.4)
    puntos = []
    for r in res:
        if not r.get("videoId"):
            continue
        p, sim, com, rx = puntuar(c, r)
        puntos.append((p, sim, com, rx, r))
    puntos.sort(key=lambda x: -x[0])
    return puntos[0] if puntos else None, puntos


def main():
    lista = json.loads((RAIZ / "data" / "mi_playlist.json").read_text(encoding="utf-8"))["canciones"]
    yt = YTMusic()
    salida, dudosas = [], 0
    for i, c in enumerate(lista):
        e = {"i": i, "t": c["t"], "a": c["a"]}
        if c["t"] in FIJAS:
            vid, nota = FIJAS[c["t"]]
            e.update({"videoId": vid, "estado": "revisada", "nota": nota})
            salida.append(e)
            print(f'{i+1:3}/{len(lista)} revisada {c["t"][:40]:40} -> {nota}')
            continue
        mejor, todos = buscar(yt, c)
        if not mejor:
            e["estado"] = "sin_resultado"
            dudosas += 1
        else:
            p, sim, com, rx, r = mejor
            e.update({
                "videoId": r["videoId"],
                "yt_titulo": r.get("title"),
                "yt_artistas": ", ".join(a["name"] for a in r.get("artists") or []),
                "yt_album": (r.get("album") or {}).get("name"),
                "duracion": r.get("duration_seconds"),
                "puntos": round(p, 2),
            })
            ok = sim >= 0.8 and com >= 1 and rx
            e["estado"] = "ok" if ok else "dudosa"
            if not ok:
                dudosas += 1
                e["alternativas"] = [
                    {"videoId": x[4]["videoId"], "titulo": x[4].get("title"),
                     "artistas": ", ".join(a["name"] for a in x[4].get("artists") or []),
                     "puntos": round(x[0], 2)}
                    for x in todos[1:4]
                ]
        salida.append(e)
        print(f'{i+1:3}/{len(lista)} {e["estado"]:6} {c["t"][:40]:40} -> {e.get("yt_titulo","")}')
    (RAIZ / "data" / "mi_playlist_yt.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    print("dudosas:", dudosas)


if __name__ == "__main__":
    main()
