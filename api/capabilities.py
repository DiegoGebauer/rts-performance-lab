"""Registro de publicación de PI-0, independiente de la base y de la petición."""

from collections.abc import Mapping, Set
from typing import Literal

from .catalogs import uses_catalog
from .engine_schemas import CapabilityId, Engine, EngineCapability, Start

Origin = Literal["independent_sample", "not_passed", "development", "experimental", "regression"]
Check = Literal["E1", "E2", "P1-B", "P1-C", "P1-D"]
Checks = Mapping[tuple[int, float], Set[Check]]
CHECKS: Checks = {}

# Configuración de catálogo con la que se evaluó cada capacidad. En la otra, la salida cambia (medido en PI-0)
# y la evidencia no se traslada. Las capacidades ausentes dan la misma salida con y sin catálogo.
EVALUATED_WITH_CATALOG: Mapping[CapabilityId, bool] = {
    "tactical.review_suggestions": False,
    "production.producers": True,
    "production.ordered": True,
    "production.estimates": True,
    "production.population_capacity": True,
}

ORIGIN: Mapping[CapabilityId, tuple[Origin, tuple[Check, ...]]] = {
    "map.terrain": ("independent_sample", ("E1",)),
    "map.town_centers": ("independent_sample", ("E1",)),
    "map.constructions": ("independent_sample", ("E1",)),
    "map.fortifications": ("independent_sample", ("E1",)),
    "map.initial_resources": ("not_passed", ("E1",)),
    "tactical.destinations": ("independent_sample", ("E1",)),
    "tactical.contact": ("independent_sample", ("E1",)),
    "tactical.review_suggestions": ("independent_sample", ("E1", "E2")),
    "tactical.groups": ("development", ("E1",)),
    "tactical.windows": ("experimental", ("E2",)),
    "tactical.building_links": ("experimental", ("E2",)),
    "production.producers": ("independent_sample", ("E1", "P1-B")),
    "production.ordered": ("independent_sample", ("E1", "P1-B")),
    "production.estimates": ("experimental", ("P1-B", "P1-C")),
    "production.lower_bounds": ("regression", ("E1",)),
    "production.population_capacity": ("independent_sample", ("P1-D",)),
}


def capabilities(engine: Engine, build: int | None, save_version: float | None, start: Start | None,
                 *, catalog: bool, experimental: bool, checks: Checks | None = None) -> list[EngineCapability]:
    catalog = uses_catalog(engine) and catalog
    registry = CHECKS if checks is None else checks
    confirmed = registry.get((build, save_version), frozenset()) if build is not None and save_version is not None else ()
    prefix = "map" if engine == "spatial" else engine
    result = []
    for ident, (origin, required) in ORIGIN.items():
        if ident.split(".")[0] != prefix:
            continue
        if start == "nomad" and engine in ("spatial", "tactical"):
            origin = "regression"
        enabled = (origin == "independent_sample" and EVALUATED_WITH_CATALOG.get(ident, catalog) == catalog
                   and all(check in confirmed for check in required))
        result.append(EngineCapability(id=ident, state="enabled" if enabled else
                                       "experimental" if experimental else "gated"))
    return result
