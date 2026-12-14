from collections import defaultdict
from typing import TypeVar

from rtslab.knowledge import refdata
from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.names import MARKER, replace_markers, resolve, upgraded_units

from .schemas import BuildEvent, Military, Review, TimelineEvent
from .views import MILITARY_TECHS, Row

Event = TypeVar("Event", BuildEvent, TimelineEvent)
KINDS = {"train": "unit", "build": "building", "research": "tech"}


def named_event(event: Event, catalog: Catalog | None) -> Event:
    kind = KINDS.get(event.kind)
    return event.model_copy(update={"what": replace_markers(event.what, kind, catalog)}) if kind else event


def named_military(military: Military, catalog: Catalog | None, orders: list[Row]) -> Military:
    tech_ids: dict[tuple[int, float, str], set[int]] = defaultdict(set)
    if catalog is not None:
        for order in orders:
            ident = order["id"]
            if order["kind"] == "tech" and ident is not None:
                tech_ids[order["player"], order["t_ms"] / 1000, refdata.tech(ident)].add(ident)

    def military_upgrade(ident: int) -> bool:
        return any(name not in refdata.NON_MILITARY for unit_id in upgraded_units(catalog, ident)
                   if (name := resolve(catalog, "unit", unit_id).name) is not None)

    techs = []
    for row in military.techs:
        label = replace_markers(row.tech, "tech", catalog)
        is_military = row.is_military
        if (marker := MARKER.fullmatch(row.tech)) is not None:
            is_military |= label != row.tech and (label in MILITARY_TECHS or military_upgrade(int(marker[2])))
        elif not is_military:
            matches = tech_ids.get((row.player, row.t_s, row.tech), set())
            is_military = bool(matches) and all(map(military_upgrade, matches))
        techs.append(row.model_copy(update={"tech": label, "is_military": is_military}))
    return military.model_copy(update={
        "units": [row.model_copy(update={"unit": replace_markers(row.unit, "unit", catalog)})
                  for row in military.units],
        "techs": techs,
    })


def named_review(report: Review, catalog: Catalog | None) -> Review:
    for finding in report.findings:
        params = finding.params
        for key, kind, output in (("tech_id", "tech", "tech_name"), ("ordered_root_id", "unit", "ordered_root_name")):
            ident = params.get(key)
            if type(ident) is int:
                params[output] = resolve(catalog, kind, ident).name
        options = params.get("options")
        if isinstance(options, list):
            for option in options:
                if isinstance(option, dict) and type(ident := option.get("required_tech_id")) is int:
                    option["required_tech_name"] = resolve(catalog, "tech", ident).name
    return report
