"""Compara el HP observado de unidades recién vistas (SAGE, build 67.2 / 175278) con el HP base del catálogo.

Es una comprobación **exploratoria y confundida**: el catálogo es del build 188329 y SAGE del 175278, y el HP de
una unidad recién vista incluye mejoras y bonificaciones que aún no están modeladas. Sirve para detectar tipos
cuyo HP base es claramente distinto y para ver qué valores aparecen, no para validar efectos. Las 30 partidas ya
estaban expuestas al desarrollo. Solo lee; escribe un archivo nuevo.

Uso: python scripts/ci1_hp_sage.py <carpeta SAGE> <catalog.json> <salida.json>   (requiere pyarrow, `.venv`)
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from compare_fixes_sage import _matches  # noqa: E402
import validate_game_state_sage as p1  # noqa: E402
import validate_tactical_sage as tv  # noqa: E402

MINIMUM = 10


def observations(export):
    """HP del primer instante en que se ve cada unidad de un jugador, con su civilización."""
    with ZipFile(export) as archive:
        civs = tv._players(archive)
        times = {r[tv.WINDOW]: r["time"] for r in tv._rows(archive, "world", [tv.WINDOW, "time"])}
        first = {}
        for row in tv._rows(archive, "entities", tv.ENTITY_COLUMNS):
            t, ident = times.get(row[tv.WINDOW]), row["id"]
            if ident is None or t is None or row["type"] != 70 or row["ownerId"] not in (1, 2) or row["hp"] is None:
                continue
            if ident not in first or t < first[ident]["t"]:
                first[ident] = dict(row, t=t)
    return [dict(civ=civs.get(row["ownerId"]), unit=row["refMasterId"], hp=row["hp"], minute=row["t"] / 60000)
            for row in first.values() if row["refMasterId"] is not None]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = p1.output_path(args.output)
    catalog = json.loads(args.catalog.read_text(encoding="utf8"))
    base = {int(k): row["hp"] for k, row in catalog["stats"]["unit"].items() if row.get("hp") is not None}
    names = {int(k): row.get("name") for k, row in catalog["entities"]["unit"].items()}
    sage = args.sage.resolve()
    rows = []
    games = 0
    for prefix, folder, _ in _matches(sage, sage / "benchmark1" / "selection.json"):
        rows += observations(folder / "export60" / prefix / "export60_parquet.zip")
        games += 1
    by_unit = defaultdict(list)
    for row in rows:
        by_unit[row["unit"]].append(row)
    report = []
    for unit, items in sorted(by_unit.items()):
        if len(items) < MINIMUM:
            continue
        reference = base.get(unit)
        values = Counter(round(r["hp"], 1) for r in items)
        n = len(items)
        report.append(dict(
            unit=unit, name=names.get(unit), observations=n, catalog_hp=reference,
            at_base=None if reference is None else sum(abs(r["hp"] - reference) < .5 for r in items) / n,
            above_base=None if reference is None else sum(r["hp"] > reference + .5 for r in items) / n,
            below_base=None if reference is None else sum(r["hp"] < reference - .5 for r in items) / n,
            most_common=values.most_common(4)))
    covered = sum(base.get(r["unit"]) is not None for r in rows)
    result = dict(
        games=games, observations=len(rows), with_catalog_hp=covered, types_with_minimum=len(report),
        note="Exploratorio y confundido: build 175278 frente a 188329, mejoras y bonificaciones sin modelar. No valida efectos.",
        types=report)
    p1.write_new(output, json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n")
    print(f"{games} partidas, {len(rows)} observaciones, {covered} con HP de catálogo, {len(report)} tipos con ≥ {MINIMUM}.")


if __name__ == "__main__":
    main()
