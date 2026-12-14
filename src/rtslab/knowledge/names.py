"""Resolución de nombres sin modificar las órdenes ni el catálogo."""

import re
from typing import Literal, NamedTuple

from . import refdata
from .catalog import EXTENDED_SCHEMA, Catalog

NameSource = Literal["catalog", "upgraded_unit", "objects", "refdata", "unknown"]
MARKER = re.compile(r"\b(unit|tech)_(\d+)\b")


class ResolvedName(NamedTuple):
    name: str | None
    source: NameSource


def _known(value) -> str | None:
    return value if isinstance(value, str) and value.strip() and not MARKER.fullmatch(value) else None


def upgraded_units(catalog: Catalog | None, tech_id: int) -> list[int]:
    if catalog is None:
        return []
    row = catalog.data["entities"]["tech"].get(str(tech_id), {})
    return row.get("upgrades_units") or []


def resolve(catalog: Catalog | None, kind: str, ident: int | None) -> ResolvedName:
    if ident is None:
        return ResolvedName(None, "unknown")
    if catalog is not None:
        if name := _known(catalog.fact(kind, ident, "name").value):
            return ResolvedName(name, "catalog")
        if kind == "tech":
            names = {resolve(catalog, "unit", unit_id).name for unit_id in upgraded_units(catalog, ident)}
            if len(names) == 1 and (name := next(iter(names))) is not None:
                return ResolvedName(name, "upgraded_unit")
        elif catalog.schema >= EXTENDED_SCHEMA:
            row = catalog.data["objects"].get(str(ident), {})
            if name := _known(row.get("name")):
                return ResolvedName(name, "objects")
    name = _known(refdata.tech(ident) if kind == "tech" else refdata.obj(ident))
    return ResolvedName(name, "refdata" if name else "unknown")


def replace_markers(text: str | None, kind: str, catalog: Catalog | None) -> str | None:
    if text is None:
        return None

    def substitute(marker: re.Match[str]) -> str:
        prefix = "tech" if kind == "tech" else "unit"
        if marker[1] != prefix:
            return marker[0]
        return resolve(catalog, kind, int(marker[2])).name or marker[0]

    return MARKER.sub(substitute, text)
