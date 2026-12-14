"""Extracción experimental de los objetos iniciales de una cabecera DE."""

from collections import Counter
from math import isfinite
import re
from struct import error as StructError, iter_unpack

from mgz.fast.header import BLOCK_END, REGEXES, SKIP_OBJECTS, parse_object

from ..knowledge import refdata
from .header import parse_players, read_header
from .start_positions import TC_IDS

OBJECT_START = re.compile(rb"\x0b\x00.\x00\x00\x00\x02\x00\x00", re.DOTALL)
CLASSES = {10, 30, 70, 80}
MAX_OBJECTS_PER_BLOCK = 100_000
RESOURCE_CATEGORIES = ("gold", "stone", "berries", "wood", "herdable", "huntable", "fish", "relic")
# Recall en SAGE por debajo del criterio: faltan IDs de variantes de mapa. Su ausencia no significa que no existan.
INCOMPLETE_CATEGORIES = ("berries", "wood", "herdable", "huntable")
CATEGORIES = {object_id: category for category, ids in {
    "gold": {66},
    "stone": {102},
    "berries": {59, 1059},
    "wood": ({302, 1051, 1052, 1053, 1063, 1144, 1146, 1248, 1249, 1250, 1347, 1350, 1984}
             | set(range(348, 352)) | (set(range(399, 415)) - {412})),
    "herdable": {305, 594, 705, 833, 1060, 1142, 1245},
    "huntable": {48, 65, 333, 810, 822, 2589},
    "fish": {53, 69, 450, 451, 455, 456, 457, 458},
    "relic": {285},
    "villager": {83, 293},
    "town_center": TC_IDS,
}.items() for object_id in ids}


class _BlockError(ValueError):
    pass


def category_for(class_id, object_id, categories=None):
    kind = CATEGORIES.get(object_id, "unknown")
    if class_id not in CLASSES:
        return "unknown"
    if categories is not None and kind != "town_center":
        category = categories.get(object_id)
        if category is not None and (category != "predator" or kind != "huntable"):
            return category
    if kind == "wood" and class_id not in (10, 30):
        return "unknown"
    return kind


