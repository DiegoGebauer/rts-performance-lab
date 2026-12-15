"""Audita una carpeta de catálogo local de esquema 4 y crea un informe JSON."""

import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis.civ_effects import coverage
from rtslab.knowledge.availability import INCONSISTENCY_KINDS, check_catalog
from rtslab.knowledge.catalog import EXTENDED_SCHEMA, load_folder


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog_folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        catalog = load_folder(args.catalog_folder)
    except ValueError:
        parser.error("Carpeta de catálogo inválida.")
    if catalog.schema != EXTENDED_SCHEMA:
        parser.error("Se requiere un catálogo de esquema 4.")

    rows = check_catalog(catalog)
    counts = Counter(row.kind for row in rows)
    by_kind = {kind: [] for kind in INCONSISTENCY_KINDS}
    for row in rows:
        if len(by_kind[row.kind]) < 20:
            by_kind[row.kind].append(asdict(row))
    report = dict(build=catalog.data["build"], counts={kind: counts[kind] for kind in by_kind},
                  examples=by_kind, civ_effects_coverage=coverage(catalog))
    body = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    try:
        with args.output.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(body)
    except FileExistsError:
        parser.error("El archivo de salida ya existe.")
    except OSError:
        parser.error("No se pudo escribir el archivo de salida.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
