"""Clasificación de la evidencia de cierre y estabilidad de una grabación."""

from collections.abc import Sequence
from typing import NamedTuple


class Completeness(NamedTuple):
    state: str
    reasons: tuple[str, ...]


def assess(meta: dict) -> Completeness:
    """Clasifica el cierre de la partida a partir del resultado del parser."""
    if not (meta.get("header_ok") and meta.get("parse_complete")):
        errors = meta.get("errors")
        reason = errors[0] if errors else "La cabecera o el cuerpo no se pudieron validar."
        return Completeness("unreadable", (reason,))
    if meta.get("end_confirmed"):
        return Completeness("complete", ("El tiempo del postgame coincide con la duración del cuerpo.",))

    postgame_status = meta.get("postgame_status", "absent")
    if postgame_status == "absent":
        return Completeness("awaiting_end", ("Aún no se encontró el postgame.",))
    if postgame_status == "unreadable":
        error = meta.get("postgame_error")
        reason = f"No se pudo leer el postgame ({error})." if error else "No se pudo leer el postgame."
        return Completeness("end_unverified", (reason,))
    return Completeness("end_unverified", ("El postgame no confirma la duración del cuerpo.",))


def is_stable(
    observations: Sequence[tuple[float, int, int]],
    now: float,
    settle_s: float = 30.0,
    min_observations: int = 2,
) -> bool:
    """Comprueba la cantidad y duración de las observaciones iguales más recientes."""
    if not observations:
        return False

    start, size, mtime_ns = observations[-1]
    count = 0
    for t, observed_size, observed_mtime_ns in reversed(observations):
        if (observed_size, observed_mtime_ns) != (size, mtime_ns):
            break
        start = t
        count += 1
    elapsed = now - start
    return size > 0 and count >= min_observations and elapsed >= max(0.0, settle_s)
