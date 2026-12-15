from typing import Generic, Literal, Self, TypeVar

from pydantic import model_validator

from .schemas import ContractModel, Evidence

Engine = Literal["spatial", "tactical", "production"]
Start = Literal["town_center", "nomad"]
Failure = Literal["engine_timeout", "engine_memory", "engine_output", "engine_error"]
Unsupported = Literal["incomplete_match", "not_duel", "base_unknown", "command_stream_unavailable", "map_unavailable"]
Reason = Failure | Unsupported | Literal["reupload_required", "engines_disabled", "catalog_changed"]
ResultStatus = Literal["ok", "unsupported", "failed"]
CapabilityState = Literal["enabled", "experimental", "gated"]
SharedLimitation = Literal[
    "catalog_unavailable", "effective_range_unknown", "initial_resources_only", "terrain_unavailable",
    "town_centers_unavailable", "constructions_unavailable", "ordered_destinations_only",
    "entity_labels_reconstructed", "heuristic_association", "initial_objects_unavailable",
    "initial_objects_unverified_save", "queue_commands_unavailable", "queue_action_count_mismatch",
    "queue_layout_mismatch", "production_modifiers_verified_on_other_build", "retrospective_bounds",
]
Limitation = SharedLimitation | Literal["windows_are_hypotheses"]
Point = tuple[float, float]


class EvidenceRow(ContractModel):
    evidence: Evidence


class EngineOrder(EvidenceRow):
    seq: int
    t_ms: int


class MapTerrain(EvidenceRow):
    dimension: int
    terrain: list[int]
    elevation: list[int]


class MapTownCenter(EvidenceRow):
    player: int
    point: Point


class MapConstruction(EngineOrder):
    player: int
    building_id: int | None
    point: Point | None
    end: Point | None


class NominalRange(EvidenceRow):
    range: float
    min_range: float


class MapFortification(EngineOrder):
    player: int
    building_id: int
    point: Point | None
    repeat_seqs: list[int]
    nominal: NominalRange | None
    effective_range: None = None


class MapResource(EvidenceRow):
    type: Literal["gold", "stone", "berries", "wood", "herdable", "huntable", "fish", "relic"]
    point: Point
    side: Literal["a", "b", "neutral"] | None
    side_evidence: Literal["estimated", "unknown"]


class MapData(ContractModel):
    terrain: MapTerrain | None = None
    town_centers: list[MapTownCenter] | None = None
    constructions: list[MapConstruction] | None = None
    fortifications: list[MapFortification] | None = None
    initial_resources: list[MapResource] | None = None


TacticalTargetClass = Literal["enemy_building", "enemy_villager", "enemy_military", "enemy_unknown",
                              "own", "gaia", "unknown"]
TacticalSignal = Literal["hostile_target", "near_enemy_building", "near_enemy_economy", "in_enemy_zone"]
TacticalZone = Literal["home", "intermediate", "forward", "unknown"]


class TacticalNearBuilding(ContractModel):
    seq: int | None
    initial_town_center: bool
    building_id: int | None
    distance_tiles: float
    evidence: Literal["estimated"]


class TacticalDestination(EngineOrder):
    player: int
    action: Literal["MOVE", "ORDER", "PATROL", "DE_ATTACK_MOVE", "ATTACK_GROUND"]
    point: Point | None
    group: str
    target_id: int | None
    target_class: TacticalTargetClass | None
    signals: list[TacticalSignal]
    near_building: TacticalNearBuilding | None
    targets_initial_town_center: bool | None


class TacticalTarget(ContractModel):
    id: int
    target_class: TacticalTargetClass


class TacticalContact(EngineOrder):
    id: str
    type: Literal["contact_candidate"]
    claim: Literal["order_pattern"]
    player: int
    start_ms: int
    end_ms: int
    point: Point
    order_seqs: list[int]
    targets: list[TacticalTarget]
    contradicting: list[Literal[
        "ordered_destinations_back_home", "all_selected_classes_unknown", "no_identified_hostile_target",
    ]]
    supporting: list[TacticalSignal]
    zone: TacticalZone | None