def map_sizes(raw):
    # Mismo anclaje que parse_map, sin el filtro por versión de guardado.
    prefix = raw[:400]
    words = [value for value, in iter_unpack("<I", prefix[:len(prefix) // 4 * 4])]
    maps = refdata.map_names()
    candidates = set()
    for j, n in enumerate(words):
        if not 1 <= n <= 40 or j + n + 4 >= len(words):
            continue
        dlcs = words[j + 1:j + n + 1]
        dim, map_id, _ = words[j + n + 2:j + n + 5]
        if (60 <= dim <= 480 and str(map_id) in maps
                and dlcs[-1] < 1000 and all(a < b for a, b in zip(dlcs, dlcs[1:]))):
            candidates.add(dim)
    return sorted(candidates)


def _object_block(raw, pos, owner, categories=None):
    """Replica la búsqueda de mgz con límites y avance estricto."""
    objects = []
    end = -1
    for _ in range(MAX_OBJECTS_PER_BLOCK):
        match = REGEXES[owner].search(raw, pos, pos + 10_000)
        if end < pos:
            end = raw.find(BLOCK_END, pos)
        if end == -1:
            raise _BlockError("missing_block_end")
        if match is None:
            return objects, end + len(BLOCK_END)
        start = match.start()
        while end + 10 < start:
            end = raw.find(BLOCK_END, end + len(BLOCK_END))
            if end == -1:
                raise _BlockError("missing_block_end")
        if end + 10 == start:
            return objects, end + len(BLOCK_END)
        if start + 31 > len(raw):
            raise _BlockError("truncated_object")
        # Como mgz: los objetos que omite también avanzan 31 bytes y la búsqueda encuentra el siguiente.
        if not any(raw.startswith(signature, start) for signature, _ in SKIP_OBJECTS):
            obj: dict = parse_object(raw, start)
            if obj["class_id"] in CLASSES:
                objects.append(dict(owner=owner, class_id=obj["class_id"], object_id=obj["object_id"],
                                    instance_id=obj["instance_id"], **obj["position"],
                                    category=category_for(obj["class_id"], obj["object_id"], categories),
                                    evidence="reconstructed"))
        pos = start + 31
    raise _BlockError("object_limit")


def town_centers(objects):
    return {obj["owner"]: (obj["x"], obj["y"]) for obj in objects
            if obj["owner"] and obj["class_id"] == 80 and obj["object_id"] in TC_IDS}


def read(path, categories=None) -> dict:
    """Lee en rb y publica objetos solo al pasar todos los controles."""
    diagnostics: dict = dict(save_version=None, map_size=None, map_candidates=[], markers_found=[],
                             blocks={}, category_counts={}, uncategorized_ids=0, unknown_objects={})
    checks: dict = {}
    result: dict = dict(status="unavailable", reason="unreadable_header", save_version=None,
                        validation="unverified", map_size=None, objects=[], checks=checks,
                        diagnostics=diagnostics)
    if categories is not None:
        result.update(category_source=getattr(categories, "catalog_id", "catalog"),
                      category_validation="not_independent")
    objects: list[dict] = []
    try:
        _, raw, _, save = read_header(path)
        diagnostics["save_version"] = save
        result.update(save_version=save, validation="sage_67_2" if save == 67.2 else "unverified")
        players = sorted(p["number"] for p in parse_players(raw, save))
        checks["players"] = bool(players) and all(p > 0 and p in REGEXES for p in players)
        if not checks["players"]:
            result["reason"] = "invalid_players"
            return result

        sizes = diagnostics["map_candidates"] = map_sizes(raw)
        checks["map_size"] = len(sizes) == 1
        if not checks["map_size"]:
            result["reason"] = "ambiguous_map_size" if sizes else "missing_map_size"
            return result
        size = sizes[0]
        result["map_size"] = diagnostics["map_size"] = size

        pos = 0
        checks["object_blocks"] = False
        for owner in range(players[-1] + 1):
            marker = OBJECT_START.search(raw, pos)
            if marker is None:
                result["reason"] = "missing_object_marker"
                return result
            diagnostics["markers_found"].append(owner)
            pos = marker.end()
            counts: list[int] = diagnostics["blocks"].setdefault(owner, [])
            for _ in range(3):
                block, pos = _object_block(raw, pos, owner, categories)
                counts.append(len(block))
                objects.extend(block)
        checks["object_blocks"] = True
    except _BlockError as error:
        result["reason"] = str(error)
        return result
    except (OSError, ValueError, StructError, TypeError, IndexError):
        return result
    finally:
        diagnostics["category_counts"] = dict(sorted(Counter(obj["category"] for obj in objects).items()))
        unknown = Counter(obj["object_id"] for obj in objects if obj["category"] == "unknown")
        diagnostics["uncategorized_ids"] = len(unknown)
        diagnostics["unknown_objects"] = dict(unknown.most_common(30))  # IDs del juego, para completar la tabla

    centers = {p: set() for p in players}
    villagers = set()
    positions_valid = True
    for obj in objects:
        owner = obj["owner"]
        point = (obj["x"], obj["y"])
        limit = size + 4 if owner == 0 else size
        if not all(isfinite(axis) and 0 <= axis <= limit for axis in point):
            positions_valid = False
        elif max(point) > size:
            obj["off_map"] = True
        if owner in centers:
            if obj["class_id"] == 80 and obj["object_id"] in TC_IDS:
                centers[owner].add(point)
            if obj["class_id"] == 70 and obj["category"] == "villager":
                villagers.add(owner)
    standard = all(len(points) == 1 for points in centers.values())
    nomad = not any(centers.values()) and villagers == set(players)
    checks.update(
        object_positions=positions_valid,
        unique_instance_ids=len({obj["instance_id"] for obj in objects}) == len(objects),
        town_centers=standard or nomad,
        gaia_resources=any(obj["owner"] == 0 and obj["category"] in RESOURCE_CATEGORIES for obj in objects),
    )
    for check, reason in (("object_positions", "invalid_object_position"), ("unique_instance_ids", "duplicate_instance_id"),
                          ("town_centers", "invalid_town_centers"), ("gaia_resources", "missing_gaia_resources")):
        if not checks[check]:
            result["reason"] = reason
            return result
    result.update(status="ok", reason=None, objects=objects, start="nomad" if nomad else "town_center")
    return result
