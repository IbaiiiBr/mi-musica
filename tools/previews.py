"""Busca el fragmento de 30 s de cada candidata para la página del móvil.

1) Deezer (búsqueda mucho mejor que la de Apple). Sus enlaces de audio caducan a los 15 min,
   así que solo se guarda el número de canción ("deezerId") y la página pide un enlace
   nuevo a Deezer en el momento.
2) Si Deezer no la tiene: vista previa de Apple (enlace fijo, "preview").

Solo se acepta un resultado si coinciden título (sin paréntesis), algún artista,
remix/no remix y la duración (+-8 s exacta, +-25 s aproximada).
Caché en data/cache/prev_<id>.json (los fallos de red no se guardan).
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import previews_apple as apple  # noqa: E402

CACHE = "data/cache"
UA = {"User-Agent": "seleccion-musical-personal/0.1"}


def es_remix(t):
    return bool(re.search(r"\b(remix|rmx|refix)\b", t or "", re.I))


def deezer(q):
    url = "https://api.deezer.com/search?" + urllib.parse.urlencode({"q": q, "limit": 25})
    for i in range(5):
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read())
            if "error" in d:
                raise RuntimeError(d["error"])
            time.sleep(0.15)
            return d.get("data", [])
        except Exception as e:
            print("   fallo Deezer:", str(e)[:70], flush=True)
            time.sleep(5 * (i + 1))
    return None


def elegir(c, resultados, titulo_de, artista_de, dur_de, rem_de=None):
    mejores = []
    for r in resultados:
        t = titulo_de(r)
        if apple.base(t) != apple.base(c["title"]):
            continue
        if es_remix(rem_de(r) if rem_de else t) != es_remix(c["title"]):
            continue
        if not apple.artista_ok(c, artista_de(r)):
            continue
        mejores.append((abs(dur_de(r) - c["duration"]), r))
    if not mejores:
        return None, None
    dif, r = min(mejores, key=lambda x: x[0])
    if dif > 25:
        return None, None
    return r, ("exacta" if dif <= 8 else "aproximada")


def buscar(c):
    ruta = f"{CACHE}/prev_{c['id']}.json"
    if os.path.exists(ruta):
        return json.load(open(ruta, encoding="utf-8"))
    titulo = re.sub(r"[\(\[].*?[\)\]]", " ", c["title"]).strip()
    consultas = [f'artist:"{a}" track:"{titulo}"' for a in c["artists"][:3]] + [f"{c['artists'][0]} {titulo}"]
    for q in consultas:
        res = deezer(q)
        if res is None:
            return None
        r, coin = elegir(c, res, lambda x: x.get("title"), lambda x: x["artist"]["name"] + " " +
                         " ".join(a.get("name", "") for a in x.get("contributors", [])),
                         lambda x: x.get("duration") or 0,
                         lambda x: (x.get("title") or "") + " " + (x.get("title_version") or ""))
        if r and r.get("preview"):
            datos = {"deezerId": r["id"], "coincidencia": coin, "fuente": "deezer",
                     "encontrado": f'{r["title"]} | {r["artist"]["name"]}'}
            json.dump(datos, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
            return datos
    # Apple como reserva
    datos = None
    for q in [f"{c['artists'][0]} {titulo}", titulo]:
        try:
            res = apple.itunes(q)
        except Exception as e:
            print("   fallo Apple:", str(e)[:70], flush=True)
            return None
        time.sleep(apple.PAUSA)
        r, coin = elegir(c, [x for x in res if x.get("previewUrl")], lambda x: x.get("trackName"),
                         lambda x: x.get("artistName"), lambda x: (x.get("trackTimeMillis") or 0) / 1000)
        if r:
            datos = {"preview": r["previewUrl"], "coincidencia": coin, "fuente": "apple",
                     "encontrado": f'{r["trackName"]} | {r["artistName"]}'}
            break
    json.dump(datos, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    return datos


def main(ruta="data/candidatas.json", limite=None):
    cand = json.load(open(ruta, encoding="utf-8"))
    if limite:
        cand = cand[:int(limite)]
    cuenta = {"deezer": 0, "apple": 0, "nada": 0, "aproximada": 0}
    for n, c in enumerate(cand, 1):
        d = buscar(c)
        for k in ("deezerId", "preview", "coincidencia"):
            c.pop(k, None)
        if d:
            c.update({k: d[k] for k in ("deezerId", "preview", "coincidencia") if k in d})
            cuenta[d["fuente"]] += 1
            cuenta["aproximada"] += d["coincidencia"] == "aproximada"
        else:
            cuenta["nada"] += 1
        if n % 50 == 0:
            print(f"{n}/{len(cand)} {cuenta}", flush=True)
    if not limite:
        json.dump(cand, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("FIN", cuenta, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
