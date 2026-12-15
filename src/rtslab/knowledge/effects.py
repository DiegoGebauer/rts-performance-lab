"""Modelo inmutable de efectos y reglas de evidencia para un mismo build."""

from dataclasses import asdict, dataclass, field, fields
from itertools import combinations
from math import isclose, isfinite
from types import MappingProxyType
from typing import Iterable, Literal, Mapping


Number = int | float
Status = Literal["unknown", "described", "base", "verified"]
VerificationStatus = Literal["unknown", "described", "base", "verified", "conflict"]
Attribute = Literal["attack", "armor", "bonus_damage", "hp", "range", "min_range", "speed",
                    "reload_time", "line_of_sight", "cost", "train_time", "research_time"]
Operation = Literal["add", "mul", "set"]
OriginKind = Literal["civ_bonus", "team_bonus", "tech", "unique_tech"]
Scope = Literal["self", "team", "civ"]

AGES = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
CLASS_NAMES = {3: "pierce", 4: "melee"}
VERIFICATION_TOLERANCE = 1e-6
_STATUSES: tuple[Status, ...] = ("unknown", "described", "base", "verified")


@dataclass(frozen=True)
class Source:
    family: Literal["dat", "strings", "observation"]
    origin: str
    build: int
    value: Number | None = None


@dataclass(frozen=True)
class Targets:
    unit_ids: tuple[int, ...] = ()
    lines: tuple[int, ...] = ()
    armor_classes: tuple[int, ...] = ()
    groups: tuple[str, ...] = ()
    all_units: bool = False

    def __post_init__(self) -> None:
        for key in ("unit_ids", "lines", "armor_classes", "groups"):
            object.__setattr__(self, key, tuple(sorted(set(getattr(self, key)))))


@dataclass(frozen=True)
class Condition:
    age_min: str | None = None
    age_max: str | None = None
    requires_tech: int | None = None
    versus_class: int | None = None
    scope: Scope = "civ"
    versus_group: str | None = None
    ages: tuple[str, ...] = ()
    upgrade_only: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "ages", tuple(self.ages))


@dataclass(frozen=True)
class Effect:
    id: str
    origin_kind: OriginKind
    origin: str | int
    attribute: Attribute
    op: Operation
    values_by_age: Mapping[str, Number]
    targets: Targets
    condition: Condition
    status: Status
    sources: tuple[Source, ...] = field(default_factory=tuple)
    text: str = ""
    attack_class: int | None = None
    armor_class: int | None = None
    versus_class: int | None = None
    resource: str | None = None
    direction: Literal["dealt", "received"] = "dealt"

    def __post_init__(self) -> None:
        object.__setattr__(self, "values_by_age", MappingProxyType(dict(sorted(self.values_by_age.items()))))
        object.__setattr__(self, "sources", tuple(self.sources))

    def to_dict(self) -> dict:
        """Representación JSON con edades como claves y sin compartir estado mutable."""
        row = {item.name: getattr(self, item.name) for item in fields(self)}
        row.update(values_by_age=dict(self.values_by_age), targets=asdict(self.targets),
                   condition=asdict(self.condition), sources=[asdict(source) for source in self.sources])
        return row


def verification_status(sources: Iterable[Source],
                        *, tolerance: float = VERIFICATION_TOLERANCE) -> VerificationStatus:
    """Compara valores del mismo hecho y build con una tolerancia absoluta.

    Una discrepancia tiene prioridad sobre las coincidencias. Una observación
    y una familia distinta deben aportar valores comparables para verificar.
    """
    if not isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid_verification_tolerance")
    sources = tuple(sources)
    measured = [(source, source.value) for source in sources if source.value is not None]
    if any(not isfinite(value) for _, value in measured):
        raise ValueError("invalid_source_value")
    independent = False
    for (first, value), (second, other) in combinations(measured, 2):
        if first.build != second.build:
            continue
        if not isclose(value, other, rel_tol=0, abs_tol=tolerance):
            return "conflict"
        independent |= first.family != second.family and "observation" in (first.family, second.family)
    if independent:
        return "verified"
    if any(source.family == "strings" for source in sources):
        return "described"
    if any(source.family == "dat" for source in sources):
        return "base"
    return "unknown"


def weakest(statuses: Iterable[Status]) -> Status:
    """unknown < described < base < verified. El texto añade incertidumbre gramatical."""
    return _STATUSES[min(map(_STATUSES.index, statuses), default=0)]
