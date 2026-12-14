"""Lectura experimental de los bloques periódicos SYNC."""

from os import PathLike
from struct import Struct, unpack
from typing import Any, BinaryIO

from mgz import fast
from mgz.fast.enums import Operation

Samples = list[tuple[int, dict[int, dict[str, int]]]]
SyncWords = tuple[int, ...]
WordSamples = list[tuple[int, dict[int, SyncWords]]]
BLOCK = Struct("<88I")


def _read_words(stream: BinaryIO, start: int, payload: dict) -> dict[int, SyncWords] | None:
    end = stream.tell()
    offset = end - 4 - BLOCK.size
    if offset < start + 12:  # Opcode, incremento y marcador antes de las palabras.
        return None
    try:
        stream.seek(offset)
        block = stream.read(BLOCK.size)
    finally:
        stream.seek(end)
    if len(block) != BLOCK.size:
        return None
    values = BLOCK.unpack(block)
    players = {}
    for i in range(0, len(values), 11):
        words = values[i:i + 11]
        if not words[1]:
            continue
        player = words[8]
        decoded = payload.get(player)
        if (not 1 <= player <= 8 or player in players or decoded is None
                or words[1] != decoded.get("total_res") or words[6] != decoded.get("obj_count")):
            return None
        players[player] = words
    return players if players.keys() == payload.keys() - {"current_time"} else None


def read_words(path: str | PathLike[str], *, require_finished: bool = False) -> tuple[WordSamples, str | None]:
    """Lee las 11 palabras por jugador. Cualquier fallo descarta todas las muestras."""
    rows: WordSamples = []
    clock = 0
    finished = False
    try:
        with open(path, "rb") as stream:
            header_length, _ = unpack("<II", stream.read(8))
            size = stream.seek(0, 2)
            if not 8 <= header_length < size:
                return [], "sync_read_error"
            stream.seek(header_length)
            fast.meta(stream)
            if stream.tell() > size:
                return [], "sync_read_error"
            while (start := stream.tell()) < size:
                operation, value = fast.operation(stream)
                decoded: Any = value
                if not start < stream.tell() <= size:
                    return [], "sync_read_error"
                if operation is Operation.POSTGAME:
                    finished = decoded.get("world_time") == clock
                if operation is not Operation.SYNC:
                    continue
                increment, _, payload = decoded
                clock += increment
                if payload:
                    players = _read_words(stream, start, payload)
                    if players is None:
                        return [], "sync_layout_unrecognized"
                    if players:
                        rows.append((payload["current_time"], players))
    except Exception:
        return [], "sync_read_error"
    if require_finished and not finished:
        return [], "end_unverified"
    return (rows, None) if rows else ([], "no_sync_samples")


def read(path) -> tuple[Samples, str | None]:
    """Devuelve (muestras, motivo). Un fallo descarta la lectura parcial."""
    rows: Samples = []
    try:
        with open(path, "rb") as stream:
            header_length, _ = unpack("<II", stream.read(8))
            stream.seek(0, 2)
            size = stream.tell()
            stream.seek(header_length)
            fast.meta(stream)
            while stream.tell() < size:
                operation, value = fast.operation(stream)
                decoded: Any = value  # mgz no tipa la carga de cada operación.
                if operation is Operation.SYNC and decoded[2]:
                    payload = decoded[2]
                    players = {player: {k: data[k] for k in ("total_res", "obj_count")}
                               for player, data in payload.items() if player != "current_time"}
                    if players:
                        rows.append((payload["current_time"], players))
    except Exception:
        return [], "sync_read_error"
    return (rows, None) if rows else ([], "no_sync_samples")
