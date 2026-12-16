"""Elige el trozo de cada cancion que suena en la sesion: donde ENTRA y donde SALE.

Entrada (inicio):
  - Con letra sincronizada fiable: el PRIMER estribillo que empiece despues de los 12 s y deje
    sitio para ~1 minuto. Compas mas cercano; si cae despues de la primera palabra (+0.3 s) se
    usa el anterior, para no cortar la entrada del cantante.
  - Sin letra: lo que dio el analisis de sonido (bloque mas repetido y con mas energia).
Salida (fin): se prueban largos de 12 a 40 compases (multiplos de 4 = frases) que duren
  40-85 s y se puntua cada final:
    + empieza una frase cantada justo ahi (la anterior ya termino)
    + acaba de terminar el estribillo (empieza la linea siguiente al ultimo verso del estribillo)
    - se corta a mitad de un verso
    - lejos de ~60 s
Escribe en data/analisis/<id>.json: estribillo_compas, estribillo_s, cuerpo_compases,
fuente_estribillo, fin_motivo. Informa de cuantas veces coinciden sonido y letra.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
OBJ = 60.0


def cargar_letra(vid):
    fl = RAIZ / f"data/cache/lrcdj_{vid}.json"
    return json.loads(fl.read_text(encoding="utf-8")) if fl.exists() else None


def grupos_estribillo(ests):
    """Inicios de pares repetidos agrupados por estribillo (< 25 s entre si)."""
    grupos = []
    for t in sorted(ests):
        if not grupos or t - grupos[-1][-1] > 25:
            grupos.append([t])
        else:
            grupos[-1].append(t)
    return grupos


def puntuar_fin(te, dur_trozo, lineas, fin_estribillos):
    p = -abs(dur_trozo - OBJ) / 12
    motivo = []
    if lineas:
        inicios = [t for t, _ in lineas]
        # linea que suena en te
        previas = [t for t in inicios if t <= te]
        sig = [t for t in inicios if t > te]
        if any(abs(t - te) <= 0.45 for t in inicios) or (sig and sig[0] - te <= 0.6):
            p += 2.0
            motivo.append("frase nueva")
        elif previas:
            desde = te - previas[-1]
            hueco = (sig[0] - previas[-1]) if sig else 99
            largo = min(hueco, 5.0)
            if 0.6 < desde < largo - 0.4:
                p -= 2.5
                motivo.append("mitad de verso")
            elif desde >= largo - 0.4:
                p += 0.8
                motivo.append("pausa")
        if any(abs(te - f) <= 1.2 for f in fin_estribillos):
            p += 3.0
            motivo.append("fin de estribillo")
    return p, ",".join(motivo) or "compas"


def mejor_final(t_ini, barlen, dur, lineas, fin_estribillos):
    mejor = None
    for nb in range(12, 44, 4):
        te = t_ini + nb * barlen
        d = nb * barlen
        if d < 38 or d > 88 or te > dur - 1.5:
            continue
        p, motivo = puntuar_fin(te, d, lineas, fin_estribillos)
        if mejor is None or p > mejor[0]:
            mejor = (p, nb, motivo)
    if mejor is None:  # cancion corta: lo que quepa
        nb = max(8, int((dur - 1.5 - t_ini) / barlen) // 4 * 4)
        mejor = (0, nb, "lo que cabe")
    return mejor


def main():
    canc = json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))
    coinciden = comparadas = por_letra = 0
    motivos = {}
    for c in canc:
        fa = RAIZ / f"data/analisis/{c['videoId']}.json"
        if not fa.exists():
            continue
        an = json.loads(fa.read_text(encoding="utf-8"))
        if "estribillo_sonido" not in an:
            an["estribillo_sonido"] = an["estribillo_compas"]
        letra = cargar_letra(c["videoId"])
        lineas = (letra or {}).get("lineas") or []
        per, fb, dur = an["periodo"], an["primer_compas"], an["duracion"]
        barlen = 4 * per
        t_sonido = fb + an["estribillo_sonido"] * barlen
        elegido, fuente = an["estribillo_sonido"], "sonido"
        fin_estribillos = []
        if letra and letra.get("estribillos"):
            comparadas += 1
            coinciden += any(abs(t - t_sonido) <= 2.5 for t in letra["estribillos"])
            grupos = grupos_estribillo(letra["estribillos"])
            # fin de cada estribillo: inicio de la linea que sigue al ultimo par del grupo + 1 linea
            inicios = [t for t, _ in lineas]
            for g in grupos:
                ult = g[-1]
                idx = inicios.index(ult) if ult in inicios else None
                if idx is not None and idx + 2 < len(inicios):
                    fin_estribillos.append(inicios[idx + 2])
            for g in grupos:
                tc = g[0]
                if tc < 12 or tc + 40 > dur - 3:
                    continue
                b = int(round((tc - fb) / barlen))
                if fb + b * barlen > tc + 0.3:
                    b -= 1
                if b >= 0:
                    elegido, fuente = b, "letra"
                    break
        por_letra += fuente == "letra"
        t_ini = fb + elegido * barlen
        # final: largos en frases de 4 compases
        mejor = mejor_final(t_ini, barlen, dur, lineas, fin_estribillos)
        # segunda parte (para una cancion que sale dos veces): el siguiente estribillo que empiece
        # despues de que acabe la primera; si no hay, justo a continuacion de la primera
        fin1 = t_ini + mejor[1] * barlen
        t2 = None
        if letra and letra.get("estribillos"):
            for g in grupos_estribillo(letra["estribillos"]):
                if g[0] >= fin1 - 2 and g[0] + 40 <= dur - 3:
                    t2 = g[0]
                    break
        b2 = int(round(((t2 if t2 is not None else fin1) - fb) / barlen))
        if t2 is not None and fb + b2 * barlen > t2 + 0.3:
            b2 -= 1
        if fb + b2 * barlen + 40 <= dur - 1.5:
            m2 = mejor_final(fb + b2 * barlen, barlen, dur, lineas, fin_estribillos)
            an["estribillo2_compas"], an["cuerpo2_compases"] = int(b2), int(m2[1])
        an["estribillo_compas"] = int(elegido)
        an["estribillo_s"] = round(t_ini, 3)
        an["cuerpo_compases"] = int(mejor[1])
        an["fin_motivo"] = mejor[2]
        an["fuente_estribillo"] = fuente
        motivos[mejor[2]] = motivos.get(mejor[2], 0) + 1
        fa.write_text(json.dumps(an, ensure_ascii=False), encoding="utf-8")
    print(f"entrada elegida por letra: {por_letra}; el sonido acerto un estribillo de la letra en "
          f"{coinciden}/{comparadas}")
    print("motivos del final:", dict(sorted(motivos.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
