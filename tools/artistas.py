"""Busca en YouTube Music el canal de cada artista de la lista del usuario.

Escribe data/artistas.json: [{"nombre", "id", "encontrado", "suscriptores"}...].
Los que no coinciden exactamente se marcan para revisarlos a mano.
"""
import json
import sys
import time
import unicodedata

from ytmusicapi import YTMusic

ARTISTAS = [
    "4KT", "Aiman Jr.", "Almighty", "Anuel AA", "Arcángel", "Baby Rasta",
    "Baby Rasta & Gringo", "Bad Bunny", "Blessd", "Bryant Myers", "Brytiago",
    "C. Tangana", "Cano", "Chencho Corleone", "Cosculluela", "Daddy Yankee", "Darell",
    "De La Ghetto", "Dei V", "Don Omar", "Duki", "El Alfa", "El Patrón 970", "Farruko",
    "Feid", "Gotay", "Hades66", "Héctor El Father", "J Alvarez", "J Balvin", "JC Reyes",
    "Jhayco", "Jowell & Randy", "Justin Quiles", "KG970", "Kendo Kaponi", "La Pantera",
    "Luar La L", "Lunay", "Maluma", "Myke Towers", "Nicky Jam", "Noriel", "Omar Courtz",
    "Omar Montes", "Ovi", "Ozuna", "Pirlo", "Plan B", "RVFV", "Rels B", "Romeo Santos",
    "Saiko", "Tego Calderón", "Tito El Bambino", "Wisin", "Yan Block", "Yandel",
    "Ñejo & Dálmata", "Ñengo Flow",
]


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s if c.isalnum())


def main(salida):
    yt = YTMusic(language="en", location="ES")
    res = []
    for nombre in ARTISTAS:
        r = yt.search(nombre, filter="artists", limit=5)
        exacto = [x for x in r if norm(x.get("artist", "")) == norm(nombre)]
        elegido = (exacto or r or [None])[0]
        res.append({
            "nombre": nombre,
            "id": elegido and elegido["browseId"],
            "encontrado": elegido and elegido.get("artist"),
            "exacto": bool(exacto),
            "otros": [(x.get("artist"), x["browseId"]) for x in r[:4]],
        })
        print(("OK " if exacto else "?? ") + nombre, "->", res[-1]["encontrado"], res[-1]["id"])
        time.sleep(0.3)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/artistas.json")
