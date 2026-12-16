"""Etiqueta cada cancion con genero y anio (corregido a mano) para variar la sesion.

Entrada: data/mi_playlist_yt.json + data/cache/anios.json
Salida:  data/mi_playlist_generos.json
Generos: clasico (reggaeton <=2012), reggaeton, trap, dembow, urbano_es (urbano espanol),
         calle (drill/street), fiesta (electro/dance/guaracha).
"""
import collections
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

GRUPOS = {
    "clasico": [2, 3, 4, 7, 37, 38, 50, 62, 63, 64, 65, 71, 73, 86, 116, 124, 177, 176, 179, 33, 135, 69],
    "reggaeton": [0, 1, 5, 6, 8, 9, 10, 19, 22, 23, 24, 25, 26, 27, 30, 36, 40, 47, 48, 52, 54, 57, 67, 68, 72,
                  74, 77, 99, 100, 104, 114, 115, 122, 128, 130, 131, 132, 133, 134, 138, 143, 144, 145, 146,
                  147, 148, 149, 150, 151, 152, 153, 154, 156, 157, 160, 166, 171, 175, 178, 180, 141, 155,
                  105, 139, 173, 21, 90, 172, 183],
    "trap": [11, 20, 32, 34, 35, 39, 42, 49, 51, 53, 75, 76, 78, 79, 80, 81, 82, 83, 84, 85, 87, 88, 89, 91, 92,
             93, 94, 95, 96, 97, 98, 101, 102, 103, 106, 107, 108, 109, 110, 113, 117, 118, 119, 120, 121, 123,
             125, 126, 127, 129, 158, 159, 161, 162, 163, 164, 165, 167, 168, 169, 112, 174, 28],
    "dembow": [12, 13, 14, 15, 17, 41, 111, 43],
    "urbano_es": [16, 18, 29, 170, 66, 31],
    "calle": [45, 46, 56, 58, 59, 60, 61, 137, 136],
    "fiesta": [44, 140, 142, 70, 181, 182, 55],
}
# YouTube Music da a veces el anio de reedicion: estos son los de salida reales
ANIOS = {73: 2003, 141: 2016, 69: 2010, 120: 2016, 135: 2012, 167: 2024, 0: 2024, 176: 2006, 90: 2016,
         112: 2016, 157: 2016, 58: 2023, 155: 2024, 156: 2024, 139: 2025, 66: 2025, 29: 2025, 70: 2025,
         142: 2025, 136: 2025, 44: 2022}


def main():
    d = json.loads((RAIZ / "data/mi_playlist_yt.json").read_text(encoding="utf-8"))
    A = json.loads((RAIZ / "data/cache/anios.json").read_text(encoding="utf-8"))
    G = {i: gen for gen, ids in GRUPOS.items() for i in ids}
    dup = [i for i, c in collections.Counter(i for ids in GRUPOS.values() for i in ids).items() if c > 1]
    falta = [x["i"] for x in d if x["i"] not in G]
    assert not dup and not falta, (dup, falta)
    mp = json.loads((RAIZ / "data/mi_playlist.json").read_text(encoding="utf-8"))["canciones"]
    out = [{"i": x["i"], "videoId": x["videoId"], "t": x["t"], "a": x["a"], "genero": G[x["i"]],
            "anio": int(ANIOS.get(x["i"]) or A[x["videoId"]].get("year")),
            "parte": mp[x["i"]].get("parte", 1)} for x in d]
    (RAIZ / "data/mi_playlist_generos.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(collections.Counter(o["genero"] for o in out))


if __name__ == "__main__":
    main()
