"""Elige el compas donde entra cada cancion (su "mejor parte") y lo guarda en el analisis.

  - Con letra sincronizada fiable: el PRIMER estribillo que empiece despues de los 12 s y deje
    sitio para ~1 minuto. Se toma el compas mas cercano; si ese compas cae despues de la
    primera palabra (+0.3 s) se usa el anterior, para no cortar la entrada del cantante.
  - Sin letra: lo que dio el analisis de sonido (bloque mas repetido y con mas energia).
Escribe en data/analisis/<id>.json: estribillo_compas, estribillo_s, fuente_estribillo.
Informa de cuantas veces coinciden sonido y letra (comprobacion cruzada).
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def main(seg_obj=60):
    canc = json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))
    coinciden = comparadas = por_letra = 0
    for c in canc:
        fa = RAIZ / f"data/analisis/{c['videoId']}.json"
        if not fa.exists():
            continue
        an = json.loads(fa.read_text(encoding="utf-8"))
        if "estribillo_sonido" not in an:
            an["estribillo_sonido"] = an["estribillo_compas"]
        fl = RAIZ / f"data/cache/lrcdj_{c['videoId']}.json"
        letra = json.loads(fl.read_text(encoding="utf-8")) if fl.exists() else None
        per, fb, dur = an["periodo"], an["primer_compas"], an["duracion"]
        barlen = 4 * per
        t_sonido = fb + an["estribillo_sonido"] * barlen
        elegido, fuente = an["estribillo_sonido"], "sonido"
        if letra and letra.get("estribillos"):
            ests = sorted(letra["estribillos"])
            comparadas += 1
            coinciden += any(abs(t - t_sonido) <= 2.5 for t in ests)
            # agrupar inicios de pares dentro del mismo estribillo (< 25 s): quedarse con el primero
            grupos = []
            for t in ests:
                if not grupos or t - grupos[-1][-1] > 25:
                    grupos.append([t])
                else:
                    grupos[-1].append(t)
            for g in grupos:
                tc = g[0]
                if tc < 12 or tc + seg_obj > dur - 3:
                    continue
                b = int(round((tc - fb) / barlen))
                if fb + b * barlen > tc + 0.3:
                    b -= 1
                if b >= 0:
                    elegido, fuente = b, "letra"
                    break
        por_letra += fuente == "letra"
        an["estribillo_compas"] = int(elegido)
        an["estribillo_s"] = round(fb + elegido * barlen, 3)
        an["fuente_estribillo"] = fuente
        fa.write_text(json.dumps(an, ensure_ascii=False), encoding="utf-8")
    print(f"entrada elegida por letra: {por_letra}; el sonido acerto un estribillo de la letra en "
          f"{coinciden}/{comparadas}")


if __name__ == "__main__":
    main()
