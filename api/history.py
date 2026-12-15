from typing import Literal

from .schemas import ContractModel, Metric, StoredAnalysis, metric

HistoryResult = Literal["win", "loss", "unknown"]


class HistoryFile(ContractModel):
    match_id: str
    player: int | None
    analysis: Literal["current", "outdated"]
    imported_at: str


class HistoryGame(ContractModel):
    played_at: str | None
    played_at_source: Literal["file_name"] | None
    map: Metric
    mode: Metric
    duration_s: Metric
    build: Metric
    me: int | None
    my_civ: Metric
    opponent_civs: list[Metric] | None
    rating: Metric
    result: HistoryResult
    result_evidence: Literal["reconstructed", "unknown"]
    files: list[HistoryFile]


class HistoryPage(ContractModel):
    total: int
    wins: int
    losses: int
    unknown: int
    offset: int
    limit: int
    games: list[HistoryGame]


class HistoryPlayer(ContractModel):
    civ: Metric
    rating: Metric


class HistorySummary(ContractModel):
    map: Metric
    mode: Metric
    duration_s: Metric
    build: Metric
    players: dict[int, HistoryPlayer]
    duel: bool
    winner: int | None

    @classmethod
    def from_analysis(cls, analysis: StoredAnalysis) -> "HistorySummary":
        header = analysis.header
        return cls(map=header.map, mode=header.mode, duration_s=header.duration_s, build=header.game_build,
                   players={p.number: HistoryPlayer(civ=p.civ, rating=p.rating) for p in analysis.players},
                   duel=header.duel_confirmed,
                   winner=analysis.result.winner if analysis.result.state == "determined" else None)

    @classmethod
    def empty(cls) -> "HistorySummary":
        return cls(map=metric(None), mode=metric(None), duration_s=metric(None), build=metric(None),
                   players={}, duel=False, winner=None)

    def outcome(self, me: int | None) -> HistoryResult:
        if me not in self.players or not self.duel or self.winner not in self.players:
            return "unknown"
        return "win" if me == self.winner else "loss"
