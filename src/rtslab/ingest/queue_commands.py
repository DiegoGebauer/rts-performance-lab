"""Campos crudos de las acciones de cola DE, con el contador de events.parse."""

from collections import Counter
from struct import unpack, unpack_from
from typing import Any

from mgz import fast
from mgz.fast.enums import Action, Operation

LAYOUTS = {"DE_QUEUE", "SPECIAL", "UNGARRISON"}


def _valid_special(raw: bytes) -> bool:
    # Byte 25: extend. El significado del byte 26 en la variante sigue sin determinarse.
    if raw[25] > 1 or raw[27:29] != b"\x01\x00":
        return False
    marker = raw[16:20]
    if raw[26] == 0:
        return marker == b"\xff" * 4
    if raw[26] != 1 or raw[20:24] != bytes(4):
        return False
    return ((raw[24] == 5 and marker == b"\xff" * 4) or
            (raw[24] == 1 and marker in (b"\x64\x00\x00\x00", bytes(4))))


def decode(action, data) -> dict[str, Any] | None:
    """Devuelve los campos validados, o None si la estructura no coincide."""
    if action not in LAYOUTS or len(data) < 3:
        return None
    player, length = unpack_from("<bh", data)
    raw = data[3:]
    if length != len(raw):
        return None
    if action == "DE_QUEUE":
        if length < 16:
            return None
        selected, = unpack_from("<h", raw)
        building, unit, amount = unpack_from("<hhh", raw, 6)
        if selected < 0 or length != 16 + 4 * selected or min(building, unit, amount) < 0:
            return None
        ids = list(unpack_from(f"<{selected}I", raw, 16))
        return dict(player=player, queue=dict(building_type=building, unit_id=unit, amount=amount, building_ids=ids))
    offset = 29 if action == "SPECIAL" else 21
    if length < offset:
        return None
    selected, = unpack_from("<I", raw)
    if length != offset + 4 * selected:
        return None
    ids = list(unpack_from(f"<{selected}I", raw, offset))
    result: dict[str, Any] = dict(object_ids=ids)
    if action == "SPECIAL":
        if not _valid_special(raw):
            return None
        if raw[24] == 4:
            slot, = unpack_from("<I", raw, 20)
            result["cancel"] = dict(building_ids=ids, slot=slot, player=player, extend=bool(raw[25]))
    return result


def _read_exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise EOFError
    return data


def read(path) -> dict:
    """Lee en binario, sin modificar mgz ni conservar resultados parciales."""
    rows, mismatches = {}, Counter()
    seq = 0
    try:
        with open(path, "rb") as stream:
            header_length, _ = unpack("<II", _read_exact(stream, 8))
            stream.seek(0, 2)
            size = stream.tell()
            if not 8 <= header_length < size:
                raise ValueError("invalid_header_length")
            stream.seek(header_length)
            fast.meta(stream)
            if stream.tell() > size:
                raise EOFError
            while (start := stream.tell()) < size:
                opcode, = unpack("<I", _read_exact(stream, 4))
                if opcode == Operation.POSTGAME.value:
                    break  # El postgame es opcional y no contiene operaciones ACTION.
                if opcode != Operation.ACTION.value:
                    stream.seek(start)
                    operation, _ = fast.operation(stream)
                    if not start < stream.tell() <= size:
                        raise EOFError
                    if operation is Operation.POSTGAME:
                        break
                    continue
                length, = unpack("<I", _read_exact(stream, 4))
                if not 1 <= length <= size - stream.tell() - 4:
                    raise ValueError("invalid_action_length")
                action = Action(_read_exact(stream, 1)[0]).name
                data = _read_exact(stream, length - 1)
                _read_exact(stream, 4)  # El contador del archivo difiere del seq de events.parse.
                seq += 1
                if action == "POSTGAME":
                    break
                if action not in LAYOUTS:
                    continue
                decoded = decode(action, data)
                if decoded is None:
                    mismatches[action] += 1
                    rows[seq] = dict(action=action, layout_mismatch=True)
                else:
                    rows[seq] = dict(action=action, **decoded)
    except Exception:
        return dict(status="read_error", actions=0, by_seq={}, layout_mismatch={})
    return dict(status="ok", actions=seq, by_seq=rows, layout_mismatch=dict(sorted(mismatches.items())))