class TacticalWindow(EngineOrder):
    """Hipótesis de un episodio de proximidad y objetivo, la base de review/1.

    Su fuente es el reporte principal. hostile_target/1 aporta los episodios de contacto.
    """

    id: str
    type: Literal["early_aggression", "defensive_response", "counter_activity", "reinforcement", "target_shift",
                  "withdrawal", "multi_front"]
    claim: Literal["hypothesis"]
    validation: Literal["not_validated"]
    player: int
    start_ms: int
    end_ms: int
    point: Point
    zone: TacticalZone | None
    order_seqs: list[int]
    related_seqs: list[int]
    related_player: int | None
    supporting: list[str]
    contradicting: list[str]


class TacticalSuggestion(EngineOrder):
    id: str
    rank: int
    claim: Literal["review_suggestion"]
    point: Point
    players: list[int]
    from_ms: int
    to_ms: int
    order_seqs: list[int]
    reasons: list[Literal[
        "first_identified_target", "new_target_category", "resumed_after_pause", "target_area_shift",
        "group_joined", "approach_without_target", "rival_orders_nearby", "fortification_ordered",
        "production_change_nearby",
    ]]


class TacticalGroupMember(EvidenceRow):
    instance_id: int
    selection_class: Literal["military"] | None
    family_id: int | None
    family_evidence: Evidence


class TacticalGroup(EvidenceRow):
    id: str
    player: int
    first_seq: int
    first_ms: int
    last_seq: int
    last_ms: int
    members: list[TacticalGroupMember]
    last_members: list[int]


class TacticalData(ContractModel):
    destinations: list[TacticalDestination] | None = None
    contact: list[TacticalContact] | None = None
    review_suggestions: list[TacticalSuggestion] | None = None
    groups: list[TacticalGroup] | None = None
    windows: list[TacticalWindow] | None = None


class ProducerOrder(EngineOrder):
    kind: Literal["unit", "tech"]
    id: int | None
    ordered_id: int | None
    amount: int | None


class Producer(EvidenceRow):
    instance_id: int
    building_id: int | None
    player: int | None
    orders: list[ProducerOrder]


class ProductionCount(EvidenceRow):
    value: int | None


class OrderedCounts(ContractModel):
    ordered: ProductionCount
    ordered_max: ProductionCount


class OrderedPoint(ContractModel):
    t_ms: int | float
    villager: OrderedCounts
    military: OrderedCounts


class Reliability(ContractModel):
    horizon: Literal["0-10", "10-20", "20+"]
    unknown_orders: int
    unmatched_cancellations: int


class EstimatePoint(ContractModel):
    t_ms: int | float
    villager: ProductionCount
    military: ProductionCount
    reliability: Reliability


class LowerBoundCount(ProductionCount):
    guaranteed: Literal[False]


class LowerBoundPoint(ContractModel):
    t_ms: int | float
    units: LowerBoundCount
    villagers: LowerBoundCount


class CapacityPoint(ProductionCount):
    t_ms: int | float


SeriesPoint = TypeVar("SeriesPoint", OrderedPoint, EstimatePoint, LowerBoundPoint, CapacityPoint)


class ProductionSeries(ContractModel, Generic[SeriesPoint]):
    player: int
    points: list[SeriesPoint]


class UnitOrders(ContractModel):
    unit_id: int
    name: str | None = None
    group: Literal["villager", "military", "non_military"] | None
    ordered: ProductionCount
    cancelled: ProductionCount
    cancelled_ambiguous: ProductionCount
    removed_with_building: ProductionCount
    net_ordered: ProductionCount
    unqueued: ProductionCount


class ParticipantUnitOrders(ContractModel):
    player: int
    units: list[UnitOrders]
    cancel_commands: ProductionCount
    unmatched_cancellations: ProductionCount
    net_is_upper_bound: bool | None


