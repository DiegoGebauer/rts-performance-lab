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

# Conocimiento estratégico curado: alternativas y tecnologías a revisar, identificadas por los IDs de las órdenes.
COUNTER_UNITS = {
    "Escaramuzadores": (7,),
    "Mangoneles": (280,),
    "Caballería": (448, 38),
    "Caballería ligera": (546,),
    "Lanceros": (93,),
    "Camellos": (329,),
    "Piqueros": (358,),
    "Monjes": (125,),
    "Arqueros": (4,),
    "Línea de milicia mejorada": (75, 77),
}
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
                  "edad de desbloqueo ya estaba alcanzada en ese tramo y el catálogo la incluye para la civ y la build "
                  "(unidad y tecnología necesaria). La tabla es genérica y no considera bonificaciones de civilización.")
