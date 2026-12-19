import re
from collections import Counter
from typing import Annotated, Literal, NotRequired, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, model_validator
from typing_extensions import TypedDict

from .views import Age

API_VERSION = "1"
STORED_FORMAT_VERSION = "3"
CONTRACT_VERSION = "10"
ID_PATTERN = r"^[0-9a-f]{32}$"
PROFILE_PATTERN = r"^[0-9]{1,12}$"
Evidence = Literal["observed", "reconstructed", "estimated", "unknown"]
State = Literal["complete", "awaiting_end", "end_unverified"]
Status = Literal["queued", "running", "done", "failed"]
ErrorCode = Literal["empty_file", "bad_extension", "too_large", "capacity_exceeded", "upload_timeout", "invalid_header", "header_too_large",
                    "unreadable_recording", "analysis_timeout", "analysis_memory", "analysis_failed",
                    "not_found", "bad_request", "outdated_analysis"]
Reason = Literal["header", "meta", "body", "inconsistent_header"]
Value = int | float | str | None


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, hide_input_in_errors=True)


class Metric(ContractModel):
    value: Value
    evidence: Evidence
    note: str | None
    unit: str | None

    @model_validator(mode="after")
    def check_absence(self) -> Self:
        if self.value is None and self.evidence != "unknown":
            raise ValueError("Un dato ausente requiere evidencia unknown.")
        return self


def metric(value: Value, evidence: str = "observed", *, note: str | None = None,
           unit: str | None = None) -> Metric:
    prefix = re.split(r" \(|:", evidence, maxsplit=1)[0].strip()
    if prefix not in ("observed", "reconstructed", "estimated", "unknown"):
        return Metric(value=value, evidence="unknown", note=evidence, unit=unit)
    return Metric(value=value, evidence=prefix if value is not None else "unknown", note=note, unit=unit)


class Error(ContractModel):
    code: ErrorCode
    message: str


class ErrorResponse(ContractModel):
    error: Error


class UploadResult(ContractModel):
    job_id: str | None
    status: Literal["queued", "done"]
    match_id: str | None
    duplicate: bool


class JobStatus(ContractModel):
    job_id: str
    status: Status
    match_id: str | None
    error: Error | None
    created_at: str
    finished_at: str | None


class Version(ContractModel):
    api: str
    contract: str
    engine: str
    result_schema: int
    parser: str
    idle_tc_version: int


class Health(ContractModel):
    status: Literal["ok"]


class Completeness(ContractModel):
    state: State
    label: str
    reasons: list[str]


class Header(ContractModel):
    mode: Metric
    map: Metric
    duration_s: Metric
    game_build: Metric
    save_version: Metric
    game_version: Metric
    header_validated: bool
    duel_confirmed: bool
    owner: int | None = None


class Suppressed(ContractModel):
    field: str
    reason: str


class Compatibility(ContractModel):
    catalog: Literal["validated", "unvalidated"]
    notes: list[str]
    suppressed: list[Suppressed]


class Player(ContractModel):
    number: int
    alias: str
    civ: Metric
    rating: Metric
    name: str | None = Field(default=None, repr=False)


class AgeUp(ContractModel):
    player: int
    age: Age
    order_s: Metric
    arrival_s: Metric
    effective_start_s: Metric
    queue_wait_s: Metric
    implied_speed: Metric


class AgeProduction(ContractModel):
    age: Age
    villager_orders: Metric
    house_orders: Metric


class Production(ContractModel):
    player: int
    villager_orders: Metric
    house_orders: Metric
    by_age: list[AgeProduction] | None


class IdleTC(ContractModel):
    player: int
    age: Age
    idle_s: Metric
    n_tcs: Metric
    n_tcs_identified: Metric
    tc_equivalent: Metric
    comparable: bool
    issues: list[str]
    note: str
    algorithm_version: int = 1
    stale: bool = True

    @model_validator(mode="before")
    @classmethod
    def legacy_counts(cls, row):
        if isinstance(row, dict) and type(version := row.get("algorithm_version", 1)) is int and version < 4:
            return {"n_tcs_identified": metric(None), "tc_equivalent": metric(None), **row, "stale": True}
        return row


class TimedEvent(ContractModel):
    player: int
    t_s: float
    what: str | None
    age: Age
    evidence: Evidence


class TimelineEvent(TimedEvent):
    kind: Literal["age", "build", "research", "train", "market", "other"]


class BuildEvent(TimedEvent):
    kind: Literal["age", "build", "research", "train"]
    qty_total: int | None
    qty_per_building: int | None


