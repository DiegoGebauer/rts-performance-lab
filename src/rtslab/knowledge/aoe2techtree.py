"""Adaptador de SiegeEngineers/aoe2techtree al esquema del catálogo. Solo lee un checkout local.

Costes y tiempos son los BASE (civ Gaia): no incluyen bonificaciones de civilización, de equipo ni efectos de tecnologías.
"""
import hashlib, json
from collections import defaultdict
from pathlib import Path
from .catalog import SCHEMA

SOURCE = "aoe2techtree"
REPO = "https://github.com/SiegeEngineers/aoe2techtree"
LICENSE_NOTE = ("Datos derivados del juego (© Microsoft y estudios). La licencia MIT de aoe2techtree cubre su código, no estos datos. "
                "Solo uso personal local; no redistribuir.")
FIELDS = {"unit": ("Unit", "TrainTime"), "building": ("Building", "TrainTime"), "tech": ("Tech", "ResearchTime")}
RESOURCES = ("Food", "Wood", "Gold", "Stone")
NODE_KINDS = {key: kind for kind, (key, _) in FIELDS.items()}
AGES = {1: "Dark Age", 2: "Feudal Age", 3: "Castle Age", 4: "Imperial Age"}
STATUSES = {"ResearchedCompleted": "available", "NotAvailable": "not_available",
            "ResearchRequired": "requires_research"}
REQUIREMENT_KINDS = {"UnitUpgrade": "unit", "Unit": "unit", "Research": "tech",
                     "BuildingTech": "building", "BuildingNonTech": "building"}
DISPLAYED_STATS = dict(HP="hp", Attack="attack", Range="range", MeleeArmor="melee_armor",
                       PierceArmor="pierce_armor")
INTERNAL_STATS = dict(MinRange="min_range", LineOfSight="line_of_sight", Attacks="attacks",
                       Armours="armours", Speed="speed", ReloadTime="reload_time",
                       GarrisonCapacity="garrison_capacity", AccuracyPercent="accuracy")


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


def _cost(raw):
    """Un coste presente implica 0 en los recursos que no nombra; un coste vacío es desconocido, no gratis."""
    return {r.lower(): raw.get(r, 0) for r in RESOURCES} if raw else None


def _time(value):
    return value if isinstance(value, (int, float)) and value >= 0 else None


def _id(value):
    return int(value) if str(value).isdigit() and int(value) > 0 else None


def _rule(node) -> dict:
    relation = node.get("link_node_type")
    building = _id(node.get("building_id"))
    kind = REQUIREMENT_KINDS.get(relation)
    link = _id(node.get("link_id"))
    if kind == "building" and link is None:
        link = building  # BuildingTech/BuildingNonTech solo enlazan con el edificio
    return dict(age=AGES.get(node.get("age_id")), building=building, status=STATUSES.get(node.get("node_status")),
                requires=dict(kind=kind, id=link, relation=relation) if kind and link else None,
                evidence="source", source=node)


def _civ_rules(nodes, upgrade_techs):
    rules = {kind: {} for kind in FIELDS}
    grouped = defaultdict(list)
    for node in nodes:
        grouped[NODE_KINDS[node["use_type"]], str(node["node_id"])].append(node)
    for (kind, ident), group in grouped.items():
        first, *others = [_rule(node) for node in group]
        if others:
            # Una entidad puede aparecer varias veces en el árbol. Solo conserva lo que coincide.
            for key in ("age", "building", "status", "requires"):
                if any(other[key] != first[key] for other in others):
                    first[key] = None
            first["source"] = group
        rules[kind][ident] = first

    lines = defaultdict(list)
    # El primer paso puede enlazar como Unit. La fila en unit_upgrades confirma la mejora.
    for target, upgrade in upgrade_techs.items():
        unit = rules["unit"].get(target)
        if unit and (requirement := unit["requires"]) and requirement["kind"] == "unit":
            unit["upgrade_step"] = True
            lines[str(upgrade["id"])].append((target, upgrade, unit, requirement))
    for tech, transitions in lines.items():
        if len(transitions) != 1:
            continue  # No hay una transición única para esa tecnología y civ.
        target, upgrade, unit, requirement = transitions[0]
        prior = requirement["id"]
        prior_unit = rules["unit"].get(str(prior))
        prior_upgrade = upgrade_techs.get(str(prior))
        previous = (dict(kind="tech", id=prior_upgrade["id"], relation="Research")
                    if prior_unit and prior_unit.get("upgrade_step") and prior_upgrade else requirement)
        tech_rule = rules["tech"].setdefault(tech, dict(evidence="source"))
        for key in ("age", "building", "status"):
            tech_rule.setdefault(key, unit[key])
        tech_rule.setdefault("requires", previous)
        tech_rule.update(line_from=prior, line_to=int(target),
                         source=dict(tech=tech_rule.get("source"), unit=unit["source"], unit_upgrade=upgrade["source"],
                                     prior_unit=prior_unit["source"] if prior_unit else None,
                                     prior_upgrade=prior_upgrade["source"] if prior_upgrade else None))
    return rules


