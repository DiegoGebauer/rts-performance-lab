"""Mide qué aportan las ventanas tácticas candidatas y los enlaces a edificios frente a la verdad de SAGE.

Lectura de PI-2: ¿hay daño hostil observado cerca de cada ventana (hipótesis), más a menudo que por azar?
No valida el significado de la etiqueta («agresión», «respuesta»…): solo si hubo actividad hostil en el sitio y el
momento que señala. Las 30 partidas ya estaban expuestas al diseño del motor táctico: es descriptivo, no una
evaluación independiente. Solo lee; escribe un archivo nuevo.

Uso: python scripts/evaluate_tactical_signals_sage.py <carpeta SAGE> <salida.json>
Requiere pyarrow (`.venv`).
"""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from rtslab.analysis import spatial, tactical, threat  # noqa: E402
from rtslab.events.parse import parse_replay  # noqa: E402
from rtslab.ingest import initial_objects, start_positions, unit_commands  # noqa: E402
from compare_fixes_sage import _matches  # noqa: E402
import validate_game_state_sage as p1  # noqa: E402
import validate_tactical_sage as tv  # noqa: E402

HIT_BEFORE_MS, HIT_AFTER_MS, HIT_TILES = 10_000, 60_000, 25
SHIFTS_MS = (-300_000, 300_000)
TYPES = ("early_aggression", "defensive_response", "counter_activity", "reinforcement", "target_shift", "withdrawal",
         "multi_front")


def _has_damage(times, damage, window, shift=0):
    left = bisect_left(times, window["start_ms"] + shift - HIT_BEFORE_MS)
    right = bisect_right(times, window["end_ms"] + shift + HIT_AFTER_MS)
    return any(spatial.dist(window["point"], damage[i]["point"]) <= HIT_TILES for i in range(left, right))


def _overlap(a, b):
    return a["start_ms"] <= b["end_ms"] and b["start_ms"] <= a["end_ms"] and spatial.dist(a["point"], b["point"]) <= HIT_TILES


def _game(rec, export, table):
    replay = parse_replay(rec)
    initial = initial_objects.read(rec)
    if initial["status"] != "ok":
        initial["positions"] = start_positions.read(rec)["positions"]
    commands = unit_commands.read(rec)
    truth = tv.read_reference(export)
    state = tactical.build(replay, commands, initial, None, reference_duel=set(truth["civs"]) == {1, 2}, threat_table=table)
    if state["state"] != "ok":
        return None
    damage = tv._damage(truth)
    times = [d["start_ms"] for d in damage]
    windows = [e for e in state["events"] if e["claim"] == "hypothesis"]
    result: dict[str, Any] = dict(windows=defaultdict(lambda: Counter()), review=Counter(), links=Counter(), orders=len(state["orders"]))
    for w in windows:
        counts = result["windows"][w["type"]]
        counts["n"] += 1
        counts["hit"] += _has_damage(times, damage, w)
        for shift in SHIFTS_MS:
            counts["null_n"] += 1
            counts["null_hit"] += _has_damage(times, damage, w, shift)
    for point in (p for p in state["review_moments"] if p["rank"] <= 5):
        anchor = dict(start_ms=point["t_ms"], end_ms=point["t_ms"], point=point["point"])
        hit = _has_damage(times, damage, anchor)
        result["review"]["n"] += 1
        result["review"]["hit"] += hit
        for kind in TYPES:
            coincide = any(w["type"] == kind and _overlap(dict(start_ms=point["from_ms"], end_ms=point["to_ms"], point=point["point"]), w)
                           for w in windows)
            result["review"][f"with_{kind}_n"] += coincide
            result["review"][f"with_{kind}_hit"] += coincide and hit
    entities: Any = truth["entities"]
    for order in state["orders"]:
        target = order["target_id"]
        links = result["links"]
        if order["target_class"] == "enemy_building" and target is not None:
            links["target_building_n"] += 1
            row = entities.get(target)
            links["target_building_right"] += bool(row and tv._kind(row) == "building")
        entity = state["entities"].get(target) if target is not None else None
        if entity is not None and entity.get("initial_type") in spatial.TC_IDS and entity["owner"]["value"] == (3 - order["player"]):
            links["target_initial_tc_n"] += 1
            row = entities.get(target)
            links["target_initial_tc_right"] += bool(row and row.get("ownerId") not in (None, order["player"])
                                                     and {row.get("masterId"), row.get("refMasterId")} & set(spatial.TC_IDS))
        near = order["nearest_enemy_building"]
        if near is not None and near["distance"] <= 10:
            links["near_building_n"] += 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sage = args.sage.resolve()
    output = p1.output_path(args.output)
    table = threat.load_table()
    total: dict[str, Any] = dict(windows=defaultdict(Counter), review=Counter(), links=Counter(), games=Counter(),
                                 games_with=defaultdict(int))
    for prefix, folder, _ in _matches(sage, sage / "benchmark1" / "selection.json"):
        rec = next(p for p in (folder / "aoe2rec").glob("*.aoe2record") if prefix in p.stem.split("_"))
        game = _game(rec, folder / "export60" / prefix / "export60_parquet.zip", table)
        total["games"]["total"] += 1
        if game is None:
            total["games"]["unsupported"] += 1
            continue
        total["games"]["ok"] += 1
        total["links"].update(game["links"])
        total["review"].update(game["review"])
        for kind, counts in game["windows"].items():
            total["windows"][kind].update(counts)
            total["games_with"][kind] += 1
    report = dict(
        games=dict(total["games"]), games_with_window={k: total["games_with"][k] for k in TYPES},
        windows={k: dict(total["windows"][k], rate=total["windows"][k]["hit"] / max(1, total["windows"][k]["n"]),
                         null_rate=total["windows"][k]["null_hit"] / max(1, total["windows"][k]["null_n"])) for k in TYPES},
        review=dict(total["review"]), links=dict(total["links"]),
        note="Muestras ya expuestas: descriptivo. Mide daño hostil cerca de la ventana, no el significado de la etiqueta.")
    p1.write_new(output, json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n")
    print(f"Evaluación escrita: {total['games']['ok']} de {total['games']['total']} partidas.")


if __name__ == "__main__":
    main()
