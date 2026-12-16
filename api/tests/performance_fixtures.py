"""Genera escenarios longitudinales sintéticos con el agregador de producción."""

import json
import sys
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

from rtslab.analysis.player_performance import Filters, Game, OpeningBasis, Result, ReviewSignals, Verdict, aggregate
from rtslab.analysis.review_rules import CheckStatus


def synthetic_games() -> list[Game]:
    games: list[Game] = []
    day = date(2026, 7, 1)

    def append(civ: str, opponent: str, opening: str, wins: int, losses: int,
               *, build: str = "188329", person: str = "first", mode: str = "ranked_1v1") -> None:
        for i in range(wins + losses):
            n = len(games)
            result: Result = "unknown" if mode == "ranked_team" else "win" if i < wins else "loss"
            basis: OpeningBasis = "estimated_arrival" if n % 4 == 0 else "observed_arrival"
            flag: tuple[str, Verdict] = ("finding.villager_production_gap", "improvement")
            steady: tuple[str, Verdict] = ("finding.villager_production_steady", "strength")
            checks: tuple[tuple[str, Verdict, CheckStatus], ...] = (
                (*flag, "flagged" if n % 3 == 0 else "insufficient" if n % 5 == 1 else "clear"),
                (*steady, "flagged" if n % 3 == 1 else "clear"),
                ("finding.counter_late", "improvement", "no_opportunity"),
            )
            flags = frozenset((id_, verdict) for id_, verdict, state in checks if state == "flagged")
            games.append(Game(
                key=f"fixture-{n:02d}", person=person, played_at=(day + timedelta(days=n * 2)).isoformat(),
                mode=mode, map="Arena" if n % 4 == 0 else "Arabia", build=build, civ=civ,
                opponent_civ=opponent if mode == "ranked_1v1" else None, rating=1100 + n * 3,
                result=result, review=ReviewSignals((opening,), basis, flags=flags, reviewed=True, checks=checks),
            ))

    append("Britons", "Franks", "opening.archers", 9, 1)
    append("Franks", "Britons", "opening.scouts", 4, 16)
    append("Mayans", "Franks", "opening.eagles", 3, 5)
    append("Portuguese", "Britons", "opening.fast_castle", 3, 1)
    append("Britons", "Franks", "opening.archers", 3, 2, build="188328")
    append("Franks", "Britons", "opening.scouts", 1, 4, build="188328")
    append("Franks", "Britons", "opening.scouts", 0, 4, mode="ranked_team")
    append("Mayans", "Britons", "opening.eagles", 2, 1, person="second")
    games.extend([Game("unidentified", None), Game("unknown-build", "first", mode="ranked_1v1")])
    return games


def fixture_reports() -> dict:
    games = synthetic_games()
    scenarios = [
        Filters(),
        Filters("p1", "ranked_1v1", "all"),
        Filters("p1", "ranked_1v1", "all", "Arena"),
        Filters("p1", "ranked_1v1", "all", "all"),
        Filters("p1", "ranked_1v1", "188328"),
        Filters("p1", "ranked_1v1", "unknown"),
        Filters("p1", "ranked_team"),
        Filters("p1", "all"),
        Filters("p2"),
    ]
    reports = {
        urlencode(sorted((key, value) for key, value in asdict(filters).items() if value is not None)):
        asdict(aggregate(games, filters))
        for filters in scenarios
    }
    return {"reports": reports, "empty": asdict(aggregate([]))}


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(fixture_reports(), ensure_ascii=False, sort_keys=True,
                                          separators=(",", ":")) + "\n", encoding="utf8")
