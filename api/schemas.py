import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

API_VERSION = "1"
CONTRACT_VERSION = "1"
ID_PATTERN = r"^[0-9a-f]{32}$"
Evidence = Literal["observed", "reconstructed", "estimated", "unknown"]
Age = Literal["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"]
State = Literal["complete", "awaiting_end", "end_unverified"]
Status = Literal["queued", "running", "done", "failed"]
ErrorCode = Literal["empty_file", "bad_extension", "too_large", "invalid_header", "header_too_large",
                    "unreadable_recording", "analysis_timeout", "analysis_memory", "analysis_failed",
                    "not_found", "bad_request"]
Reason = Literal["header", "meta", "body", "inconsistent_header"]
Value = int | float | str | None


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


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


class AgeUp(ContractModel):
    player: int
    age: Age
    order_s: Metric
    arrival_s: Metric
    effective_start_s: Metric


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
    comparable: bool
    issues: list[str]


class BuildEvent(ContractModel):
    player: int
    t_s: Metric
    kind: Literal["build", "research", "train"]
    what: Metric
    evidence: Evidence


class MatchAnalysis(ContractModel):
    contract_version: Literal["1"] = CONTRACT_VERSION
    completeness: Completeness
    header: Header
    compatibility: Compatibility
    players: list[Player]
    age_ups: list[AgeUp]
    age_ups_status: Literal["available", "none_detected"]
    age_ups_note: str | None
    production: list[Production]
    idle_tc: list[IdleTC]
    build_order: list[BuildEvent]
    build_order_truncated: bool
    warnings: list[str]


class Unreadable(ContractModel):
    state: Literal["unreadable"] = "unreadable"
    reasons: list[Reason]
