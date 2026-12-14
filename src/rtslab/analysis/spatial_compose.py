"""Composición compartida del informe espacial a partir de la grabación."""

import re

from ..duel import is_confirmed_duel
from ..ingest import initial_objects
from ..knowledge import catalog as knowledge
from ..metrics.metrics import orders
from . import resources, spatial

NOTICE = ("Experimental. Recursos iniciales, sujetos a agotamiento o tala. "
          "Órdenes emitidas, sin datos de alcance. Presión territorial hipotética.")
CATALOG_NOTICE = ("Experimental. Recursos iniciales, sujetos a agotamiento o tala. "
                  "Órdenes emitidas. Alcance base de catálogo. Presión territorial hipotética.")


def replay_orders(replay):
    _, research, build = orders(replay)
    return [dict(row, kind="building", id=row["building_id"]) for row in build] + [
        dict(row, kind="tech", id=row["tech_id"]) for row in research
    ]


# Clases de unidad del DAT: arqueros, infantería, caballería, pólvora, asedio y barcos de guerra.
MILITARY_GROUPS = {0, 6, 12, 13, 22, 23, 35, 36, 44, 47, 51, 54, 55}
MILITARY_NAMES = re.compile(
    r"\b(?:archer|crossbowman|arbalester|skirmisher|militia|man-at-arms|swordsman|champion|"
    r"spearman|pikeman|halberdier|scout cavalry|light cavalry|hussar|knight|cavalier|paladin|"
    r"camel rider|battering ram|capped ram|siege ram|mangonel|onager|scorpion|trebuchet|"
    r"bombard cannon|galley|galleon|fire ship|demolition ship|hand cannoneer)\b", re.IGNORECASE)


def phase_orders(replay, catalog=None, *, read_orders=orders):
    prod, research, build = read_orders(replay)
    by_id = catalog.data.get("objects", {}) if catalog is not None else {}
    queue = []
    for row in prod:
        ident = row["unit_id"]
        group = by_id.get(str(ident), {}).get("class")
        military = (False if row["category"] in ("villager", "non_military") else
                    True if group in MILITARY_GROUPS or MILITARY_NAMES.search(row["unit"]) else None)
        queue.append(dict(seq=row["seq"], t_ms=row["t_ms"], player=row["player"], kind="unit",
                          id=ident, military=military))
    walls = []
    for event in replay["events"]:
        if event["action"] == "WALL":
            payload = event["p"]
            walls.append(dict(seq=event["seq"], t_ms=event["t_ms"], player=event["player"], kind="wall",
                              id=payload.get("building_id"), x=payload.get("x"), y=payload.get("y"),
                              end=spatial.position((payload.get("x_end"), payload.get("y_end")))))
    return ([dict(row, kind="building", id=row["building_id"]) for row in build]
            + [dict(row, kind="tech", id=row["tech_id"]) for row in research] + queue + walls)


def report_data(replay, header, extracted=None, *, until=None, catalog=None, reference_duel=False) -> dict:
    if catalog is not None and (catalog.schema != knowledge.EXTENDED_SCHEMA
                                or catalog.data["build"] != replay["meta"].get("game_build")):
        catalog = None
    players = sorted((dict(number=p["number"], civ=p.get("civ")) for p in replay["players"]),
                     key=lambda p: p["number"])
    numbers = [p["number"] for p in players]
    duel = (reference_duel and len(numbers) == 2) or is_confirmed_duel(replay["meta"]["mode"], len(numbers))
    rows = [row for row in replay_orders(replay) if until is None or row["t_ms"] <= until] if duel else []
    centers = header["positions"]
    resource_map = None
    mismatch = False
    if extracted is not None and extracted["status"] == "ok":
        nomad = extracted.get("start") == "nomad"
        object_centers = {p: point for p, point in initial_objects.town_centers(extracted["objects"]).items()
                          if p in numbers}
        mismatch = header["status"] == "ok" and {
            p: spatial.position(point) for p, point in centers.items()
        } != object_centers
        if nomad or not mismatch:
            centers = object_centers
            resource_map = resources.build(extracted["objects"], centers, rows, players=numbers,
                                           category_source=extracted.get("category_source"))
            resource_map["map_size"] = extracted["map_size"]
    analysis = spatial.analyze(rows, players=numbers, duel=duel, town_centers=centers,
                               resources=resource_map, catalog=catalog)
    changed = {}
    if analysis["bases"].get("source") == "header":
        estimated = spatial.analyze(rows, players=numbers, duel=duel)
        changed = {a["seq"]: b["label"] for a, b in zip(analysis["rows"], estimated["rows"])
                   if a["label"] != b["label"]}
    extractor = {k: v for k, v in extracted.items() if k != "objects"} if extracted is not None else None
    report = dict(players=players, game_build=replay["meta"].get("game_build"), header=header, analysis=analysis,
                extractor=extractor, tc_mismatch=mismatch, resources=resource_map, until_ms=until,
                estimated_label_changes=changed,
                notice=CATALOG_NOTICE if catalog is not None else NOTICE)
    if catalog is not None:
        report["catalog_id"] = catalog.id
    return report
