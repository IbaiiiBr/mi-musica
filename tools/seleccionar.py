"""Paso 2 de las candidatas: de los datos de data/cache saca las 1000 candidatas.

Reglas (las del usuario):
  - Años 2004 a 2026 (año del álbum o single en YouTube Music).
  - Al menos uno de sus artistas está en la lista (cuentan las colaboraciones).
  - Sin duplicados: misma canción en single y álbum, remixes, versiones, en vivo, etc.
    Solo se queda la versión con más reproducciones.
  - Popularidad: reproducciones REALES que muestra YouTube Music en el álbum (no inventadas).
Reparto: primero las MIN_POR_ARTISTA más escuchadas de cada artista (para que no lo copen
los 4 más famosos) y el resto hasta TOTAL por reproducciones.

Salida: data/candidatas.json
"""
import glob
import json
import re
import sys
import unicodedata

CACHE = "data/cache"
TOTAL = 1000
MIN_POR_ARTISTA = 8
ANIO_MIN, ANIO_MAX = 2004, 2026
DUR_MIN, DUR_MAX = 95, 480
ANIO_ANTIGUO = 2011          # hasta este año se garantiza un mínimo por año
MIN_POR_ANIO_ANTIGUO = 15

# Palabras que indican que NO es la versión normal de la canción
FUERA = re.compile(
    r"\b(en vivo|live|ac[uú]stic[oa]?|acoustic|sped ?up|slowed|reverb|instrumental|karaoke|"
    r"intro|interlude|interludio|skit|outro|preview|snippet|teaser|a capella|acapella|"
    r"radio edit|clean|8d|nightcore|medley|versi[oó]n [a-z]+|bachata version|cumbia version|"
    r"live session|session|desde|unplugged|tiny desk|mtv)\b", re.I)
