"""Agregaciones descriptivas del historial, independientes del almacén y de la API."""

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from math import sqrt
from typing import Literal

from .review import REVIEW_ALGORITHM_VERSION
from .review_rules import REVIEW_RULES_VERSION, CheckStatus, CheckVerdict, Verdict as ReviewVerdict
from .strategy import ALGORITHM_VERSION as STRATEGY_ALGORITHM_VERSION
from .strategy_rules import RULES_VERSION as STRATEGY_RULES_VERSION

ALGORITHM_VERSION = 2
MIN_EXPLORATORY = 5
MIN_CONSISTENT = 10
GAP = 0.15
WILSON_Z = 1.959964
MIN_FLAGGED = 3
MIN_FLAG_SHARE = 0.15
RECENT_REVIEWS = 20
MIN_TREND_REVIEWS = 10
WEEKLY_MAX_DAYS = 120
KNOWN_MODES = ("ranked_1v1", "ranked_team")

Result = Literal["win", "loss", "unknown"]
OpeningBasis = Literal["observed_arrival", "estimated_arrival", "unknown"]
Verdict = ReviewVerdict
Dimension = Literal["civ", "opening", "map", "opponent"]
ObservationKind = Literal["strength", "difficulty", "underused"]
Confidence = Literal["consistent", "exploratory"]
Warning = Literal["mixed_patches", "mixed_modes", "small_sample", "outdated_analyses",
                  "ratings_hidden_mixed_modes"]


@dataclass(frozen=True)
class ReviewSignals:
    openings: tuple[str, ...] = ()
    opening_basis: OpeningBasis = "unknown"
    flags: frozenset[tuple[str, Verdict]] = frozenset()
    reviewed: bool = False
    outdated: bool = False
    checks: tuple[tuple[str, CheckVerdict, CheckStatus], ...] = ()


@dataclass(frozen=True)
class Game:
    key: str
    person: str | None
    name: str | None = None
    played_at: str | None = None
    mode: str | None = None
    map: str | None = None
    build: str | None = None
    civ: str | None = None
    opponent_civ: str | None = None
    rating: int | float | None = None
    result: Result = "unknown"
    review: ReviewSignals = field(default_factory=ReviewSignals)

    @property
    def day(self) -> date | None:
        if self.played_at is None:
            return None
        try:
            return date.fromisoformat(self.played_at[:10])
        except ValueError:
            return None


@dataclass(frozen=True)
class Filters:
    player: str | None = None
    mode: str | None = None
    build: str | None = None
    map: str | None = None


@dataclass(frozen=True)
class Stat:
    games: int
    wins: int
    losses: int
    unknown: int
    win_rate: float | None
    low: float | None
    high: float | None


@dataclass(frozen=True)
class Group:
    key: str
    stat: Stat


@dataclass(frozen=True)
class Civilization(Group):
    pick_rate: float
    openings: list[Group]
    maps: list[Group]
    opponents: list[Group]
    builds: list[Group]


@dataclass(frozen=True)
class CivOpening(Group):
    civ: str


@dataclass(frozen=True)
class Timeline:
    period: Literal["week", "month"]
    points: list[Group]


@dataclass(frozen=True)
class Rating:
    played_at: str
    rating: int | float


@dataclass(frozen=True)
class Observation(Group):
    kind: ObservationKind
    confidence: Confidence
    dimension: Dimension
    rest_wins: int
    rest_losses: int
    rest_rate: float


@dataclass(frozen=True)
class Habit:
    finding_id: str
    verdict: Verdict
    flagged: int
    evaluable: int
    insufficient: int
    share: float
    recent_flagged: int | None
    recent_evaluable: int | None
    earlier_flagged: int | None
    earlier_evaluable: int | None


@dataclass(frozen=True)
class RuleCoverage:
    id: str
    verdict: Verdict
    evaluable: int
    flagged: int
    insufficient: int
    no_opportunity: int


@dataclass(frozen=True)
class Coverage:
    library_games: int
    unidentified: int
    other_players: int
    filtered_out: int
    games: int
    decided: int
    unknown_result: int
    with_civ: int
    opening_observed: int
    opening_estimated: int
    opening_unknown: int
    outdated_analysis: int
    reviewed: int
    dated: int
    rated: int