class BuildPage(ContractModel):
    total: int
    offset: int
    limit: int
    rows: list[BuildEvent]


class ProfileInput(ContractModel):
    profile_id: str = Field(pattern=PROFILE_PATTERN, repr=False)


class Profile(ContractModel):
    configured: bool
    masked: str | None
    remembered: bool = False


class IdentityInput(ContractModel):
    player: int | None


class Identity(ContractModel):
    state: Literal["manual", "profile", "recorder", "unknown"]
    me: int | None
    note: str | None
    recorder: int | None = None
    recorder_evidence: Literal["observed"] = "observed"


class RememberProfileInput(ContractModel):
    player: int


IconCategory = Literal["civs", "units", "buildings", "techs", "ui"]


class IconStatus(ContractModel):
    enabled: bool
    attribution: str | None


class Result(ContractModel):
    state: Literal["determined", "unknown"]
    winner: int | None
    resigned: list[int]
    source: str
    reliability: str
    evidence: Literal["reconstructed", "unknown"]
    note: str | None


class PlayerMetric(ContractModel):
    player: int
    metric: Metric


class Comparison(ContractModel):
    key: str
    label: str
    evidence: Evidence
    values: list[PlayerMetric]


class OrdersPoint(ContractModel):
    player: int
    minute: float
    total: int
    per_building: int | None


class OrdersSeries(ContractModel):
    evidence: Evidence
    note: str
    points: list[OrdersPoint]


class MarketResource(ContractModel):
    resource: Literal["food", "wood", "stone", "gold"]
    kind: Literal["buys", "sells"]
    orders: Metric


class Market(ContractModel):
    buys: Metric
    sells: Metric
    resources: list[MarketResource] = Field(default_factory=list)


class Economy(ContractModel):
    villager_series: OrdersSeries
    house_series: OrdersSeries
    market: dict[int, Market] | None


class MilitaryUnit(ContractModel):
    player: int
    unit: str | None
    ordered_total: int
    ordered_per_building: int
    first_order_s: float
    evidence: Literal["reconstructed"]


class MilitaryTech(ContractModel):
    player: int
    t_s: float
    tech: str
    is_military: bool
    evidence: Literal["observed"]


class Military(ContractModel):
    units: list[MilitaryUnit]
    series: OrdersSeries
    techs: list[MilitaryTech]


class MinuteCommands(ContractModel):
    player: int
    minute: int
    commands: int
    evidence: Literal["observed"]


class ActionCount(ContractModel):
    player: int
    action: str
    n: int
    evidence: Literal["observed"]


class Activity(ContractModel):
    per_minute: list[MinuteCommands]
    commands_per_min: dict[int, Metric]
    by_type: list[ActionCount]


class Limitation(ContractModel):
    code: str
    text: str


class IdleSensitivity(ContractModel):
    player: int
    age: Age
    batch_exponent: float = Field(ge=0.8, le=0.8)
    idle_s: float
    idle_inner_s: float | None
    idle_tail_s: float | None
    n_tcs: int | None
    n_tcs_identified: int | None
    multi_target_orders: int | None
    unknown_tc_orders: int | None
    queue_resync_phantom_s: float | None
    speed: float | None
    evidence: Literal["estimated"]
    algorithm_version: int = 1

    @model_validator(mode="before")
    @classmethod
    def legacy_count(cls, row):
        if isinstance(row, dict) and type(version := row.get("algorithm_version", 1)) is int and version < 4:
            return {"n_tcs_identified": None, **row}
        return row


class Technical(ContractModel):
    parser: str
    header_parser: str
    refdata: str
    result_schema: int
    engine: str
    idle_sensitivity: list[IdleSensitivity]


class AnalysisFields(ContractModel):
    completeness: Completeness
    header: Header
    compatibility: Compatibility
    players: list[Player]
    age_ups: list[AgeUp]
    age_ups_status: Literal["available", "none_detected"]
    age_ups_note: str | None
    production: list[Production]
    idle_tc: list[IdleTC]
    warnings: list[str]
    result: Result
    comparison: list[Comparison]
    economy: Economy
    military: Military
    build_order_totals: dict[int, int]
    timeline: list[TimelineEvent]
    activity: Activity
    limitations: list[Limitation]
    technical: Technical


class StoredAnalysis(AnalysisFields):
    contract_version: Literal["3"] = STORED_FORMAT_VERSION