def _substitutions(rules):
    # Una tecnología compartida permite comparar edificios entre árboles sin depender de sus nombres.
    standard_techs = defaultdict(set)
    for tree in rules.values():
        for ident, tech in tree["tech"].items():
            building = tree["building"].get(str(tech["building"]), {})
            if building.get("status") == "available" and tech["status"] in ("available", "requires_research"):
                standard_techs[tech["building"]].add(ident)
    substitutions = {}
    for civ, tree in rules.items():
        replacements = {}
        for old, building in tree["building"].items():
            if building["status"] != "not_available":
                continue
            shared = {ident: tree["tech"][ident] for ident in standard_techs[int(old)] & tree["tech"].keys()
                      if tree["tech"][ident]["status"] in ("available", "requires_research")}
            candidates = {tech["building"] for tech in shared.values()}
            if len(candidates) == 1:
                new = next(iter(candidates))
                if tree["building"].get(str(new), {}).get("status") == "available":
                    replacements[old] = dict(buildings=[new], evidence="derived",
                                             source=dict(unavailable=building["source"],
                                                         replacement=tree["building"][str(new)]["source"],
                                                         techs=sorted(map(int, shared))))
        if replacements:
            substitutions[civ] = replacements
    return substitutions


def build(src, game_build) -> tuple[dict, list]:
    """-> (catálogo, avisos)."""
    root = Path(src) / "data"
    return normalize(root, game_build, _read(root / "data.json"), _read)


def normalize(root, game_build, raw, reader) -> tuple[dict, list]:
    names = defaultdict(set)
    trees = {}
    civ_names = {civ.casefold(): civ for civ in raw["civs"]}
    for f in sorted((root / "trees").glob("*.json")):
        tree = reader(f)
        nodes = tree["units_techs"] + tree["buildings"]
        if civ := civ_names.get(f.stem.casefold()):
            trees[civ] = nodes
        for n in nodes:
            names[n["use_type"], str(n["node_id"])].add(n["name"])
    entities = {}
    for kind, (key, time_key) in FIELDS.items():
        entities[kind] = {i: dict(name=next(iter(names[key, i])) if len(names.get((key, i), ())) == 1 else None,
                                  internal_name=e.get("internal_name"), cost=_cost(e.get("Cost")), time_s=_time(e.get(time_key)))
                          for i, e in raw["data"][key].items()}

    # `unit_upgrades` va indexado por unidad destino: una tecnología puede repetirse y solo se consolida lo que coincide.
    upgrades = defaultdict(list)
    upgrade_techs = {}
    for target, row in raw["data"]["unit_upgrades"].items():
        upgrades[str(row["ID"])].append((int(target), row))
        upgrade_techs[target] = dict(id=int(row["ID"]), evidence="source", source=row["ID"])
    warnings = []
    for tid, group in sorted(upgrades.items(), key=lambda x: int(x[0])):
        known = entities["tech"].get(tid)
        found = [dict(cost=_cost(r.get("Cost")), time_s=_time(r.get("ResearchTime"))) for _, r in group] + ([dict(known)] if known else [])
        entry: dict = known or dict(name=None, internal_name=group[0][1].get("internal_name"))
        conflicts = [f for f in ("cost", "time_s") if any(x[f] != found[0][f] for x in found)]
        for f in ("cost", "time_s"):
            entry[f] = None if f in conflicts else found[0][f]
        entry["upgrades_units"] = sorted(t for t, _ in group)
        if conflicts:
            entry["conflicts"] = conflicts
            warnings.append(f"tech {tid}: valores discrepantes en {', '.join(conflicts)}")
        entities["tech"][tid] = entry

    civs = {}
    for civ, c in raw["civs"].items():
        listed = {kind: sorted(c.get(key, [])) for kind, (key, _) in FIELDS.items()}
        derived = {int(t) for t, group in upgrades.items() if any(u in listed["unit"] for u, _ in group)}
        listed["tech"] = sorted(set(listed["tech"]) | derived)
        civs[civ] = listed
    rules = {civ: _civ_rules(nodes, upgrade_techs) for civ, nodes in trees.items()}
    return dict(schema=SCHEMA, build=int(game_build), entities=entities, civs=civs,
                rules=rules, upgrade_techs=upgrade_techs, substitutions=_substitutions(rules)), warnings


def base_stats(raw):
    return {kind: {ident: {name: entry[key] for key, name in (DISPLAYED_STATS | INTERNAL_STATS).items()
                           if entry.get(key) is not None and (kind == "unit" or key != "Speed")}
                   for ident, entry in raw["data"][FIELDS[kind][0]].items()}
            for kind in ("unit", "building")}


def provenance(src, commit, warnings):
    src = Path(src)
    files = [src / "data/data.json", *sorted((src / "data/trees").glob("*.json")), src / "LICENSE"]
    return dict(source=SOURCE, repo=REPO, commit=commit, license_note=LICENSE_NOTE, warnings=warnings,
                files={f.relative_to(src).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files if f.is_file()})