class Cancellation(EngineOrder):
    player: int | None
    unit_id: int | None
    name: str | None = None
    status: Literal["matched", "ambiguous_slot", "no_pending_item"]
    order_seq: int | None
    match_evidence: Evidence
    multiple_unverified: bool = False
    slot_semantics: Literal["group", "unit"]


class UnitOrderSummary(ContractModel):
    participants: list[ParticipantUnitOrders]
    cancellations: list[Cancellation] | None


class UnitEstimate(ContractModel):
    player: int
    unit_id: int
    name: str | None = None
    estimated_produced: ProductionCount


class ProductionData(ContractModel):
    producers: list[Producer] | None = None
    ordered: list[ProductionSeries[OrderedPoint]] | None = None
    estimates: list[ProductionSeries[EstimatePoint]] | None = None
    lower_bounds: list[ProductionSeries[LowerBoundPoint]] | None = None
    population_capacity: list[ProductionSeries[CapacityPoint]] | None = None
    unit_orders: UnitOrderSummary | None = None
    unit_estimates: list[UnitEstimate] | None = None


class OrderRemoval(ContractModel):
    seq: int
    player: int
    unit_id: int
    t_ms: int
    amount: int
    removed: int


class StoredProductionData(ProductionData):
    cancel_slots: Literal["group", "unit"]
    order_removals: list[OrderRemoval] | None = None


Data = TypeVar("Data", MapData, TacticalData, ProductionData, StoredProductionData)
EngineData = MapData | TacticalData | StoredProductionData


class EngineRun(ContractModel, Generic[Data]):
    status: Literal["ok", "unsupported"]
    reason: Unsupported | None
    catalog_id: str | None
    start: Start | None
    limitations: list[Limitation]
    data: Data | None

    @model_validator(mode="after")
    def check_status(self) -> Self:
        if self.status == "ok":
            if self.data is None or self.reason is not None:
                raise ValueError("Un motor calculado requiere una proyección.")
        elif self.data is not None or self.reason is None:
            raise ValueError("Un motor no soportado requiere un motivo.")
        return self


EngineOutput = EngineRun[MapData] | EngineRun[TacticalData] | EngineRun[StoredProductionData]
ENGINE_OUTPUTS: dict[Engine, type[EngineOutput]] = {
    "spatial": EngineRun[MapData],
    "tactical": EngineRun[TacticalData],
    "production": EngineRun[StoredProductionData],
}


CapabilityId = Literal[
    "map.terrain", "map.town_centers", "map.constructions", "map.fortifications", "map.initial_resources",
    "tactical.destinations", "tactical.contact", "tactical.review_suggestions", "tactical.groups",
    "tactical.windows", "tactical.building_links",
    "production.producers", "production.ordered", "production.estimates", "production.lower_bounds",
    "production.population_capacity",
]


class EngineCapability(ContractModel):
    id: CapabilityId
    state: CapabilityState


EngineLabel = TypeVar("EngineLabel", bound=Engine)
ResponseLimitation = TypeVar("ResponseLimitation", bound=Limitation)


class EngineResponse(ContractModel, Generic[EngineLabel, Data, ResponseLimitation]):
    engine: EngineLabel
    engine_version: int
    configuration: str
    build: int | None
    save_version: float | None
    catalog_id: str | None
    status: ResultStatus | Literal["not_computed", "gated"]
    reason: Reason | None
    capabilities: list[EngineCapability]
    limitations: list[ResponseLimitation]
    data: Data


BuildingCategory = Literal[
    "town_center", "economic", "military", "fortification", "wall", "gate", "farm", "house", "other", "unknown",
]


class MapBuilding(ContractModel):
    building_id: int
    name: str | None
    category: BuildingCategory
    name_source: Literal["catalog", "objects", "refdata", "unknown"]


class MapResponse(EngineResponse[Literal["spatial"], MapData, SharedLimitation]):
    buildings: list[MapBuilding]


class TacticalResponse(EngineResponse[Literal["tactical"], TacticalData, Limitation]):
    pass


class ProductionResponse(EngineResponse[Literal["production"], ProductionData, SharedLimitation]):
    pass
