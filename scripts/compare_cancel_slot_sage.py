"""Contrasta dos lecturas del hueco de cancelación (`SPECIAL` orden 4) con las muestras públicas de SAGE.

- Grupo: el hueco indexa grupos de ítems iguales consecutivos (la lectura que usa hoy `game_state_v2`).
- Individual: el hueco indexa unidades sueltas; una tecnología ocupa un hueco.

Es investigación: no cambia el motor ni el validador. La comparación 1 s (precisión) ejecuta una copia en memoria
del validador `validate_game_state2_sage.py` con la búsqueda del hueco sustituida. La de cobertura sustituye
`_Queues._cancel` también en memoria y necesita el entorno de la API (`.venv-web`).

Uso: python scripts/compare_cancel_slot_sage.py <carpeta SAGE> <carpeta del catálogo del build 188329> [--control | --coverage]
Solo lee. No usa grabaciones privadas ni la base local.
"""

import argparse
from collections import Counter
from pathlib import Path
import sys
from typing import Any
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

FINE = ("01328", "01864", "02280")
OLD = """            slot = cancel["slot"]
            check = None
            if slot < len(pending):
                original, kind, item, _ = pending[slot]"""
NEW = """            slot = cancel["slot"]
            check = None
            position = _locate(pending, slot)
            if position is not None:
                slot = position
                original, kind, item, _ = pending[slot]"""


class _Stop(Exception):
    pass


def _by_group(pending, slot):
    return slot if slot < len(pending) else None


def _by_unit(pending, slot, shift=0):
    slot += shift
    total = 0
    for index, (_, kind, _, count) in enumerate(pending):
        total += count if kind == "unit" else 1
        if 0 <= slot < total:
            return index
    return None


def _validator(locate):
    """Copia en memoria de la comprobación de colas con otra búsqueda del hueco."""
    path = ROOT / "scripts" / "validate_game_state2_sage.py"
    source = path.read_text(encoding="utf8")
    if source.count(OLD) != 1:
        raise SystemExit("El validador cambió: actualiza la sustitución de este script.")
    module = types.ModuleType("validator_copy")
    module.__dict__.update(__file__=str(path), __package__=None, _locate=locate)
    exec(compile(source.replace(OLD, NEW), str(path), "exec"), module.__dict__)
    return module


def _precision(sage, catalog_folder, locate):
    from rtslab.knowledge import catalog as knowledge

    module = _validator(locate)
    catalog = knowledge.load_folder(catalog_folder)
    original, checks = getattr(module, "_queue_checks"), []

    def capture(*args, **kwargs):
        checks.extend(check for _, check in original(*args, **kwargs)[0])
        raise _Stop

    setattr(module, "_queue_checks", capture)
    for prefix in FINE:
        try:
            module._evaluate(sage, prefix, catalog, [])
        except _Stop:
            pass
    return Counter(checks)


def _individual_cancel(self, event, building, slot):
    from rtslab.analysis import game_state_v2 as v2

    pending = self.pending[building]
    row: dict[str, Any] = dict(**v2._ref(event), building_instance_id=building, slot=slot)
    self.cancelled.append(row)
    if slot >= len(pending):
        row.update(status="no_pending_item", item=v2._unknown("no_pending_item"))
        return
    job = pending[slot]
    del pending[slot]
    self._remove(job, event["t_ms"], "cancelled", seq=event["seq"])
    row.update(status="matched", item=v2._value(dict(
        kind=job["kind"], id=job["id"], order_seq=job["seq"], units=job["units"], player=job["player"],
        group=v2._group(job["id"]) if job["kind"] == "unit" else None), "reconstructed"))
    if slot == 0:
        self._start(building, event["t_ms"])


def _coverage(sage):
    from api.analysis_child import parse  # pyright: ignore[reportMissingImports]
    from api.engine_child import compute_engine  # pyright: ignore[reportMissingImports]
    from rtslab.analysis import game_state_v2 as v2

    files = sorted(sage.rglob("*.aoe2record"))
    original = v2._Queues._cancel
    for name, method in (("grupo (actual)", original), ("individual", _individual_cancel)):
        v2._Queues._cancel = method
        total = Counter()
        for path in files:
            out = compute_engine("production", parse(path), path, ROOT / "data" / "knowledge")
            if out.data is None:
                continue
            total["partidas"] += 1
            for row in out.data.unit_orders.cancellations or []:
                total["cancelaciones"] += 1
                total[row.status] += 1
            for participant in out.data.unit_orders.participants:
                total["participantes"] += 1
                total["con «≤»"] += bool(participant.net_is_upper_bound)
        print(name, dict(total))
    v2._Queues._cancel = original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sage", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--control", action="store_true", help="repite la lectura individual con el hueco desplazado")
    parser.add_argument("--coverage", action="store_true", help="solo la cobertura en todas las muestras (requiere .venv-web; la precisión requiere .venv con pyarrow)")
    args = parser.parse_args()
    sage = args.sage.resolve()
    if args.coverage:
        _coverage(sage)
        return
    print("grupo:", dict(_precision(sage, args.catalog, _by_group)))
    print("individual:", dict(_precision(sage, args.catalog, _by_unit)))
    if args.control:
        for shift in (1, 2, -1):
            print(f"individual con hueco {shift:+d}:",
                  dict(_precision(sage, args.catalog, lambda pending, slot, s=shift: _by_unit(pending, slot, s))))


if __name__ == "__main__":
    main()
