"""Lector experimental y conservador de los Town Centers iniciales."""

from math import isfinite
from struct import Struct, error as StructError

from .header import parse_players, read_header

TC_IDS = frozenset({71, 109, 141, 142})
BUILDING_CLASS = bytes([80])
# Conserva el byte de propietario que el formato de mgz salta.
OBJECT = Struct("<BBH19xff")


def _candidates(raw, players):
    positions = {p: set() for p in players}
    offset = raw.find(BUILDING_CLASS)
    while 0 <= offset <= len(raw) - OBJECT.size:
        if raw[offset + 1] in positions:
            _, owner, building_id, x, y = OBJECT.unpack_from(raw, offset)
            if building_id in TC_IDS and all(isfinite(v) and 1 <= v <= 480 and (2 * v).is_integer()
                                             for v in (x, y)):
                positions[owner].add((x, y))
        offset = raw.find(BUILDING_CLASS, offset + 1)
    return positions


def read(path) -> dict:
    result: dict = dict(status="unavailable", reason="unreadable_header", save_version=None,
                        validation="unverified", positions={})
    try:
        _, raw, _, save = read_header(path)
        result.update(save_version=save, validation="sage_67_2" if save == 67.2 else "unverified")
        players = sorted(p["number"] for p in parse_players(raw, save))
        candidates = _candidates(raw, players)
    except (OSError, ValueError, StructError, TypeError):
        return result
    if any(len(points) > 1 for points in candidates.values()):
        result["reason"] = "ambiguous_positions"
    elif not players or any(not points for points in candidates.values()):
        result["reason"] = "missing_positions"
    else:
        result.update(status="ok", reason=None,
                      positions={p: list(next(iter(points))) for p, points in candidates.items()})
    return result