@dataclass(frozen=True)
class PerformancePlayer:
    key: str
    name: str | None
    games: int


@dataclass(frozen=True)
class Options:
    players: list[PerformancePlayer]
    modes: list[str]
    builds: list[str]
    maps: list[str]


@dataclass(frozen=True)
class Thresholds:
    min_exploratory: int
    min_consistent: int
    gap: float


@dataclass(frozen=True)
class Versions:
    algorithm: int
    strategy_algorithm: int
    strategy_rules: int
    review_algorithm: int
    review_rules: int


@dataclass(frozen=True)
class PerformanceReport:
    filters: Filters
    options: Options
    overall: Stat
    civs: list[Civilization]
    openings: list[Group]
    maps: list[Group]
    opponents: list[Group]
    civ_openings: list[CivOpening]
    builds: list[Group]
    modes: list[Group]
    timeline: Timeline
    ratings: list[Rating]
    observations: list[Observation]
    groups_examined: int
    habits: list[Habit]
    rules: list[RuleCoverage]
    coverage: Coverage
    warnings: list[Warning]
    thresholds: Thresholds
    versions: Versions


def stat(wins: int, losses: int, unknown: int = 0) -> Stat:
    decided = wins + losses
    if not decided:
        return Stat(unknown, wins, losses, unknown, None, None, None)
    rate = wins / decided
    correction = WILSON_Z ** 2 / decided
    center = (rate + correction / 2) / (1 + correction)
    radius = WILSON_Z * sqrt((rate * (1 - rate) + correction / 4) / decided) / (1 + correction)
    return Stat(decided + unknown, wins, losses, unknown, rate,
                0 if wins == 0 else center - radius, 1 if losses == 0 else center + radius)


def _results(games: Iterable[Game]) -> Stat:
    counts = Counter(game.result for game in games)
    return stat(counts["win"], counts["loss"], counts["unknown"])


def _group(games: Iterable[Game], keys: Callable[[Game], Iterable[str | None]]) -> dict[str, list[Game]]:
    groups: dict[str, list[Game]] = defaultdict(list)
    for game in games:
        for key in dict.fromkeys(keys(game)):
            if key is not None:
                groups[key].append(game)
    return groups


def _rows(groups: dict[str, list[Game]]) -> list[Group]:
    return [Group(key, _results(games)) for key, games in sorted(groups.items())]


def _by_opening(games: Iterable[Game]) -> dict[str, list[Game]]:
    return _group(games, lambda game: game.review.openings)


def _build_key(build: str) -> tuple[int, str]:
    return (int(build) if build.isascii() and build.isdecimal() else -1, build)


def _mode(game: Game) -> str:
    return game.mode if game.mode in KNOWN_MODES else "unknown"


def _matches(value: str | None, selected: str | None) -> bool:
    return selected == "all" or (value or "unknown") == selected


def _timeline(dated: list[tuple[date, Game]]) -> Timeline:
    weekly = not dated or (max(day for day, _ in dated) - min(day for day, _ in dated)).days <= WEEKLY_MAX_DAYS
    groups: dict[str, list[Game]] = defaultdict(list)
    for day, game in dated:
        iso = day.isocalendar()
        period = f"{iso.year}-W{iso.week:02d}" if weekly else f"{day.year}-{day.month:02d}"
        groups[period].append(game)
    return Timeline("week" if weekly else "month", _rows(groups))


