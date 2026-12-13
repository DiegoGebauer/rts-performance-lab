"""Lectura experimental de los dos campos periódicos expuestos por mgz.fast."""

from struct import unpack
from typing import Any

from mgz import fast
from mgz.fast.enums import Operation

Samples = list[tuple[int, dict[int, dict[str, int]]]]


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
