"""Decide el orden de la sesion (recocido simulado sobre la permutacion).

Coste de pasar de A a B:
  - mismo genero que la anterior (y que la de hace 2) -> penaliza: queremos variedad constante
  - misma epoca 3 veces seguidas -> penaliza
  - artista principal repetido o 2+ artistas compartidos -> penaliza
  - tempos incompatibles (ni igual, ni doble/mitad, +-6%) -> penaliza (habra corte con eco)
  - tonalidades lejanas en la rueda Camelot -> penaliza un poco
Restricciones blandas: versiones (original/remix) a >= 35 posiciones;
las dos "La Forma en Que Me Miras" a >= 80.
Salida: data/sesion_orden.json
"""
import json
import math
import random
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


def artistas(s):
    return [norm(p) for p in re.split(r",| y ", s) if p.strip()]


def era(anio):
    return 0 if anio <= 2012 else 1 if anio <= 2017 else 2 if anio <= 2021 else 3


def ratio_tempo(a, b):
    """Desviacion minima entre tempos contando doble/mitad."""
    return min(abs(b * k / a - 1) for k in (0.5, 1, 2))


def camelot_dist(a, b):
    na, la = int(a[:-1]), a[-1]
    nb, lb = int(b[:-1]), b[-1]
    d = min((na - nb) % 12, (nb - na) % 12)
    return d + (0 if la == lb else 1)


def main(semilla=7):
    canc = json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))
    mp = json.loads((RAIZ / "data/mi_playlist.json").read_text(encoding="utf-8"))["canciones"]
    info = []
    for c, m in zip(canc, mp):
        fa = RAIZ / f"data/analisis/{c['videoId']}.json"
        if not fa.exists():
            print("sin analizar (se omite):", c["t"])
            continue
        an = json.loads((RAIZ / f"data/analisis/{c['videoId']}.json").read_text(encoding="utf-8"))
        info.append({**c, "bpm": an["bpm"], "cam": an["tonalidad"]["camelot"],
                     "arts": artistas(c["a"]), "version_de": m.get("version_de")})
    n = len(info)
    # parejas que deben ir separadas
    titulo = {norm(x["t"]): i for i, x in enumerate(info)}
    separar = []
    for i, x in enumerate(info):
        if x["version_de"]:
            j = titulo.get(norm(x["version_de"]))
            if j is None:
                continue
            separar.append((i, j, 35))
    forma = [i for i, x in enumerate(info) if norm(x["t"]).startswith("la forma en que me miras")]
    if len(forma) == 2:
        separar.append((forma[0], forma[1], 80))
    # todas las canciones con el mismo titulo base tambien separadas (p.ej. Ayer / Ayer 2)
    base = lambda t: re.sub(r"\s*(\(.*|-.*|\d+)$", "", norm(t)).strip()  # noqa: E731
    for i in range(n):
        for j in range(i + 1, n):
            if base(info[i]["t"]) == base(info[j]["t"]) and not any({a, b} == {i, j} for a, b, _ in separar):
                separar.append((i, j, 35))

    def par(a, b):
        A, B = info[a], info[b]
        c = 0.0
        if A["genero"] == B["genero"]:
            c += 2.0
        if A["arts"][0] == B["arts"][0]:
            c += 4.0
        elif len(set(A["arts"]) & set(B["arts"])) >= 1:
            c += 1.2
        r = abs(B["bpm"] / A["bpm"] - 1)  # mezcla larga: tempos parecidos de verdad (sin doble/mitad)
        c += 0 if r <= 0.04 else 0.5 if r <= 0.08 else 4.0
        c += 0.15 * camelot_dist(A["cam"], B["cam"])
        return c

    P = [[par(a, b) for b in range(n)] for a in range(n)]

    def coste(orden):
        pos = {s: k for k, s in enumerate(orden)}
        c = sum(P[orden[k]][orden[k + 1]] for k in range(n - 1))
        for k in range(n - 2):
            x, z = info[orden[k]], info[orden[k + 2]]
            if x["genero"] == z["genero"] and x["genero"] == info[orden[k + 1]]["genero"]:
                c += 3
            elif x["genero"] == z["genero"]:
                c += 0.5
            if era(x["anio"]) == era(info[orden[k + 1]]["anio"]) == era(z["anio"]):
                c += 0.8
        for a, b, d in separar:
            dist = abs(pos[a] - pos[b])
            if dist < d:
                c += 5 + (d - dist) * 0.5
        return c

    rnd = random.Random(semilla)
    orden = list(range(n))
    rnd.shuffle(orden)
    actual = coste(orden)
    mejor, mejor_c = orden[:], actual
    T = 5.0
    pasos = 200000
    for p in range(pasos):
        i, j = sorted(rnd.sample(range(n), 2))
        nuevo = orden[:]
        if rnd.random() < 0.5:
            nuevo[i], nuevo[j] = nuevo[j], nuevo[i]
        else:
            nuevo[i:j + 1] = reversed(nuevo[i:j + 1])
        c = coste(nuevo)
        if c < actual or rnd.random() < math.exp((actual - c) / T):
            orden, actual = nuevo, c
            if c < mejor_c:
                mejor, mejor_c = nuevo[:], c
        T = 5.0 * (0.002 / 5.0) ** (p / pasos)

    # informe
    pos = {s: k for k, s in enumerate(mejor)}
    viol = [(info[a]["t"], info[b]["t"], abs(pos[a] - pos[b]), d) for a, b, d in separar if abs(pos[a] - pos[b]) < d]
    mismos_gen = sum(info[mejor[k]]["genero"] == info[mejor[k + 1]]["genero"] for k in range(n - 1))
    mismo_art = sum(info[mejor[k]]["arts"][0] == info[mejor[k + 1]]["arts"][0] for k in range(n - 1))
    tempo_ok = sum(abs(info[mejor[k + 1]]["bpm"] / info[mejor[k]]["bpm"] - 1) <= 0.08 for k in range(n - 1))
    print(f"coste {mejor_c:.1f} | mismo genero seguido {mismos_gen} | mismo artista seguido {mismo_art} | "
          f"tempos encajables {tempo_ok}/{n - 1} | separaciones incumplidas {viol}")
    (RAIZ / "data/sesion_orden.json").write_text(json.dumps(
        [{"i": info[k]["i"], "videoId": info[k]["videoId"], "t": info[k]["t"], "a": info[k]["a"],
          "genero": info[k]["genero"], "anio": info[k]["anio"], "bpm": info[k]["bpm"], "camelot": info[k]["cam"],
          "parte": info[k].get("parte", 1)}
         for k in mejor], ensure_ascii=False, indent=0), encoding="utf-8")


if __name__ == "__main__":
    main()