def _observations(
    games: list[Game], dimensions: dict[Dimension, dict[str, list[Game]]], pick_rates: dict[str, float],
) -> tuple[list[Observation], int]:
    observations = []
    examined = 0
    for dimension, groups in dimensions.items():
        known_ids = {game.key for items in groups.values() for game in items}
        known = _results(game for game in games if game.key in known_ids)
        for key, items in sorted(groups.items()):
            group = _results(items)
            n = group.wins + group.losses
            rest_wins, rest_losses = known.wins - group.wins, known.losses - group.losses
            rest_n = rest_wins + rest_losses
            if min(n, rest_n) < MIN_EXPLORATORY or group.low is None or group.high is None:
                continue
            examined += 1
            rest_rate = rest_wins / rest_n
            confidence: Confidence = "exploratory"
            kind: ObservationKind
            if min(n, rest_n) >= MIN_CONSISTENT and (group.low > rest_rate or group.high < rest_rate):
                confidence = "consistent"
                kind = "strength" if group.low > rest_rate else "difficulty"
            else:
                gap = (group.wins * rest_n - rest_wins * n) / (n * rest_n)
                if abs(gap) < GAP:
                    continue
                kind = "strength" if gap > 0 else "difficulty"
            if dimension == "civ" and kind == "strength" and pick_rates[key] < 1 / len(pick_rates):
                kind = "underused"
            observations.append(Observation(key, group, kind, confidence, dimension,
                                            rest_wins, rest_losses, rest_rate))
    order = {"strength": 0, "difficulty": 1, "underused": 2}
    observations.sort(key=lambda item: (order[item.kind], item.confidence, -item.stat.games, item.dimension, item.key))
    return observations, examined


def _rule_history(reviewed: list[Game]) -> tuple[list[RuleCoverage], list[Habit]]:
    groups: dict[tuple[str, CheckVerdict], list[tuple[Game, CheckStatus]]] = defaultdict(list)
    for game in reviewed:
        for id_, verdict, status in game.review.checks:
            groups[id_, verdict].append((game, status))
    rules, habits = [], []
    for (id_, verdict), rows in sorted(groups.items()):
        # Un momento de revisión (contexto) no es un hábito ni una fortaleza, y el contrato de rendimiento no lo admite.
        if verdict == "context":
            continue
        counts = Counter(status for _, status in rows)
        flagged = counts["flagged"]
        evaluable = flagged + counts["clear"]
        insufficient = counts["insufficient"]
        rules.append(RuleCoverage(id_, verdict, evaluable, flagged, insufficient, counts["no_opportunity"]))
        if evaluable < MIN_EXPLORATORY or flagged < MIN_FLAGGED or flagged / evaluable < MIN_FLAG_SHARE:
            continue
        dated = sorted(((game, status) for game, status in rows
                        if status in ("flagged", "clear") and game.day is not None),
                       key=lambda row: (row[0].played_at or "", row[0].key), reverse=True)
        recent, earlier = dated[:RECENT_REVIEWS], dated[RECENT_REVIEWS:]
        comparable = min(len(recent), len(earlier)) >= MIN_TREND_REVIEWS
        habits.append(Habit(id_, verdict, flagged, evaluable, insufficient, flagged / evaluable,
                            sum(status == "flagged" for _, status in recent) if comparable else None,
                            len(recent) if comparable else None,
                            sum(status == "flagged" for _, status in earlier) if comparable else None,
                            len(earlier) if comparable else None))
    habits.sort(key=lambda item: (item.verdict, -item.flagged, item.finding_id))
    return rules, habits