InvestmentKind = Literal["unit", "building", "tech"]
InvestmentAge = Age | Literal["undetermined"]
InvestmentReason = Literal["unsupported_build", "not_imported", "invalid", "no_build", "incomplete",
                           "header_unvalidated", "no_orders"]


class Resources(ContractModel):
    food: int
    wood: int
    gold: int
    stone: int


class InvestmentPoint(Resources):
    t_s: float


class InvestmentView(ContractModel):
    total: Resources
    by_age: dict[InvestmentAge, Resources]
    by_category: dict[str, Resources]
    by_age_category: dict[InvestmentAge, dict[str, Resources]]
    timeline: list[InvestmentPoint]
    timeline_by_category: dict[str, list[InvestmentPoint]]


class InvestmentViews(ContractModel):
    principal: InvestmentView
    amount_per_building: InvestmentView
    raw_orders: InvestmentView


class InvestmentOrderCounts(ContractModel):
    raw: int
    deduplicated: int
    repeated_tech: int
    repeated_building: int
    multi_building_unit_orders: int


class InvestmentKindCoverage(ContractModel):
    orders: int
    valued: int
    excluded: dict[str, int]


class InvestmentUnknownId(ContractModel):
    kind: InvestmentKind
    id: int | None


class InvestmentCoverage(ContractModel):
    by_kind: dict[InvestmentKind, InvestmentKindCoverage]
    ratio: float | None
    partial: bool
    unknown_ids: list[InvestmentUnknownId]
    not_listed_valued: int


class InvestmentParticipant(ContractModel):
    player: int
    civ: str | None
    orders: InvestmentOrderCounts
    coverage: InvestmentCoverage
    views: InvestmentViews | None


class InvestmentProvenance(ContractModel):
    algorithm_version: int
    catalog_id: str | None
    modifiers_applied: Literal[False]
    principal_scenario: str
    alternative_scenario: str
    amount_rule_evidence: str
    classification_version: int
    notes: list[str]


class Investment(ContractModel):
    status: Literal["ready", "no_catalog", "unavailable"]
    reason: InvestmentReason | None
    measure: Literal["nominal_base_ordered"]
    evidence: Literal["estimated"]
    label: Literal["Nominal Investment — Estimated"]
    provenance: InvestmentProvenance | None
    participants: list[InvestmentParticipant]


StrategyStatus = Literal["classified", "mixed", "ambiguous", "insufficient_signals", "unsupported"]
StrategyScalar = str | int | float | bool | None


class StrategyLabel(TypedDict):
    id: str
    rule_id: str
    unit_id: NotRequired[int]
    unit_name: NotRequired[str | None]


class StrategyRead(ContractModel):
    status: StrategyStatus
    labels: list[StrategyLabel]


class StrategyWindow(ContractModel):
    from_s: float
    to_s: float


class StrategyEvidence(ContractModel):
    rule_id: str
    signal: str
    value: StrategyScalar
    threshold: StrategyScalar
    t_s: float | None
    supports: Literal["for", "against"]
    evidence: Evidence


class StrategyLevel(StrategyRead):
    window: StrategyWindow | None
    evidence: list[StrategyEvidence]
    execution: Literal["not_evaluated"]


class StrategyParticipant(ContractModel):
    player: int
    civ: str | None
    opening: StrategyLevel
    transition: StrategyLevel
    plan: StrategyLevel
    signals: dict[str, StrategyScalar]


class StrategyContext(ContractModel):
    map_name: str | None
    map_class: Literal["land_open", "land_closed", "hybrid", "water", "unknown"]
    game_type: Literal["1v1", "team"]


class Strategy(ContractModel):
    experimental: Literal[True]
    algorithm_version: int
    rules_version: int
    catalog_id: str | None
    thresholds: dict[str, int | float]
    context: StrategyContext
    participants: list[StrategyParticipant]
    limits: list[str]


class ReviewStrategy(ContractModel):
    player: int
    experimental: Literal[True]
    opening: StrategyRead
    transition: StrategyRead
    plan: StrategyRead


class ReviewFinding(ContractModel):
    id: str
    type: Literal["fact", "estimate", "difference", "hypothesis", "recommendation"]
    priority: int
    players: list[int]
    params: dict[str, JsonValue]
    evidence: Evidence
    verdict: Literal["strength", "improvement", "context"]
    theme: Literal["timing", "upgrades", "economy", "military", "matchup", "civ", "coherence"]
    section: str | None
    t_s: float | None
    sources: list[Literal["i1", "s1", "metrics", "catalog"]]


