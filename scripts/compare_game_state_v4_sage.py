"""Compara Game State v3 (hueco por grupo) con v4 (hueco por unidad) contra las muestras públicas de SAGE.

Las 30 partidas ya se usaron para diagnosticar: esto es regresión y comparación exploratoria, no una evaluación
independiente. La hipótesis del hueco individual se formó mirando la cola a 1 s de tres partidas y la cobertura de
cancelaciones de las 29 con resultado, así que ninguna es ajena a ella. Solo lee; escribe un archivo nuevo.

Parte A (30 partidas, verdad cada 60 s): error de las unidades estimadas (aldeanos y militares), cotas y máximo pedido.
Parte B (3 partidas con verdad a 1 s): Idle TC del estimador v2 con los dos modos de hueco.
La identificación del ítem cancelado y la cobertura están en `compare_cancel_slot_sage.py`.

Uso: python scripts/compare_game_state_v4_sage.py <carpeta SAGE> <catálogo del build 188329> <salida.json>
Requiere pyarrow (`.venv`).
"""

import argparse
from collections import Counter, defaultdict
from functools import partial
import json
from pathlib import Path
import random
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from rtslab.analysis import game_state_v2 as v2, game_state_v3 as v3, game_state_v4 as v4  # noqa: E402
from rtslab.events.parse import parse_replay  # noqa: E402
from rtslab.ingest import initial_objects, queue_commands, sync_samples  # noqa: E402
from rtslab.knowledge import catalog as knowledge  # noqa: E402
from compare_fixes_sage import _matches  # noqa: E402
import validate_game_state_sage as p1  # noqa: E402
import validate_game_state2_sage as v2s  # noqa: E402

GROUPS = ("villager", "military")
RESAMPLES, SEED = 2000, "rtslab-gs4-compare"
FINE = ("01328", "01864", "02280")


def _horizon(t_ms):
    return "0-10" if t_ms < 600_000 else "10-20" if t_ms < 1_200_000 else "20+"


def _bound(point, key):
    return point["production"].get(key, {}).get("value")


def _match_rows(rec, export, catalog):
    replay = parse_replay(rec)
    initial = initial_objects.read(rec)
    if initial["status"] != "ok":
        return None
    commands, sync = queue_commands.read(rec), sync_samples.read(rec)
    states = {"v3": v3.build(replay, catalog, initial, sync, commands=commands),
              "v4": v4.build(replay, catalog, initial, sync, commands=commands)}
    reference = p1.read_reference(export, states["v3"]["initial_max_id"]["value"])
    points = {name: p1._at_checkpoints(state, reference)[0] for name, state in states.items()}
    cancels = Counter(r["status"] for r in states["v3"]["cancellations"])
    cancels_v4 = Counter(r["status"] for r in states["v4"]["cancellations"])
    rows = []
    for old, new in zip(points["v3"], points["v4"]):
        for group in GROUPS:
            a = old["production"]["groups"][group]["estimated"]["value"]
            b = new["production"]["groups"][group]["estimated"]["value"]
            if a is None or b is None:
                continue
            rows.append(dict(group=group, horizon=_horizon(old["t_ms"]), truth=old["truth"][group], v3=a, v4=b))
    bounds = []
    for old, new in zip(points["v3"], points["v4"]):
        for name, point in (("v3", old), ("v4", new)):
            for group, key in (("villager", "lower_bound_villagers"), ("military", "lower_bound_units")):
                value = _bound(point, key)
                truth = point["truth"]["villager"] if group == "villager" else sum(point["truth"].values())
                if value is not None:
                    bounds.append(dict(mode=name, kind="lower", group=group, violation=value > truth))
            for group in GROUPS:
                ceiling = point["production"]["groups"][group]["ordered_max"]["value"]
                if ceiling is not None:
                    bounds.append(dict(mode=name, kind="ordered_max", group=group,
                                       violation=ceiling < point["truth"][group]))
    return dict(rows=rows, bounds=bounds, cancels_v3=cancels, cancels_v4=cancels_v4)


def _mae(rows, key):
    return sum(abs(r[key] - r["truth"]) for r in rows) / len(rows) if rows else None


