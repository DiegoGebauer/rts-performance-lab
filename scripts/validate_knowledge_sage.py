"""Corrobora los tipos y las estadísticas de un catálogo con masters de SAGE entre builds."""

import argparse
from collections import Counter, defaultdict
import io
import json
from math import isclose, isfinite
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if __package__:
    from .spatial_report import ROOT, output_path, write_new
    from .validate_spatial_sage import _private_data, _sha256, inside
else:
    from spatial_report import ROOT, output_path, write_new
    from validate_spatial_sage import _private_data, _sha256, inside

from rtslab.knowledge import catalog as knowledge

SAGE_BUILD = 175278
DETAIL_IDS = (79, 82, 109, 234, 235)
STATS = {"hp": ("hp",), "range": ("origWeaponRange", "weaponRange"),
         "min_range": ("minimumWeaponRange",), "garrison_capacity": ("objCapacity",),
         "reload_time": ("speedOfAttack",)}
MASTER_COLUMNS = ["id", "playerId", "type", "objectGroup", "radiusX", "radiusY", "attributesHeld",
                  *(column for columns in STATS.values() for column in columns)]


def archives(sage):
    for_seconds = {}
    for seconds, folder in ((60, "export60"), (1, "export1s")):
        root = inside(sage / folder, sage)
        if not root.is_dir():
            continue
        for sample in sorted(root.iterdir()):
            if sample.is_dir() and re.fullmatch(r"[0-9]{3,6}", sample.name):
                archive = inside(sample / f"{folder}_parquet.zip", sage)
                if archive.is_file():
                    for_seconds[sample.name] = (seconds, archive)
    return for_seconds


def _usable(value):
    return type(value) in (int, float) and isfinite(value)


def _distribution(rows, field):
    counts = Counter(row[field] for row in rows if _usable(row.get(field)))
    return [dict(value=value, count=count) for value, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def _comparison(expected, rows, fields, *, identity=False):
    counts, column = [], None
    for field in fields:
        counts = _distribution(rows, field)
        if counts:
            column = field
            break
    value = counts[0]["value"] if counts and (len(counts) == 1 or counts[0]["count"] > counts[1]["count"]) else None
    if identity and len(counts) > 1:
        status = "mixed"
    elif not _usable(expected) or value is None:
        status = "unknown"
    else:
        same = expected == value if identity else isclose(expected, value, rel_tol=0, abs_tol=1e-6)
        status = "match" if same else "mismatch"
    return dict(catalog=expected, sage=value, column=column, status=status, observed=counts)


def compare(catalog, masters) -> dict:
    by_id = defaultdict(list)
    for row in masters:
        if type(row.get("id")) is int:
            by_id[row["id"]].append(row)
    objects = catalog.data["objects"]
    result, counts = {}, defaultdict(Counter)
    for ident, rows in sorted(by_id.items()):
        obj = objects.get(str(ident))
        if obj is None:
            continue
        gaia = [row for row in rows if row.get("playerId") == 0]
        base = gaia or rows
        identity = dict(object_class=_comparison(obj["class"], rows, ("objectGroup",), identity=True),
                        object_type=_comparison(obj["type"], rows, ("type",), identity=True))
        report: dict = dict(sample_rows=len(rows), used_rows=len(base), selection="gaia" if gaia else "mode", **identity)
        for field, comparison in identity.items():
            counts[field][comparison["status"]] += 1
        kind = next((kind for kind in ("building", "unit") if str(ident) in catalog.data["entities"][kind]), None)
        if kind is not None:
            report["kind"] = kind
            stats = {field: _comparison(catalog.stat(kind, ident, field).value, base, columns)
                     for field, columns in STATS.items()}
            report["stats"] = stats
            for field, comparison in stats.items():
                counts[field][comparison["status"]] += 1
        if ident in DETAIL_IDS:
            report["detail"] = {field: _distribution(base, field) for field in MASTER_COLUMNS
                                if field not in ("id", "playerId", "attributesHeld")}
            attributes = {json.dumps(row.get("attributesHeld"), sort_keys=True) for row in base}
            report["detail"]["attributesHeld"] = [json.loads(value) for value in sorted(attributes)]
        result[str(ident)] = report
    return dict(ids=result, summary={field: dict(count) for field, count in counts.items()},
                detail={str(ident): result.get(str(ident)) for ident in DETAIL_IDS},
                catalog_only=sorted(int(ident) for ident in objects if int(ident) not in by_id),
                sage_only=sorted(ident for ident in by_id if str(ident) not in objects))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sage-dir", type=Path, default=ROOT / "data" / "external" / "sage")
    args = parser.parse_args()
    try:
        sage = args.sage_dir.resolve()
        if _private_data(sage):
            raise ValueError("--sage-dir apunta a una carpeta privada de data/.")
        out = output_path(args.out)
        catalog = knowledge.load_folder(args.catalog)
        if catalog.schema < knowledge.EXTENDED_SCHEMA:
            raise ValueError("--catalog requiere el esquema 4.")
        inputs = archives(sage)
        if not inputs:
            raise ValueError("No hay muestras de SAGE en --sage-dir.")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    import pyarrow.parquet as pq

    try:
        masters, provenance = [], {}
        for sample, (seconds, archive) in sorted(inputs.items()):
            with ZipFile(archive) as zipped:
                table = pq.read_table(io.BytesIO(zipped.read("masters.parquet")), columns=MASTER_COLUMNS)
                masters.extend(table.to_pylist())
            provenance[sample] = dict(export_seconds=seconds, sha256=_sha256(archive), rows=table.num_rows)
        result = dict(validation="cross_build_corroboration", sage_build=SAGE_BUILD, catalog=catalog.id,
                      catalog_build=catalog.data["build"], inputs=provenance, **compare(catalog, masters))
        write_new(out, json.dumps(result, allow_nan=False, indent=2) + "\n")
    except (OSError, ValueError, KeyError, BadZipFile):
        parser.exit(1, "No se pudo leer masters.parquet o escribir la salida. Usa una ruta de salida nueva.\n")


if __name__ == "__main__":
    main()
