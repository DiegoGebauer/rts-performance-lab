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


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


def _cost(raw):
    """Un coste presente implica 0 en los recursos que no nombra; un coste vacío es desconocido, no gratis."""
    return {r.lower(): raw.get(r, 0) for r in RESOURCES} if raw else None


def _time(value):
    return value if isinstance(value, (int, float)) and value >= 0 else None


def build(src, game_build) -> tuple[dict, list]:
    """-> (catálogo, avisos)."""
    root = Path(src) / "data"
    raw = _read(root / "data.json")
    names = defaultdict(set)
    for f in sorted((root / "trees").glob("*.json")):
        tree = _read(f)
        for n in tree["units_techs"] + tree["buildings"]:
            names[n["use_type"], str(n["node_id"])].add(n["name"])
    entities = {}
    for kind, (key, time_key) in FIELDS.items():
        entities[kind] = {i: dict(name=next(iter(names[key, i])) if len(names.get((key, i), ())) == 1 else None,
                                  internal_name=e.get("internal_name"), cost=_cost(e.get("Cost")), time_s=_time(e.get(time_key)))
                          for i, e in raw["data"][key].items()}

    # `unit_upgrades` va indexado por unidad destino: una tecnología puede repetirse y solo se consolida lo que coincide.
    upgrades = defaultdict(list)
    for target, row in raw["data"]["unit_upgrades"].items():
        upgrades[str(row["ID"])].append((int(target), row))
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
    return dict(schema=SCHEMA, build=int(game_build), entities=entities, civs=civs), warnings


def provenance(src, commit, warnings):
    src = Path(src)
    files = [src / "data/data.json", *sorted((src / "data/trees").glob("*.json")), src / "LICENSE"]
    return dict(source=SOURCE, repo=REPO, commit=commit, license_note=LICENSE_NOTE, warnings=warnings,
                files={f.relative_to(src).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files if f.is_file()})