class ReviewCheck(ContractModel):
    id: str
    verdict: Literal["strength", "improvement", "context"]
    status: Literal["flagged", "clear", "no_opportunity", "insufficient"]


class ReviewMatchup(ContractModel):
    prior_units: int
    opposing_line: str
    status: Literal["already_ordered", "composition", "answered", "late", "not_ordered", "too_short", "unknown"]
    threat_s: float
    ready_s: float | None
    response_s: float | None
    age_basis: Literal["observed", "estimated"] | None


class Review(ContractModel):
    review_algorithm_version: int
    review_rules_version: int
    thresholds: dict[str, int | float]
    state: Literal["ready", "limited", "insufficient"]
    strategy: list[ReviewStrategy]
    findings: list[ReviewFinding]
    checks: list[ReviewCheck]
    matchups: list[ReviewMatchup]
    strengths: list[int]
    improvements: list[int]
    strategic: list[int]
    coherence: list[int] = Field(default_factory=list)
    practice: list[int]
    limits: list[str]


class ProgressionStep(ContractModel):
    position: int
    unit_id: int
    unit: str | None
    tech_id: int
    tech: str
    age: Age | None
    ordered_s: list[float]
    evidence: Literal["observed", "unknown"]


class ProgressionSegment(ContractModel):
    from_s: float
    to_s: float | None
    after_tech_id: int | None
    after_tech: str | None
    units_ordered: int


class ProgressionLine(ContractModel):
    root_unit_id: int
    name: str | None
    evidence: Literal["reconstructed"]
    units_ordered: int
    ordered_units: list[str]
    steps: list[ProgressionStep]
    segments: list[ProgressionSegment]
    variant_breakdown: Literal["not_estimated"]


class ProgressionParticipant(ContractModel):
    player: int
    civ: str | None
    status: Literal["ready", "unknown_civ"]
    lines: list[ProgressionLine]


class Progression(ContractModel):
    status: Literal["ready", "no_catalog", "unavailable"]
    reason: InvestmentReason | None
    algorithm_version: int
    catalog_id: str | None
    participants: list[ProgressionParticipant]


class MatchAnalysis(AnalysisFields):
    contract_version: Literal["10"]
    identity: Identity
    investment: Investment
    progression: Progression
    review: Review
    strategy: Strategy


class _InvestmentOrder(ContractModel):
    player: int
    t_ms: int = Field(ge=0)
    seq: int
    id: int | None


class UnitInvestmentOrder(_InvestmentOrder):
    kind: Literal["unit"]
    amount: int
    building_ids: list[int]


class TechInvestmentOrder(_InvestmentOrder):
    kind: Literal["tech"]


class BuildingInvestmentOrder(_InvestmentOrder):
    kind: Literal["building"]
    x: int | float | None
    y: int | float | None


InvestmentOrder = Annotated[
    UnitInvestmentOrder | TechInvestmentOrder | BuildingInvestmentOrder, Field(discriminator="kind")
]
INVESTMENT_ORDER = TypeAdapter[InvestmentOrder](InvestmentOrder)


class Participant(ContractModel):
    number: int
    profile_id: str | None = Field(default=None, pattern=PROFILE_PATTERN, repr=False)
    name: str | None = Field(default=None, repr=False)


class ChildAnalysis(ContractModel):
    analysis: StoredAnalysis
    build_order: list[BuildEvent]
    participants: list[Participant]
    investment_orders: list[InvestmentOrder]
    game_identifier: str | None = Field(default=None, pattern=ID_PATTERN, repr=False)

    @model_validator(mode="after")
    def check_rows(self) -> Self:
        numbers = {player.number for player in self.analysis.players}
        participants = {entry.number for entry in self.participants}
        totals = Counter(row.player for row in self.build_order)
        if (len(participants) != len(self.participants) or not participants <= numbers
                or any(player.name is not None for player in self.analysis.players)
                or not totals.keys() <= numbers or totals != self.analysis.build_order_totals):
            raise ValueError("La salida contiene participantes o totales de build order incoherentes.")
        if self.investment_orders and (self.analysis.completeness.state != "complete"
                                       or not self.analysis.header.header_validated
                                       or any(row.player not in participants for row in self.investment_orders)):
            raise ValueError("La salida contiene órdenes de inversión incoherentes con la partida.")
        return self


class PackedAnalysis(ContractModel):
    compressed: str = Field(repr=False)


class Unreadable(ContractModel):
    state: Literal["unreadable"] = "unreadable"
    reasons: list[Reason]
