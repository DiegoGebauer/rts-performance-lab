"""Contrasta los objetos iniciales del replay con los exports públicos de SAGE."""

import argparse
from collections import Counter
from importlib.metadata import version
import io
import json
from pathlib import Path
import platform
from shutil import copyfileobj
from statistics import median
import sys
from tempfile import TemporaryFile
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis import resources, spatial
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects
from rtslab.knowledge import catalog as knowledge

if __package__:
    from .spatial_report import ROOT, output_path, replay_orders, write_new
    from .validate_spatial_sage import PLAYER_COLUMNS, _inputs, _private_data, _sha256, inside, sage_positions
else:
    from spatial_report import ROOT, output_path, replay_orders, write_new
    from validate_spatial_sage import PLAYER_COLUMNS, _inputs, _private_data, _sha256, inside, sage_positions

DEVELOPMENT = "01328"
WINDOW = "sage:windowId"
CREATION = "sage:creationTime"
ENTITY_COLUMNS = [WINDOW, "id", "masterId", "ownerId", "worldX", "worldY", "type", CREATION]
MASTER_COLUMNS = ["id", "objectGroup", "attributesHeld"]
CATEGORIES = (*initial_objects.RESOURCE_CATEGORIES, "villager", "town_center")
MOVING = {"herdable", "huntable", "fish", "villager"}
GATES = dict(min_reference=10, precision=0.95, recall=0.90, median_error=1, coverage=0.90, owner_accuracy=0.95)


def reference_category(class_id, master_id, master):
    group = master.get("objectGroup")
    held = {attr["type"] for attr in master.get("attributesHeld") or () if (attr.get("amount") or 0) > 0}
    if master_id in initial_objects.TC_IDS:
        return "town_center"
    if class_id in (10, 70) and group in (5, 33) and 0 in held:
        return "fish"
    if class_id == 10:
        for attribute, kind in ((3, "gold"), (2, "stone"), (1, "wood"), (0, "berries")):
            if attribute in held:
                return kind
    if group == 42:
        return "relic"
    if class_id == 70:
        if group == 4:
            return "villager"
        if group == 58:
            return "herdable"
        if 0 in held:
            return "huntable"
    return "other"


def initial_entities(rows, window):
    return (row for row in rows if row[WINDOW] == window and row[CREATION] == 0)


def reference_objects(entities, masters):
    by_id = {}
    for master in masters:
        by_id.setdefault(master["id"], master)
    return [dict(instance_id=row["id"], object_id=row["masterId"], owner=row["ownerId"],
                 class_id=row["type"], x=row["worldX"], y=row["worldY"],
                 category=reference_category(row["type"], row["masterId"], by_id.get(row["masterId"], {})))
            for row in entities]


def _index(objects):
    by_id = {}
    duplicates = Counter()
    for obj in objects:
        if obj["instance_id"] in by_id:
            duplicates[obj["category"]] += 1
        else:
            by_id[obj["instance_id"]] = obj
    return by_id, duplicates


def _point(obj):
    return spatial.position((obj["x"], obj["y"]))


def _fraction(n, total):
    return n / total if total else None


def _scores(tp, fp, fn):
    return dict(tp=tp, fp=fp, fn=fn, precision=_fraction(tp, tp + fp), recall=_fraction(tp, tp + fn),
                f1=_fraction(2 * tp, 2 * tp + fp + fn))


def _category_counts() -> dict:
    return dict(reference=0, extracted=0, matched=0, correct_category=0, correct_object_id=0, correct_owner=0,
                position_reference=0, position_errors=[], eligible_errors=[])


def _compare_signals(actual, extracted, labels):
    out = {}
    keys = actual.keys() | extracted.keys()
    comparable = sum(actual.get(k) not in (None, "unknown") and extracted.get(k) not in (None, "unknown")
                     for k in keys)
    for label in labels:
        tp = sum(actual.get(k) == extracted.get(k) == label for k in keys)
        a = sum(value == label for value in actual.values())
        b = sum(value == label for value in extracted.values())
        out[label] = dict(n=len(keys), n_comparable=comparable, n_reference=a, n_extracted=b,
                          tp=tp, fp=b - tp, fn=a - tp)
    return out