def aggregate(games: list[Game], filters: Filters = Filters(), *, profile: str | None = None,
              review_game: Callable[[Game], ReviewSignals] | None = None) -> PerformanceReport:
    people = _group(games, lambda game: (game.person,))
    ordered_people = sorted(people, key=lambda person: (-len(people[person]), person))
    player_keys = {person: f"p{i}" for i, person in enumerate(ordered_people, 1)}
    names = {
        person: next((game.name for game in sorted(people[person],
                     key=lambda game: (game.played_at or "", game.key), reverse=True) if game.name), None)
        for person in ordered_people
    }
    players = [PerformancePlayer(player_keys[person], names[person], len(people[person])) for person in ordered_people]
    default_person = profile if profile in people else next(iter(ordered_people), None)
    default_player = player_keys.get(default_person) if default_person is not None else None
    player = filters.player if filters.player is not None else default_player
    selected_person = next((person for person in ordered_people if player_keys[person] == player), None)
    player_games = people[selected_person] if selected_person is not None else []

    mode_counts = Counter(map(_mode, player_games))
    known_modes = sorted(key for key in mode_counts if key != "unknown")
    mode = filters.mode if filters.mode is not None else max(known_modes, key=mode_counts.__getitem__, default="unknown")
    mode_games = [game for game in player_games if _matches(_mode(game), mode)]
    known_builds = sorted({game.build for game in mode_games if game.build is not None}, key=_build_key, reverse=True)
    build = filters.build if filters.build is not None else next(iter(known_builds), "unknown")
    build_games = [game for game in mode_games if _matches(game.build, build)]
    maps = sorted({game.map or "unknown" for game in build_games})
    map_filter = filters.map if filters.map is not None else "all"
    filtered = [game for game in build_games if _matches(game.map, map_filter)]
    if review_game is not None:
        filtered = [replace(game, review=review_game(game)) for game in filtered]

    overall = _results(filtered)
    civ_groups = _group(filtered, lambda game: (game.civ,))
    opening_groups = _by_opening(filtered)
    map_groups = _group(filtered, lambda game: (game.map,))
    opponent_groups = _group(filtered, lambda game: (game.opponent_civ,))
    dimensions: dict[Dimension, dict[str, list[Game]]] = {
        "civ": civ_groups, "opening": opening_groups, "map": map_groups, "opponent": opponent_groups,
    }
    with_civ = sum(map(len, civ_groups.values()))
    civs = [
        Civilization(key, _results(items), len(items) / with_civ, _rows(_by_opening(items)),
                     _rows(_group(items, lambda game: (game.map,))),
                     _rows(_group(items, lambda game: (game.opponent_civ,))),
                     _rows(_group(items, lambda game: (game.build or "unknown",))))
        for key, items in sorted(civ_groups.items())
    ]
    civ_openings = [CivOpening(row.key, row.stat, civ.key) for civ in civs for row in civ.openings]
    observations, examined = _observations(filtered, dimensions, {civ.key: civ.pick_rate for civ in civs})
    builds = _rows(_group((game for game in mode_games if _matches(game.map, map_filter)),
                          lambda game: (game.build or "unknown",)))
    modes = _rows(_group((game for game in player_games
                         if _matches(game.build, build) and _matches(game.map, map_filter)),
                         lambda game: (_mode(game),)))

    dated = [(day, game) for game in filtered if (day := game.day) is not None]
    rated = sorted((Rating(game.played_at, game.rating) for _, game in dated
                    if game.played_at is not None and game.rating is not None), key=lambda item: item.played_at)
    reviewed = [game for game in filtered if game.review.reviewed]
    rules, habits = _rule_history(reviewed)
    bases = Counter(game.review.opening_basis for game in filtered)
    coverage = Coverage(
        len(games), len(games) - sum(map(len, people.values())), sum(map(len, people.values())) - len(player_games),
        len(player_games) - len(filtered), len(filtered), overall.wins + overall.losses, overall.unknown, with_civ,
        bases["observed_arrival"], bases["estimated_arrival"], bases["unknown"],
        sum(game.review.outdated for game in filtered), len(reviewed), len(dated),
        sum(game.rating is not None for game in filtered),
    )
    warnings: list[Warning] = []
    mixed_modes = len({_mode(game) for game in filtered}) > 1
    if build == "all" and len({game.build for game in filtered if game.build is not None}) > 1:
        warnings.append("mixed_patches")
    if mixed_modes:
        warnings.append("mixed_modes")
    if coverage.decided < MIN_CONSISTENT:
        warnings.append("small_sample")
    if coverage.outdated_analysis:
        warnings.append("outdated_analyses")
    if mixed_modes:
        warnings.append("ratings_hidden_mixed_modes")

    options = Options(players, sorted(mode_counts),
                      known_builds + (["unknown"] if any(game.build is None for game in mode_games) else []), maps)
    return PerformanceReport(
        Filters(player, mode, build, map_filter), options, overall, civs, _rows(opening_groups),
        _rows(map_groups), _rows(opponent_groups), civ_openings, builds, modes, _timeline(dated),
        [] if mixed_modes else rated, observations, examined, habits, rules, coverage, warnings,
        Thresholds(MIN_EXPLORATORY, MIN_CONSISTENT, GAP),
        Versions(ALGORITHM_VERSION, STRATEGY_ALGORITHM_VERSION, STRATEGY_RULES_VERSION,
                 REVIEW_ALGORITHM_VERSION, REVIEW_RULES_VERSION),
    )