ES_REMIX = re.compile(r"\b(remix|rmx|refix)\b", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", s)


def palabras(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " " + re.sub(r"[^a-z0-9]+", " ", s).strip() + " "


def invitados_en_titulo(titulo, artistas):
    """Artistas de la lista que aparecen en un '(feat. ...)' / '(con ...)' del título."""
    partes = re.findall(r"[\(\[](?:feat\.?|ft\.?|featuring|con|with)\s+([^\)\]]+)[\)\]]", titulo or "", re.I)
    texto = palabras(" ".join(partes))
    return {a["nombre"] for a in artistas if partes and palabras(a["nombre"]) in texto}


def titulo_base(t):
    """Título sin paréntesis, corchetes ni ' - ...' (feat, remix, con X...)."""
    t = re.sub(r"[\(\[].*?[\)\]]", " ", t or "")
    t = re.split(r"\s[-–—]\s", t)[0]
    t = re.sub(r"\b(feat|ft|featuring|con|with|prod)\b\.?.*$", " ", t, flags=re.I)
    return norm(t)


def reproducciones(v):
    """'1.2B plays' / '521K plays' / '1,234 plays' -> número. None si no hay dato."""
    if not v:
        return None
    m = re.search(r"([\d.,]+)\s*([KMB])?", v.replace(" ", " "))
    if not m:
        return None
    num = float(m.group(1).replace(",", "")) if m.group(2) else float(re.sub(r"[.,]", "", m.group(1)))
    return int(num * {"K": 1e3, "M": 1e6, "B": 1e9}.get(m.group(2), 1))


def main(salida):
    todos = json.load(open("data/artistas.json", encoding="utf-8"))
    excluidos = {a["id"] for a in todos if a.get("excluido")}
    duos = {a["id"]: a["cuentaComo"] for a in todos if a.get("cuentaComo")}
    artistas = [a for a in todos if not a.get("excluido") and not a.get("cuentaComo")]
    ids_lista = {}                      # id canal -> nombre en la lista del usuario
    for a in artistas:
        if not a.get("mismo_canal_que"):
            ids_lista[a["id"]] = [a["nombre"]]
    ids_lista.update(duos)
    nombres_lista = {norm(a["nombre"]): a["nombre"] for a in artistas}

    albums = {}
    for r in glob.glob(f"{CACHE}/album_*.json"):
        d = json.load(open(r, encoding="utf-8"))
        if not d.get("error"):
            albums[d["id"]] = d

    filas = []
    descartes = {"sin_album": 0, "anio": 0, "version": 0, "duracion": 0, "sin_reprod": 0}
    for r in glob.glob(f"{CACHE}/artista_*.json"):
        d = json.load(open(r, encoding="utf-8"))
        if d["id"] in excluidos:
            continue
        for pos, t in enumerate(d["canciones"]):
            al = albums.get((t.get("album") or {}).get("id"))
            if not al:
                descartes["sin_album"] += 1
                continue
            try:
                anio = int(al.get("year") or 0)
            except ValueError:
                anio = 0
            if not ANIO_MIN <= anio <= ANIO_MAX:
                descartes["anio"] += 1
                continue
            if FUERA.search(t["title"] or "") or FUERA.search(al.get("title") or ""):
                descartes["version"] += 1
                continue
            dur = t.get("duration_seconds") or 0
            if not DUR_MIN <= dur <= DUR_MAX:
                descartes["duracion"] += 1
                continue
            # reproducciones: la misma pista dentro del álbum
            pista_al = next((x for x in al["tracks"] if x.get("videoId") == t.get("videoId")), None) \
                or next((x for x in al["tracks"] if norm(x.get("title")) == norm(t.get("title"))), None)
            vis = reproducciones((pista_al or {}).get("views"))
            if vis is None:
                descartes["sin_reprod"] += 1
                continue
            ids = {a.get("id") for a in t["artists"]} | {a.get("id") for a in al.get("artists", [])}
            de_lista = sorted({n for i in ids if i in ids_lista for n in ids_lista[i]} |
                              {nombres_lista[norm(a["name"])] for a in t["artists"] if norm(a["name"]) in nombres_lista})
            de_lista += sorted(invitados_en_titulo(t["title"], artistas))
            de_lista += duos.get(d["id"], [d["nombre"]])
            thumbs = al.get("thumbnails") or t.get("thumbnails") or []
            filas.append({
                "id": t["videoId"],
                "title": t["title"],
                "artists": [a["name"] for a in t["artists"]],
                "artistIds": [a.get("id") for a in t["artists"]],
                "artistasLista": sorted(set(de_lista)),
                "album": al.get("title"), "albumId": al["id"], "albumType": al.get("type"),
                "year": anio,
                "duration": dur,
                "reproducciones": vis,
                "reproduccionesTexto": pista_al.get("views"),
                "esRemix": bool(ES_REMIX.search(t["title"] or "")),
                "portada": thumbs[-1]["url"] if thumbs else None,
                "portadaPeque": thumbs[0]["url"] if thumbs else None,
                "base": titulo_base(t["title"]),
                "posEnArtista": pos,
            })

    # --- quitar duplicados: mismo título base y algún artista en común ---
    filas.sort(key=lambda f: -f["reproducciones"])
    elegidas, grupos = [], {}
    duplicadas = 0
    for f in filas:
        candidatos = grupos.setdefault(f["base"], [])
        igual = next((g for g in candidatos if set(f["artists"]) & set(g["artists"])
                      or set(f["artistasLista"]) & set(g["artistasLista"])), None)
        if igual:
            duplicadas += 1
            igual["year"] = min(igual["year"], f["year"])          # año original, no la reedición
            igual["artistasLista"] = sorted(set(igual["artistasLista"]) | set(f["artistasLista"]))
            continue
        candidatos.append(f)
        elegidas.append(f)

    # --- reparto ---
    por_artista = {}
    for f in elegidas:
        for n in f["artistasLista"]:
            por_artista.setdefault(n, []).append(f)
    final, ids_final = [], set()
    for n, lst in por_artista.items():
        for f in lst[:MIN_POR_ARTISTA]:
            if f["id"] not in ids_final:
                final.append(f)
                ids_final.add(f["id"])
    # mínimo por año para 2004-2011 (lo antiguo tiene menos reproducciones en YouTube Music)
    for anio in range(ANIO_MIN, ANIO_ANTIGUO + 1):
        ya = sum(f["year"] == anio for f in final)
        for f in (x for x in elegidas if x["year"] == anio and x["id"] not in ids_final):
            if ya >= MIN_POR_ANIO_ANTIGUO:
                break
            final.append(f)
            ids_final.add(f["id"])
            ya += 1
    for f in elegidas:
        if len(final) >= TOTAL:
            break
        if f["id"] not in ids_final:
            final.append(f)
            ids_final.add(f["id"])
    final.sort(key=lambda f: -f["reproducciones"])
    final = final[:max(TOTAL, len(final))]
    for f in final:
        f.pop("base")

    json.dump(final, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cuenta = {n: sum(n in f["artistasLista"] for f in final) for a in artistas for n in [a["nombre"]]}
    print("filas validas:", len(filas), "| duplicadas quitadas:", duplicadas, "| descartes:", descartes)
    print("candidatas:", len(final))
    print("por artista:", sorted(cuenta.items(), key=lambda x: -x[1]))
    print("años:", {y: sum(f["year"] == y for f in final) for y in range(ANIO_MIN, ANIO_MAX + 1)})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/candidatas.json")
