"""Paso 3: añade a cada candidata el segundo donde empieza su estribillo ("inicio").

Usa la letra sincronizada de LRCLIB, SOLO si su duración coincide con la de la versión de
YouTube Music (+-3 s), para no tomar tiempos de otra versión. El estribillo es el par de
líneas seguidas que más se repite (tools/build_entry.py:structure).
Sin letra fiable, la app empieza a un tercio de la canción.
Caché en data/cache/lrc_<id>.json. Modifica data/candidatas.json en el sitio.
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from build_entry import lrclib_all, parse_lrc, structure  # noqa: E402

CACHE = "data/cache"


def titulo_limpio(t):
    t = re.sub(r"[\(\[].*?[\)\]]", " ", t)
    t = re.split(r"\s[-–—]\s", t)[0]
    return re.sub(r"\s+", " ", t).strip()


def buscar(c):
    ruta = f"{CACHE}/lrc_{c['id']}.json"
    if os.path.exists(ruta):
        return json.load(open(ruta, encoding="utf-8"))
    res = None
    for i in range(6):
        try:
            res = lrclib_all(c["artists"][0], titulo_limpio(c["title"]))
            break
        except Exception as e:
            print("   fallo LRCLIB:", str(e)[:80], flush=True)
            time.sleep(15 * (i + 1))          # "demasiadas peticiones": esperar más cada vez
    if res is None:
        return None                           # fallo de red: NO se guarda, se reintenta otro día
    buenas = [r for r in res if r.get("syncedLyrics") and r.get("duration")
              and abs(r["duration"] - c["duration"]) <= 3]
    datos = None
    if buenas:
        mejor = min(buenas, key=lambda r: abs(r["duration"] - c["duration"]))
        lineas = parse_lrc(mejor["syncedLyrics"])
        est = structure(lineas, c["duration"])
        datos = {"lrclibId": mejor["id"], "vocalStart": est.get("vocalStart"),
                 "chorusStarts": est.get("chorusStarts"), "chorusLine": est.get("chorusLine")}
    json.dump(datos, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    time.sleep(0.6)
    return datos


def main(ruta="data/candidatas.json"):
    cand = json.load(open(ruta, encoding="utf-8"))
    con = 0
    for n, c in enumerate(cand, 1):
        d = buscar(c)
        c.pop("inicio", None)
        c.pop("inicioFuente", None)
        if d and d.get("chorusStarts"):
            # empieza 1 s antes del primer estribillo, dejando al menos 30 s hasta el final
            ini = max(0, min(d["chorusStarts"][0] - 1, c["duration"] - 32))
            c["inicio"] = round(ini, 1)
            c["inicioFuente"] = "estribillo"
            c["estribillo"] = d.get("chorusLine")
            con += 1
        if n % 50 == 0:
            print(f"{n}/{len(cand)} - con estribillo: {con}", flush=True)
    json.dump(cand, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"FIN: {con} de {len(cand)} con estribillo detectado", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
