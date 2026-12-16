"""100 canciones recomendadas segun los gustos de la lista del usuario, sacadas de las 1000
candidatas (ya tienen fragmento de Deezer/Apple). Ninguna esta en su lista actual.

Reparto (como su lista): 70 trap/reggaeton 2015-2024, 15 clasicos, 15 calle/dembow/urbano nuevo.
Salida: player-web/extra/candidatas.json (la pagina para elegir con AÑADIR/DESCARTAR).
"""
import json
import re
import unicodedata

ELEGIDAS = [
    # --- trap / reggaeton 2015-2024 ---
    ("Me Mata", "Bad Bunny"), ("Me Ama Me Odia", "Revol"), ("105 F Remix", "KEVVO"),
    ("Simple", "Ozuna"), ("Solita", "Ozuna"), ("China", "Anuel AA"), ("Suave (Remix)", "El Alfa"),
    ("Punto G (Remix)", "Brytiago"), ("Ahora Dice", "Chris Jedi"), ("Ella Fuma", "Plan B"),
    ("Tacos Altos", "Farruko"), ("Bebé", "Ozuna"), ("La Llamada (Remix)", "Noriel"),
    ("Delincuente", "Farruko"), ("Ojala", "Bryant Myers"), ("Si Tu Lo Dejas", "Rvssian"),
    ("Supuestamente", "Ozuna"), ("La Fórmula", "De La Ghetto"), ("Diablita", "Trap Capos"),
    ("Si No Te Quiere", "Ozuna"), ("Yeezy", "Anuel AA"), ("Shaky Shaky (Remix)", "Daddy Yankee"),
    ("Ta To Gucci (Remix)", "Cauty"), ("A Solas (Remix)", "Lunay"), ("Aventura", "Lunay"),
    ("Pa Ti", "Bad Bunny"), ("Un Ratito Mas", "Bryant Myers"), ("Hoy", "Ñengo Flow"),
    ("Fronteamos Porque Podemos", "De La Ghetto"), ("Vuelve", "Daddy Yankee"), ("Dura", "Daddy Yankee"),
    ("Cambio", "Ozuna"), ("Sensualidad", "Hear This Music"), ("Triste", "Bryant Myers"),
    ("Soltero", "Boy Wonder CF"), ("Quieres Enamorarme", "Trap Capos"), ("Gan-Ga (Remix)", "Bryant Myers"),
    ("Krippy Kush", "Farruko"), ("Original", "Arcángel"), ("Desperte Sin Ti (Remix)", "Noriel"),
    ("Medusa", "JHAYCO"), ("Bipolar", "Chris Jedi"), ("Po' encima", "Arcangel"),
    ("Está Cabrón Ser Yo", "Bad Bunny"), ("Safaera", "Bad Bunny"), ("Mia", "Darell"),
    ("Don Don", "Daddy Yankee"), ("Controla", "Brytiago"), ("Me Contagie", "Kendo Kaponi"),
    ("Street Poem", "Anuel AA"), ("Bubalu", "Dj Luian"), ("La Romana", "Bad Bunny"),
    ("Dema Ga Ge Gi Go Gu", "El Alfa"), ("Que Malo", "Bad Bunny"), ("Te Necesito", "Anuel AA"),
    ("Na' Nuevo", "Anuel AA"), ("Balenciaga", "Ozuna"), ("0 Sentimientos", "Jon Z"),
    ("Ganas Sobran", "Bryant Myers"), ("Chambea", "Bad Bunny"), ("Más Que Ayer", "Arcángel"),
    ("Un Bellakeo", "Ozuna"), ("Gato de Noche", "Ñengo Flow"), ("Cuerpo en Venta", "Noriel"),
    ("Te Busco", "Cosculluela"), ("Si Me Toca", "Gotay"), ("Los Dioses", "Anuel AA"),
    ("Pa Ti Estoy", "Ozuna"), ("BAD BOY", "Chris Jedi"), ("Kilerito", "Brytiago"),
    # --- clasicos ---
    ("Gasolina", "Daddy Yankee"), ("Bandoleros", "Don Omar"), ("Pam Pam", "Wisin & Yandel"),
    ("Sensacion Del Bloque", "De La Ghetto"), ("Pasarela", "Ñejo & Dalmata"),
    ("Sexo, Sudor y Calor", "J Alvarez"), ("Somos de Calle", "Daddy Yankee"), ("Pose", "Daddy Yankee"),
    ("Llamado de Emergencia", "Daddy Yankee"), ("Me Estás Tentando", "Wisin"), ("Salió El Sol", "Don Omar"),
    ("Ayer La Vi", "Don Omar"), ("Pegao", "Yandel"), ("Que Quieres De Mi Remix", "Gotay"),
    ("Tu Príncipe", "Daddy Yankee"),
    # --- calle / dembow / urbano nuevo ---
    ("34 Amor y Mafia REMIX", "JC Reyes"), ("Diabólica", "Cris Mj"), ("TU$$I", "YOVNGCHIMI"),
    ("Dame La Verde", "Luar La L"), ("On Fleek", "Bryant Myers"), ("Emociones", "Hades66"),
    ("PPC", "ROA"), ("No Te Quieren Conmigo", "Gaby Music"), ("YOGURCITO REMIX", "Blessd"),
    ("Toki", "Casper Magico"), ("La Mamá de la Mamá", "El Alfa"), ("Singapur", "El Alfa"),
    ("Gogo Dance", "El Alfa"), ("Los Aparatos", "El Alfa"), ("VeLDÁ", "Bad Bunny"),
]


def n(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def main():
    cand = json.load(open("data/candidatas.json", encoding="utf-8"))
    movil = {c["id"]: c for c in json.load(open("player-web/elegir/candidatas.json", encoding="utf-8"))}
    salida, faltan = [], []
    for titulo, artista in ELEGIDAS:
        hits = [c for c in cand if n(c["title"]).startswith(n(titulo))
                and any(n(artista) in n(a) or n(a) in n(artista) for a in (c["artists"] if isinstance(c["artists"], list) else [c["artists"]]) + (c.get("artistasLista") or []))]
        if not hits:
            faltan.append((titulo, artista))
            continue
        c = max(hits, key=lambda c: c.get("reproducciones") or 0)
        salida.append(movil[c["id"]])
    ids = [x["id"] for x in salida]
    assert len(ids) == len(set(ids)), "repetidas"
    json.dump(salida, open("player-web/extra/candidatas.json", "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print(len(salida), "canciones;", sum(1 for x in salida if x.get("deezerId") or x.get("preview")),
          "con fragmento; no encontradas:", faltan)


if __name__ == "__main__":
    main()
