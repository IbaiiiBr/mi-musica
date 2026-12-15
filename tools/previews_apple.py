"""Busca el fragmento de 30 s de Apple (vista previa de iTunes) de cada candidata.

Solo acepta un resultado si coincide el título (sin paréntesis), algún artista y la
duración (+-8 s; si no hay coincidencia de duración se admite +-25 s como "aproximado").
Caché en data/cache/apple_<id>.json (los fallos de red NO se guardan).
Añade a data/candidatas.json: "preview", "appleId", "appleCoincidencia".

Apple limita el número de búsquedas por minuto: se va despacio a propósito.
"""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

CACHE = "data/cache"
PAUSA = 3.2


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", s)


def base(t):
    t = re.sub(r"[\(\[].*?[\)\]]", " ", t or "")
    t = re.split(r"\s[-–—]\s", t)[0]
    return norm(t)


def palabras_artista(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return set(re.findall(r"[a-z0-9]+", s))


def artista_ok(c, nombre_apple):
    na = norm(nombre_apple)
    for a in c["artists"]:
        if norm(a) and (norm(a) in na or na in norm(a)):
            return True
    # "Hector "El Father"" vs "Héctor el Father", "Tito El Bambino"...
    pa = palabras_artista(nombre_apple)
    return any(len(palabras_artista(a) & pa) >= 2 for a in c["artists"])


def itunes(term):
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": term, "country": "ES", "media": "music", "entity": "song", "limit": 50})
    req = urllib.request.Request(url, headers={"User-Agent": "seleccion-musical-personal/0.1"})
    return json.loads(urllib.request.urlopen(req, timeout=25).read())["results"]


def elegir(c, resultados):
    mejores = []
    for r in resultados:
        if not r.get("previewUrl") or base(r.get("trackName")) != base(c["title"]):
            continue
        if not artista_ok(c, r.get("artistName")):
            continue
        dif = abs((r.get("trackTimeMillis") or 0) / 1000 - c["duration"])
        mejores.append((dif, r))
    if not mejores:
        return None
    dif, r = min(mejores, key=lambda x: x[0])
    if dif > 25:
        return None
    return {"preview": r["previewUrl"], "appleId": r["trackId"],
            "appleCoincidencia": "exacta" if dif <= 8 else "aproximada",
            "appleTitulo": r["trackName"], "appleArtista": r["artistName"]}


def buscar(c):
    ruta = f"{CACHE}/apple_{c['id']}.json"
    if os.path.exists(ruta):
        return json.load(open(ruta, encoding="utf-8"))
    titulo = re.sub(r"[\(\[].*?[\)\]]", " ", c["title"]).strip()
    consultas = [f"{c['artists'][0]} {titulo}", titulo]
    datos = None
    for q in consultas:
        res = None
        for i in range(6):
            try:
                res = itunes(q)
                break
            except Exception as e:
                print("   fallo Apple:", str(e)[:70], "- espero", flush=True)
                time.sleep(30 * (i + 1))
        time.sleep(PAUSA)
        if res is None:
            return None          # fallo de red: no se guarda
        datos = elegir(c, res)
        if datos:
            break
    json.dump(datos, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    return datos


def main(ruta="data/candidatas.json"):
    cand = json.load(open(ruta, encoding="utf-8"))
    con = 0
    for n, c in enumerate(cand, 1):
        d = buscar(c)
        for k in ("preview", "appleId", "appleCoincidencia"):
            c.pop(k, None)
        if d:
            c.update({k: d[k] for k in ("preview", "appleId", "appleCoincidencia")})
            con += 1
        if n % 25 == 0:
            print(f"{n}/{len(cand)} - con fragmento: {con}", flush=True)
            json.dump(cand, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(cand, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"FIN: {con} de {len(cand)} con fragmento de Apple", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