def geometry(reference, extracted, orders, bases, *, extraction_available=True):
    def map_signals(objects, available):
        objects = [obj for obj in objects if _point(obj) is not None]
        result = resources.build(objects, bases, (), players=bases)
        sides = {kind: {obj["instance_id"]: obj["territory"] for obj in result["objects"]
                        if obj["category"] == kind} for kind in ("gold", "stone")}
        near = {"gold": {}, "stone": {}}
        for order in orders:
            if (not available or order["kind"] != "building"
                    or spatial.ROLES.get(order["id"]) not in spatial.THREAT_ROLES):
                continue
            point = spatial.position((order.get("x"), order.get("y")))
            deposits = resources.relationships(point, result["deposits"], near, radius=spatial.NEAR_TILES) if (
                point is not None) else []
            kinds = {entry["type"] for entry in deposits}
            for kind in near:
                near[kind][order["seq"]] = "unknown" if point is None else "near" if kind in kinds else "far"
        return sides, near

    orders = list(orders)
    sides, near = map_signals(reference, True)
    sides_extracted, near_extracted = map_signals(extracted, extraction_available)
    return {
        **{f"side_{kind}": _compare_signals(sides[kind], sides_extracted[kind], ("a", "b", "neutral"))
           for kind in sides},
        **{f"near_{kind}": _compare_signals(near[kind], near_extracted[kind], ("near",)) for kind in near},
    }


def compare(reference, extraction, orders, bases, *, one_second):
    actual, ref_duplicates = _index(reference)
    available = extraction["status"] == "ok"
    found, found_duplicates = _index(extraction["objects"] if available else [])
    categories = {kind: _category_counts() for kind in (*CATEGORIES, "other", "unknown")}
    if extraction.get("category_validation") == "not_independent":
        categories["predator"] = _category_counts()
    confusion = Counter()
    for instance_id in sorted(actual.keys() | found.keys()):
        expect, observed = actual.get(instance_id), found.get(instance_id)
        label = expect["category"] if expect is not None else "not_in_reference"
        predicted = observed["category"] if observed is not None else "missing"
        confusion[label, predicted] += 1
        if observed is not None:
            categories[predicted]["extracted"] += 1
        if expect is None:
            continue
        stats = categories[label]
        stats["reference"] += 1
        eligible = one_second or label not in MOVING
        stats["position_reference"] += eligible
        if observed is None:
            continue
        stats["matched"] += 1
        stats["correct_category"] += label == predicted
        stats["correct_object_id"] += expect["object_id"] == observed["object_id"]
        stats["correct_owner"] += expect["owner"] == observed["owner"]
        error = spatial.distance(_point(expect), _point(observed))
        if error is not None:
            stats["position_errors"].append(error)
            if eligible:
                stats["eligible_errors"].append(error)
    return dict(categories=categories, confusion=confusion, reference_duplicates=ref_duplicates,
                extracted_duplicates=found_duplicates,
                geometry=geometry(actual.values(), found.values(), orders, bases, extraction_available=available))


def _errors(values):
    return dict(n=len(values), median=median(values) if values else None, maximum=max(values, default=None))


def _verdict(kind, stats):
    if kind not in CATEGORIES or stats["reference"] < GATES["min_reference"]:
        return dict(status="inconclusive", failed=[])
    failures = [key for key in ("precision", "recall", "coverage")
                if stats[key] is None or stats[key] < GATES[key]]
    if stats["position_reference"] and (stats["eligible_position"]["median"] is None
                                        or stats["eligible_position"]["median"] > GATES["median_error"]):
        failures.append("median_error")
    if kind in ("villager", "town_center") and (stats["owner_accuracy"] is None
                                              or stats["owner_accuracy"] < GATES["owner_accuracy"]):
        failures.append("owner_accuracy")
    return dict(status="no_go" if failures else "go", failed=failures)