def _bootstrap(games, statistic):
    rng = random.Random(SEED)
    values = []
    for _ in range(RESAMPLES):
        sample = [games[rng.randrange(len(games))] for _ in games]
        value = statistic(sample)
        if value is not None:
            values.append(value)
    values.sort()
    return [values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]] if values else None


def _summarize(per_game):
    report: dict[str, Any] = {}
    for group in GROUPS:
        games = [[r for r in g["rows"] if r["group"] == group] for g in per_game]
        rows = [r for g in games for r in g]
        differing = [r for r in rows if r["v3"] != r["v4"]]

        def delta(sample):
            pooled = [r for g in sample for r in g]
            a, b = _mae(pooled, "v3"), _mae(pooled, "v4")
            return None if a is None or b is None else b - a

        report[group] = dict(
            checkpoints=len(rows), mae_v3=_mae(rows, "v3"), mae_v4=_mae(rows, "v4"),
            delta_mae_ci95=_bootstrap(games, delta),
            games_changed=sum(any(r["v3"] != r["v4"] for r in g) for g in games), games=len(games),
            changed_checkpoints=len(differing), changed_mae_v3=_mae(differing, "v3"), changed_mae_v4=_mae(differing, "v4"),
            by_horizon={h: dict(n=len(sub), mae_v3=_mae(sub, "v3"), mae_v4=_mae(sub, "v4"))
                        for h in ("0-10", "10-20", "20+") if (sub := [r for r in rows if r["horizon"] == h])})
    violations: dict[str, Any] = defaultdict(lambda: dict(n=0, violations=0))
    for game in per_game:
        for row in game["bounds"]:
            entry = violations[f'{row["mode"]}.{row["kind"]}.{row["group"]}']
            entry["n"] += 1
            entry["violations"] += row["violation"]
    report["bounds"] = dict(sorted(violations.items()))
    total3, total4 = Counter(), Counter()
    for game in per_game:
        total3.update(game["cancels_v3"])
        total4.update(game["cancels_v4"])
    report["cancellations"] = dict(v3=dict(total3), v4=dict(total4))
    return report


def _idle(sage, catalog):
    """Mismas partidas y mismo estimador; solo cambia el modo del hueco en las colas."""
    original, out = v2._build, {}
    for mode in ("group", "unit"):
        v2._build = partial(original, cancel_slots=mode)
        try:
            for prefix in FINE:
                raw, _ = v2s._evaluate(sage, prefix, catalog, [])
                out.setdefault(prefix, {})[mode] = raw["idle"]
        finally:
            v2._build = original
    summary: dict[str, Any] = {}
    for mode in ("group", "unit"):
        rows = [r for prefix in FINE for r in out[prefix][mode]]
        errors = [r["estimate"] - r["truth"] for r in rows]
        base = [r["baseline"] - r["truth"] for r in rows]
        summary[mode] = dict(n=len(rows), mae_s=sum(map(abs, errors)) / len(rows) if rows else None,
                             bias_s=sum(errors) / len(rows) if rows else None,
                             baseline_mae_s=sum(map(abs, base)) / len(rows) if rows else None,
                             unknown_s=sum(r["unknown"] for r in rows))
    summary["rows_that_differ"] = sum(
        a["estimate"] != b["estimate"] for prefix in FINE for a, b in zip(out[prefix]["group"], out[prefix]["unit"]))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sage = args.sage.resolve()
    output = p1.output_path(args.output)
    catalog = knowledge.load_folder(args.catalog)
    per_game, skipped = [], []
    for prefix, folder, _ in _matches(sage, sage / "benchmark1" / "selection.json"):
        rec = next(p for p in (folder / "aoe2rec").glob("*.aoe2record") if prefix in p.stem.split("_"))
        result = _match_rows(rec, folder / "export60" / prefix / "export60_parquet.zip", catalog)
        (skipped.append(prefix) if result is None else per_game.append(result))
    report = dict(partA=_summarize(per_game), skipped=skipped, partB_idle=_idle(sage, catalog),
                  note="Muestras ya expuestas: regresión y comparación exploratoria, no evaluación independiente.")
    p1.write_new(output, json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n")
    print(f"Comparación escrita: {len(per_game)} partidas, {len(skipped)} omitidas.")


if __name__ == "__main__":
    main()
