"""Intervalos heurísticos de llegada a partir de órdenes observadas.

Las bonificaciones de Malay y Persians proceden de las descripciones del
catálogo 188329 y se corroboraron con llegadas observadas de una muestra 1v1.
No se verificaron dentro del juego. La misma muestra motiva la tolerancia de
reloj y la espera de cola. Las cancelaciones cercanas no predijeron si hubo
llegada y quedan fuera del estimador.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from ..knowledge.refdata import AGE_TECHS, TC_SECONDS

CLOCK_TOLERANCE = 1.02
NOMINAL_S = {age: TC_SECONDS[age] for age in AGE_TECHS}
MAX_QUEUE_WAIT_S = 90
AGE_SPEED_BY_CIV = {
    "Malay": dict.fromkeys(NOMINAL_S, 1.66),
    "Persians": dict(zip(NOMINAL_S, (1.05, 1.10, 1.15))),
}
AGE_NAMES = ("Dark Age", *NOMINAL_S)
IDLE_ESTIMATED_BOUNDARY_ISSUE = "la ventana usa una llegada de edad estimada"
IDLE_BOUND_EXCEEDED_ISSUE = "la estimación supera la cota física de la ventana"
IDLE_BOUND_TOLERANCE_S = 1

AgeKey = tuple[int, str]


@dataclass(frozen=True)
class AgeEstimate:
    player: int
    age: str
    click_first_ms: int
    click_last_ms: int
    n_clicks: int
    lo_ms: int
    hi_ms: int
    status: Literal["not_reached", "possibly_not_reached", "bounded"]
    speed_factor_max: float


def speed_factor_max(civ: str | None, age: str) -> float:
    return 1.66 if not civ else AGE_SPEED_BY_CIV.get(civ, {}).get(age, 1.0)


def estimate_arrivals(clicks: Mapping[AgeKey, Sequence[int]], observed: Mapping[AgeKey, int],
                      civs: Mapping[int, str | None], duration_ms: int | None) -> list[AgeEstimate]:
    estimates = []
    for (player, age), times in sorted(clicks.items()):
        if not times or age not in NOMINAL_S or (player, age) in observed:
            continue
        first, last = min(times), max(times)
        factor = speed_factor_max(civs.get(player), age)
        # Redondear hacia abajo conserva el extremo inferior en ms enteros.
        lo = first + int(1000 * NOMINAL_S[age] / (factor * CLOCK_TOLERANCE))
        hi = last + 1000 * (NOMINAL_S[age] + MAX_QUEUE_WAIT_S)
        if duration_ms is not None and lo > duration_ms:
            status = "not_reached"
        elif duration_ms is not None and hi > duration_ms:
            status = "possibly_not_reached"
        else:
            status = "bounded"
        estimates.append(AgeEstimate(player, age, first, last, len(times), lo, hi, status, factor))
    return estimates


def usable(estimates: Iterable[AgeEstimate]) -> dict[int, dict[str, int]]:
    arrivals: dict[int, dict[str, int]] = defaultdict(dict)
    for estimate in estimates:
        if estimate.status == "bounded":
            arrivals[estimate.player][estimate.age] = estimate.lo_ms
    return dict(arrivals)


def idle_age_bound(age: str, n_tcs: int | Iterable[float], start_s: float, end_s: float,
                   next_clicks_s: Iterable[float], civ: str | None) -> float:
    """Máximo de TC-s desde las primeras órdenes, menos una investigación necesaria.

    Un entero conserva el cálculo histórico con todos los TC desde el inicio.
    """
    next_age = AGE_NAMES[AGE_NAMES.index(age) + 1:][:1]
    research_s = 0.0
    if next_age and any(start_s <= click < end_s for click in next_clicks_s):
        target = next_age[0]
        research_s = NOMINAL_S[target] / (speed_factor_max(civ, target) * CLOCK_TOLERANCE)
    capacity_s = (n_tcs * (end_s - start_s) if isinstance(n_tcs, int)
                  else sum(max(0.0, end_s - max(start_s, first)) for first in n_tcs))
    return capacity_s - research_s