def summarize(comparisons) -> dict:
    matches = list(comparisons)
    categories = {}
    ref_duplicates, found_duplicates, confusion = Counter(), Counter(), Counter()
    geometry_totals = {}
    for match in matches:
        ref_duplicates.update(match["reference_duplicates"])
        found_duplicates.update(match["extracted_duplicates"])
        confusion.update(match["confusion"])
        for signal, labels in match["geometry"].items():
            totals = geometry_totals.setdefault(signal, {})
            for label, metrics in labels.items():
                totals.setdefault(label, Counter()).update(metrics)
    kinds = (*CATEGORIES, "other", "unknown")
    if any("predator" in match["categories"] for match in matches):
        kinds += ("predator",)
    for kind in kinds:
        counts = _category_counts()
        for match in matches:
            for key, value in match["categories"].get(kind, {}).items():
                counts[key] += value
        tp = counts["correct_category"]
        stats = dict(_scores(tp, counts["extracted"] - tp + found_duplicates[kind], counts["reference"] - tp),
                     reference=counts["reference"], extracted=counts["extracted"], matched=counts["matched"],
                     coverage=_fraction(counts["matched"], counts["reference"]),
                     object_id_accuracy=_fraction(counts["correct_object_id"], counts["matched"]),
                     owner_accuracy=_fraction(counts["correct_owner"], counts["matched"]),
                     position_reference=counts["position_reference"], position=_errors(counts["position_errors"]),
                     eligible_position=_errors(counts["eligible_errors"]),
                     duplicates=dict(reference=ref_duplicates[kind], extracted=found_duplicates[kind]))
        stats["verdict"] = _verdict(kind, stats)
        categories[kind] = stats
    geometry_report = {
        signal: {label: {**counts, **_scores(counts["tp"], counts["fp"], counts["fn"])}
                 for label, counts in labels.items()}
        for signal, labels in geometry_totals.items()
    }
    coverage = _fraction(sum(categories[k]["matched"] for k in CATEGORIES),
                         sum(categories[k]["reference"] for k in CATEGORIES))
    verdicts = {categories[k]["verdict"]["status"] for k in CATEGORIES}
    status = ("no_go" if "no_go" in verdicts or (coverage is not None and coverage < GATES["coverage"]) else
              "go" if "go" in verdicts else "inconclusive")
    matrix: dict[str, dict[str, int]] = {}
    for (actual, predicted), n in sorted(confusion.items()):
        matrix.setdefault(actual, {})[predicted] = n
    return dict(n_matches=len(matches), categories=categories, confusion=matrix, geometry=geometry_report,
                duplicates=dict(reference=sum(ref_duplicates.values()), extracted=sum(found_duplicates.values())),
                coverage=coverage, coverage_all=_fraction(sum(c["matched"] for c in categories.values()),
                                                          sum(c["reference"] for c in categories.values())),
                verdict=status)


def _masters(archive, pq):
    with ZipFile(archive) as zipped:
        return pq.read_table(io.BytesIO(zipped.read("masters.parquet")), columns=MASTER_COLUMNS).to_pylist()


def equivalent_categories(catalog, masters):
    by_id = {}
    for row in masters:
        by_id.setdefault(row["id"], set()).add(row["objectGroup"])
    categories = catalog.spatial_categories()
    if categories is None:
        raise ValueError("La equivalencia de objetos requiere el esquema 4.")
    selected = {}
    diagnostics: dict = dict(equivalent=[], missing_sage=[], mismatched={}, unknown_catalog=[])
    for ident, obj in sorted(catalog.data["objects"].items(), key=lambda item: int(item[0])):
        object_id = int(ident)
        observed = by_id.get(object_id)
        group = obj["class"]
        if observed is None:
            if object_id in categories:
                diagnostics["missing_sage"].append(object_id)
        elif type(group) is int and observed == {group}:
            diagnostics["equivalent"].append(object_id)
            if object_id in categories:
                selected[object_id] = categories[object_id]
        else:
            diagnostics["mismatched"][object_id] = dict(catalog=group, sage=sorted(observed, key=str))
    diagnostics["unknown_catalog"] = sorted(ident for ident in by_id if str(ident) not in catalog.data["objects"])
    diagnostics["applied"] = sorted(selected)
    return knowledge.ObjectCategories(selected, catalog.id), diagnostics


