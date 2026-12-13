"""Adaptador de HALFON para el espacio de IDs de tipo de objeto."""

from pathlib import Path

from .catalog import read_json, sha256

FILE = "data/units_buildings_techs.de.json"
LICENSE_NOTE = "Datos derivados del juego (© Microsoft y estudios). Solo uso personal local; no redistribuir."

RESOURCE_CLASSES = {32: "gold", 8: "stone", 7: "berries", 15: "wood", 58: "herdable",
                    9: "huntable", 5: "fish", 33: "fish", 42: "relic"}
SPATIAL_CATEGORIES = frozenset(RESOURCE_CLASSES.values()) | {"villager", "predator"}


def classify(obj):
    group, obj_type = obj.get("class"), obj.get("type")
    if obj_type in (10, 30, 70) and group in RESOURCE_CLASSES:
        return RESOURCE_CLASSES[group], "halfon.class"
    if group in (4, 10):
        return {4: "villager", 10: "predator"}[group], "halfon.class"
    if obj_type in (70, 80):
        return {70: "unit", 80: "building"}[obj_type], "halfon.type"
    return "unknown", None


def read(src):
    return read_json(Path(src) / FILE)


def objects(raw, entities):
    entries = {}
    for ident, row in raw["units_buildings"].items():
        entity = entities["unit"].get(ident) or entities["building"].get(ident) or {}
        category, source = classify(row)
        entries[ident] = dict(name=entity.get("name") or row.get("localised_name") or None,
                              internal_name=row.get("name"), **{"class": row.get("class")},
                              type=row.get("type"), base_id=row.get("base_id"),
                              category=category, category_source=source)
    return entries


def provenance(src, entry):
    src = Path(src)
    licenses = sorted({p for pattern in ("LICENSE*", "COPYING*") for p in src.glob(pattern) if p.is_file()})
    files = [src / FILE, *licenses]
    return dict(repo=entry["repo"], commit=entry["commit"], license_note=LICENSE_NOTE,
                files={p.relative_to(src).as_posix(): sha256(p.read_bytes()) for p in files})
