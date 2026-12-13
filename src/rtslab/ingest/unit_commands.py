"""Lector experimental de selecciones DE alineado con el seq de events.parse."""

from collections import Counter
from math import isfinite
from struct import error as StructError, unpack_from
from typing import Any, cast

from mgz import fast
from mgz.fast.enums import Action, Operation

from .queue_commands import _read_exact, decode as decode_queue

# Inicio de los IDs y tipo del contador. None indica un único objeto.
LAYOUTS = {
    "MOVE": (20, "h", 12), "ORDER": (20, "h", 12),
    "PATROL": (88, "I", 0), "DE_ATTACK_MOVE": (88, "I", 0),
    "SPECIAL": (29, "I", 0), "UNGARRISON": (21, "I", 0),
    "FORMATION": (8, "I", 0), "STANCE": (8, "I", 0),
    "STOP": (4, "I", 0), "DE_AUTOSCOUT": (4, "I", 0),
    "FOLLOW": (8, "I", 0), "GUARD": (8, "I", 0),
    "ATTACK_GROUND": (16, "I", 0), "GATHER_POINT": (21, "h", 0),
    "BUILD": (28, "h", 0), "REPAIR": (12, "I", 0), "WALL": (24, "I", 0),
    "DELETE": (4, None, 0), "BACK_TO_WORK": (4, None, 0),
}
REUSING = {"MOVE", "ORDER"}
ROUTES = {"PATROL", "DE_ATTACK_MOVE"}
EMPTY_ID = 0xFFFFFFFF
Row = dict[str, Any]


def _point(x, y):
    return [x if isfinite(x) else None, y if isfinite(y) else None]


def decode(action, data) -> Row | None:
    """Valida el formato y conserva los campos interpretables del comando."""
    if action not in LAYOUTS or len(data) < 3:
        return None
    player, length = unpack_from("<bh", data)
    raw = data[3:]
    offset, fmt, count_at = LAYOUTS[action]
    if length != len(raw) or length < offset:
        return None
    n = unpack_from("<" + fmt, raw, count_at)[0] if fmt else 0
    if (n < 0 and (action not in REUSING or n != -1)) or length != offset + 4 * max(n, 0):
        return None
    ids = list(unpack_from(f"<{max(n, 0)}I", raw, offset)) if fmt else [unpack_from("<I", raw)[0]]
    # Algunas selecciones traen huecos vacíos (-1) que no son objetos.
    ids = [i for i in ids if i != EMPTY_ID]
    row: Row = dict(action=action, player=player, length=length, ids=ids,
                    ids_source="unknown" if n == -1 else "explicit", evidence="observed")
    if fmt:
        row["n"] = n
    else:
        row["object_id"] = ids[0]
    if action in REUSING:
        target, x, y, _, control, queued = unpack_from("<iffhBB", raw)
        if action == "MOVE" and target != -1:
            return None
        x, y = _point(x, y)
        row.update(x=x, y=y, target_id=target, control_held=control, queued=queued)
    elif action in ROUTES:
        count = raw[7]
        if not 1 <= count <= 10:
            return None
        xs, ys = unpack_from("<10f", raw, 8), unpack_from("<10f", raw, 48)
        points = [_point(x, y) for x, y in zip(xs[:count], ys[:count])]
        row.update(reset=raw[4], point_count=count, waypoints=points, x=points[0][0], y=points[0][1])
    elif action == "SPECIAL":
        # Byte 25: "extend" (orden encadenada). Coincide con la referencia SAGE en 935 de 935.
        if raw[16:20] != b"\xff" * 4 or raw[25] > 1 or raw[26:29] != b"\x00\x01\x00":
            return None
        target, x, y = unpack_from("<iff", raw, 4)
        x, y = _point(x, y)
        row.update(target_id=target, x=x, y=y, slot=unpack_from("<I", raw, 20)[0], order_id=raw[24], extend=raw[25])
    elif action in {"UNGARRISON", "ATTACK_GROUND", "GATHER_POINT", "BUILD"}:
        x, y = _point(*unpack_from("<ff", raw, 4))
        row.update(x=x, y=y)
        if action in {"UNGARRISON", "GATHER_POINT"}:
            row["target_id"] = unpack_from("<i", raw, 12)[0]
        if action == "GATHER_POINT":
            row["target_type"] = unpack_from("<i", raw, 16)[0]
        if action == "BUILD":
            row["building_id"] = unpack_from("<I", raw, 12)[0]
    elif action == "WALL":
        x, y, x_end, y_end, building = unpack_from("<4HI", raw, 4)
        row.update(x=x, y=y, x_end=x_end, y_end=y_end, building_id=building)
    elif action in {"FOLLOW", "GUARD", "REPAIR", "STANCE", "FORMATION"}:
        field = {"STANCE": "stance_id", "FORMATION": "formation_id"}.get(action, "target_id")
        row[field] = unpack_from("<I", raw, 4)[0]
    return row