def _read_reference(archive, pq, pc, masters=None):
    with ZipFile(archive) as zipped:
        with zipped.open("entities.parquet") as source, TemporaryFile() as table:
            copyfileobj(source, table)
            table.seek(0)
            parquet = pq.ParquetFile(table)
            window = min((value for batch in parquet.iter_batches(columns=[WINDOW])
                          for value in batch.column(0).to_pylist() if value is not None), default=None)
            if window is None:
                raise ValueError("entities.parquet no tiene ventanas.")
            entities = [row for batch in parquet.iter_batches(columns=ENTITY_COLUMNS)
                        for row in initial_entities(batch.filter(pc.equal(batch.column(0), window)).to_pylist(), window)]
        if masters is None:
            masters = pq.read_table(io.BytesIO(zipped.read("masters.parquet")), columns=MASTER_COLUMNS).to_pylist()
        players = pq.read_table(io.BytesIO(zipped.read("players.parquet")), columns=PLAYER_COLUMNS)
    return reference_objects(entities, masters), sage_positions(players.to_pylist())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sage-dir", type=Path, default=ROOT / "data" / "external" / "sage")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--catalog", type=Path)
    args = parser.parse_args()
    try:
        sage = args.sage_dir.resolve()
        if _private_data(sage):
            raise ValueError("--sage-dir apunta a una carpeta privada de data/.")
        out = output_path(args.out)
        catalog = knowledge.load_folder(args.catalog) if args.catalog else None
        if catalog is not None and catalog.schema < knowledge.EXTENDED_SCHEMA:
            raise ValueError("--catalog requiere el esquema 4.")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    inputs, matches, evaluations = {}, {}, []
    try:
        samples = []
        for prefix, export60, recording in _inputs(sage):
            export1 = inside(sage / "export1s" / prefix / "export1s_parquet.zip", sage)
            one_second = export1.is_file()
            archive = export1 if one_second else export60
            samples.append((prefix, archive, recording, one_second))
        master_rows = {archive: _masters(archive, pq) for _, archive, _, _ in samples} if catalog else {}
        categories, equivalence = (equivalent_categories(catalog, (row for rows in master_rows.values() for row in rows))
                                   if catalog else (None, None))
        for prefix, archive, recording, one_second in samples:
            inputs[prefix] = dict(export=_sha256(archive), recording=_sha256(recording),
                                  export_seconds=1 if one_second else 60)
            reference, bases = _read_reference(archive, pq, pc, master_rows.get(archive))
            if len(bases) != 2 or any(point is None for point in bases.values()):
                raise ValueError(f"{prefix} requiere dos bases de referencia válidas.")
            replay = parse_replay(recording)
            # El final no hace falta para los objetos iniciales: 02280 no trae postgame.
            if not replay["meta"]["usable"]:
                raise ValueError(f"{prefix} requiere una grabación utilizable.")
            extraction = initial_objects.read(recording, categories)
            comparison = compare(reference, extraction, replay_orders(replay), bases, one_second=one_second)
            matches[prefix] = dict(summarize([comparison]), extraction=extraction["status"], reason=extraction["reason"],
                                   save_version=extraction["save_version"], validation=extraction["validation"],
                                   game_build=replay["meta"].get("game_build"))
            if prefix != DEVELOPMENT:
                evaluations.append(comparison)
        result: dict = dict(versions=dict(python=platform.python_version(), pyarrow=pa.__version__, mgz=version("mgz"),
                                    spatial=spatial.ALGORITHM_VERSION),
                      constants=dict(spatial.thresholds(), deposit_link=resources.DEPOSIT_LINK,
                                     camp_tiles=resources.CAMP_TILES, gates=GATES),
                      inputs=inputs, development=dict(prefix=DEVELOPMENT, results=matches.pop(DEVELOPMENT, None)),
                      evaluation=dict(matches=matches, aggregate=summarize(evaluations)))
        if catalog is not None:
            result["catalog"] = dict(id=catalog.id, build=catalog.data["build"], category_validation="not_independent",
                                     equivalence=equivalence)
        write_new(out, json.dumps(result, allow_nan=False, indent=2) + "\n")
    except (OSError, BadZipFile):
        parser.exit(1, "No se pudo leer SAGE o crear la salida. Usa una ruta de salida nueva.\n")
    except (ValueError, KeyError):
        parser.exit(1, "Las entradas de SAGE no cumplen el esquema o los controles de validación.\n")


if __name__ == "__main__":
    main()
