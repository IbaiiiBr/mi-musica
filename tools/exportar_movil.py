"""Copia las candidatas a la página del móvil (player-web/elegir/candidatas.json),
solo con los campos que usa la página, para que cargue rápido en el iPhone."""
import json
import re

CAMPOS = ["id", "title", "artists", "year", "album", "duration", "reproduccionesTexto",
          "portada", "deezerId", "preview"]

cand = json.load(open("data/candidatas.json", encoding="utf-8"))
salida = []
for c in cand:
    x = {k: c[k] for k in CAMPOS if c.get(k) is not None}
    # portada a 400x400 (las de YouTube Music aceptan cambiar el tamaño en la URL)
    if x.get("portada"):
        x["portada"] = re.sub(r"=w\d+-h\d+", "=w400-h400", x["portada"])
    salida.append(x)
json.dump(salida, open("player-web/elegir/candidatas.json", "w", encoding="utf-8"),
          ensure_ascii=False, separators=(",", ":"))
print(len(salida), "candidatas;",
      sum(1 for x in salida if x.get("deezerId")), "con Deezer,",
      sum(1 for x in salida if x.get("preview")), "con Apple,",
      sum(1 for x in salida if not x.get("deezerId") and not x.get("preview")), "sin audio")