def _other(action, data, action_type) -> Row | None:
    if action == "DE_QUEUE":
        decoded = decode_queue(action, data)
        if decoded is None:
            return None
        queue = decoded["queue"]
        return dict(action=action, player=decoded["player"], ids=queue["building_ids"], ids_source="explicit",
                    length=len(data) - 3, queue=queue, evidence="observed")
    if action_type in (None, Action.ERROR) or action.startswith("DE_UNKNOWN_"):
        return None
    try:
        payload = fast.parse_action(action_type, data)
    except (StructError, IndexError):
        return None
    ids = list(payload.get("object_ids") or ()) if action in {"RESEARCH", "BUY", "SELL"} else []
    de_layout = len(data) == unpack_from("<h", data, 1)[0] + 3
    return dict(action=action, player=payload.get("player_id"), ids=ids,
                ids_source="explicit" if ids else "none", length=len(data) - (3 if de_layout else 0),
                evidence="observed")


def read(path) -> dict:
    """Lee en rb y publica las filas solo tras recorrer todas las acciones."""
    rows: dict[int, Row] = {}
    mismatches, unrecognized = Counter(), []
    selections: dict[int, list[int]] = {}
    seq = clock = 0
    try:
        with open(path, "rb") as stream:
            header_length, _ = unpack_from("<II", _read_exact(stream, 8))
            size = stream.seek(0, 2)
            if not 8 <= header_length < size:
                raise ValueError("invalid_header_length")
            stream.seek(header_length)
            fast.meta(stream)
            if stream.tell() > size:
                raise EOFError
            while (start := stream.tell()) < size:
                opcode, = unpack_from("<I", _read_exact(stream, 4))
                if opcode == Operation.POSTGAME.value:
                    break
                if opcode != Operation.ACTION.value:
                    stream.seek(start)
                    operation, payload = fast.operation(stream)
                    if not start < stream.tell() <= size:
                        raise EOFError
                    if operation is Operation.SYNC:
                        clock += cast(tuple[int, Any, Any], payload)[0]
                    continue
                length, = unpack_from("<I", _read_exact(stream, 4))
                if not 1 <= length <= size - stream.tell() - 4:
                    raise ValueError("invalid_action_length")
                code = _read_exact(stream, 1)[0]
                try:
                    action_type = Action(code)
                except ValueError:
                    action_type = None
                action = action_type.name if action_type is not None else f"action_{code}"
                data = _read_exact(stream, length - 1)
                _read_exact(stream, 4)
                seq += 1
                if action_type is Action.POSTGAME:
                    rows[seq] = dict(seq=seq, t_ms=clock, action=action, player=None, ids=[], ids_source="none")
                    break
                row: Row | None = decode(action, data) if action in LAYOUTS else _other(action, data, action_type)
                if row is None:
                    player = unpack_from("<b", data)[0] if data else None
                    row = dict(action=action, player=player, ids=[], ids_source="unknown", length=max(0, len(data) - 3),
                               layout_mismatch=True, raw_hex=data.hex(" "))
                    mismatches[action] += 1
                    unrecognized.append(row)
                    if action in REUSING:
                        if player is None:
                            selections.clear()
                        else:
                            selections.pop(player, None)
                elif action in REUSING:
                    player = row["player"]
                    if row["n"] >= 0:
                        selections[player] = row["ids"]
                    elif player in selections:
                        row.update(ids=list(selections[player]), ids_source="reused", evidence="reconstructed")
                row.update(seq=seq, t_ms=clock)
                rows[seq] = row
    except Exception:
        return dict(status="read_error", actions=0, by_seq={}, layout_mismatch={}, unrecognized=[])
    return dict(status="ok", actions=seq, by_seq=rows, layout_mismatch=dict(sorted(mismatches.items())),
                unrecognized=unrecognized)
