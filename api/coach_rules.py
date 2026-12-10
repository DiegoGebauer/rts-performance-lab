"""Líneas genéricas de AoE2. Las contras no consideran bonos de civ ni mejoras."""

# Nombre del botón en el build order, agrupado por línea militar. El motor registra el botón base de cada
# línea (Militia, Spearman, Scout Cavalry...): una orden de la línea no prueba que su mejora estuviera activa.
LINES = {
    "Arqueros": ("Archer", "Crossbowman", "Arbalester"),
    "Escaramuzadores": ("Skirmisher", "Elite Skirmisher", "Imperial Skirmisher"),
    "Scouts": ("Scout Cavalry", "Light Cavalry", "Hussar", "Winged Hussar"),
    "Caballeros": ("Knight", "Cavalier", "Paladin"),
    "Línea de milicia": ("Militia", "Man-at-Arms", "Long Swordsman", "Two-Handed Swordsman", "Champion"),
    "Lanceros": ("Spearman", "Pikeman", "Halberdier"),
    "Águilas": ("Eagle Scout", "Eagle Warrior", "Elite Eagle Warrior"),
    "Camellos": ("Camel Rider", "Heavy Camel Rider", "Imperial Camel Rider"),
    "Arqueros a caballo": ("Cavalry Archer", "Heavy Cavalry Archer"),
    "Monjes": ("Monk",),
    "Asedio": ("Mangonel", "Onager", "Siege Onager", "Scorpion", "Heavy Scorpion",
               "Battering Ram", "Capped Ram", "Siege Ram", "Trebuchet", "Bombard Cannon"),
    "Torres": ("Watch Tower", "Guard Tower", "Keep"),
}
CLASSES = {name: line for line, names in LINES.items() for name in names}

# Edad de desbloqueo y tecnología necesaria. Conocimiento estable del juego para la build 188329: el catálogo
# versionado todavía no guarda la edad; si algún día la incluye, `coach.unlock_age` la prefiere.
TECH_AGE = {
    "Loom": "Dark Age", "Wheelbarrow": "Feudal Age", "Double-Bit Axe": "Feudal Age", "Horse Collar": "Feudal Age",
    "Bow Saw": "Castle Age", "Hand Cart": "Castle Age",
    "Man-at-Arms": "Feudal Age", "Long Swordsman": "Castle Age", "Pikeman": "Castle Age", "Light Cavalry": "Castle Age",
}
TECH_PREREQUISITES = {"Hand Cart": "Wheelbarrow", "Bow Saw": "Double-Bit Axe", "Long Swordsman": "Man-at-Arms"}

# Alternativa -> opciones (id de unidad del dataset, nombre, edad mínima, tecnología necesaria o None).
# Los ids se comprueban contra aocref en las pruebas.
COUNTER_UNITS = {
    "Escaramuzadores": ((7, "Skirmisher", "Feudal Age", None),),
    "Mangoneles": ((280, "Mangonel", "Castle Age", None),),
    "Caballería": ((448, "Scout Cavalry", "Feudal Age", None), (38, "Knight", "Castle Age", None)),
    "Caballería ligera": ((546, "Light Cavalry", "Castle Age", "Light Cavalry"),),
    "Lanceros": ((93, "Spearman", "Feudal Age", None),),
    "Camellos": ((329, "Camel Rider", "Castle Age", None),),
    "Piqueros": ((358, "Pikeman", "Castle Age", "Pikeman"),),
    "Monjes": ((125, "Monk", "Castle Age", None),),
    "Arqueros": ((4, "Archer", "Feudal Age", None),),
    "Línea de milicia mejorada": ((75, "Man-at-Arms", "Feudal Age", "Man-at-Arms"),
                                  (77, "Long Swordsman", "Castle Age", "Long Swordsman")),
}
# Botón con el que el build order registra una unidad mejorada.
BASE_BUTTON = {"Light Cavalry": "Scout Cavalry", "Pikeman": "Spearman", "Man-at-Arms": "Militia",
               "Long Swordsman": "Militia"}
COUNTERS = {
    "Arqueros": ("Escaramuzadores", "Mangoneles", "Caballería"),
    "Scouts": ("Lanceros", "Camellos"),
    "Caballeros": ("Piqueros", "Camellos", "Monjes"),
    "Línea de milicia": ("Arqueros",),
    "Lanceros": ("Arqueros", "Línea de milicia mejorada"),
    "Águilas": ("Línea de milicia mejorada", "Caballería"),
    "Camellos": ("Lanceros", "Arqueros"),
    "Arqueros a caballo": ("Escaramuzadores",),
    "Monjes": ("Caballería ligera",),
    "Asedio": ("Caballería",),
}

ECON_TECHS = {"Loom": 22, "Wheelbarrow": 213, "Hand Cart": 249, "Double-Bit Axe": 202, "Bow Saw": 203,
              "Horse Collar": 14}
# Qué debería revisar el jugador antes de considerar la omisión una oportunidad de mejora.
ECON_CONTEXT = {"Wheelbarrow": "la recolección con aldeanos", "Hand Cart": "la recolección con aldeanos",
                "Double-Bit Axe": "la madera", "Bow Saw": "la madera", "Horse Collar": "la comida de granjas"}
TECH_IDS = {"Man-at-Arms": 222, "Long Swordsman": 207, "Pikeman": 197, "Light Cavalry": 254, **ECON_TECHS}

COUNTER_METHOD = ("Se cuenta una vez cada orden conocida por clase y edad. Una alternativa solo se propone si su "
                  "edad de desbloqueo ya estaba alcanzada en ese tramo y, con catálogo, si la civ la tiene en la build "
                  "(unidad y tecnología necesaria). La tabla es genérica y no considera bonificaciones de civilización.")
