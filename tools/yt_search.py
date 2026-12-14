"""Busca en YouTube y lista resultados (id, titulo, canal, duracion).

Uso: python tools/yt_search.py "Daddy Yankee Gasolina"
Lee la pagina publica de resultados de busqueda (sin API key).
"""
import json
import re
import sys
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def search(query, limit=8):
    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": query, "hl": "es", "gl": "ES"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9"})
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
    if not m:
        return []
    data = json.loads(m.group(1))
    out = []

    def walk(node):
        if isinstance(node, dict):
            if "videoRenderer" in node:
                v = node["videoRenderer"]
                out.append({
                    "id": v.get("videoId"),
                    "title": "".join(r.get("text", "") for r in v.get("title", {}).get("runs", [])),
                    "channel": "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", [])),
                    "length": v.get("lengthText", {}).get("simpleText"),
                    "views": v.get("viewCountText", {}).get("simpleText"),
                })
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for val in node:
                walk(val)

    walk(data)
    return out[:limit]


def to_seconds(length):
    if not length:
        return None
    parts = [int(p) for p in length.split(":")]
    s = 0
    for p in parts:
        s = s * 60 + p
    return s


if __name__ == "__main__":
    for r in search(" ".join(sys.argv[1:])):
        print(json.dumps(r, ensure_ascii=False))
