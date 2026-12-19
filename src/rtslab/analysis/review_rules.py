"""Política versionada del Coach competitivo."""

from typing import Literal, NamedTuple

from .strategy_rules import DEFAULT_THRESHOLDS as S1_THRESHOLDS

REVIEW_RULES_VERSION = 11
COHERENCE_IDS = tuple(f"finding.coherence_{name}" for name in ("opening", "transition", "economy", "pivot"))
DEFAULT_THRESHOLDS: dict[str, int | float] = {
    "coherence_follow_s": 300,
    "coherence_units_min": S1_THRESHOLDS["transition_unit_min"],
    "age_gap_min_s": 30,
    "feudal_military_share_gap_min": 0.20,
    "feudal_military_amount_gap_min": 200,
    "line_units_min": 6,
    "line_upgrade_age_min_s": 180,
    "idle_tc_high_s": 90,
    "idle_tc_gap_min_s": 45,
    "review_window_max_s": 600,
    "investment_gap_min": 200,
    "age_use_fast_s": 45,
    "age_use_slow_s": 120,
    "age_window_min_s": 60,
    "age_window_idle_min_s": 90,
    "upgrade_on_time_s": 90,
    "counter_threat_units_min": 6,
    "counter_response_late_s": 180,
    "upgrade_late_s": 300,
    "early_military_gap_s": 90,
    "idle_tc_low_s": 30,
}
MAX_FINDING_SIZE = 3

OPENING_FAMILIES = {
    "opening.fast_castle": "fast_castle",
    "opening.drush_fc": "fast_castle",
    "opening.drush": "drush",
    "opening.maa": "feudal_militia",
    "opening.militia_line": "feudal_militia",
    "opening.archers": "feudal_archers",
    "opening.scouts": "feudal_scouts",
    "opening.skirms_spears": "feudal_trash",
    "opening.trush": "feudal_towers",
    "opening.champi": "champi",
    "opening.eagles": "eagles",
}


class Rule(NamedTuple):
    id: str
    type: str
    evidence: str | None
    sources: tuple[str, ...]
    section: str | None
    theme: str
    verdict: str = "context"
    strategic: bool = False
    review_window: Literal["known_window", "later_click"] | None = None
    practice_habit: str | None = None


RULES = {rule.id: rule for rule in (
    *(Rule(key, "hypothesis", "estimated", ("s1", "catalog", "metrics"), "strategy", "coherence")
      for key in COHERENCE_IDS),
    Rule("finding.strategy_read", "hypothesis", "estimated", ("s1",), "strategy", "timing"),
    Rule("finding.age_timing", "fact", "observed", ("metrics",), "strategy", "timing"),
    Rule("finding.age_followthrough", "fact", "observed", ("metrics", "catalog"), "strategy", "timing",
         practice_habit="queue_age_action"),
    Rule("finding.age_window", "difference", "observed", ("metrics", "catalog"), "strategy", "timing",
         strategic=True, review_window="known_window", practice_habit="use_age_window"),
    Rule("finding.age_click_gap", "difference", "observed", ("metrics", "s1"), "strategy", "timing",
         review_window="later_click", practice_habit="plan_age_click"),
    Rule("finding.feudal_military_investment_gap", "difference", "estimated", ("i1", "metrics"), "military",
         "economy", strategic=True, review_window="known_window"),
    Rule("finding.line_upgrade_not_ordered", "fact", "observed", ("metrics", "catalog"), "military", "upgrades",
         verdict="improvement", practice_habit="match_upgrade_with_line"),
    Rule("finding.line_upgrade_on_time", "fact", "observed", ("metrics", "catalog"), "military", "upgrades",
         verdict="strength"),
    Rule("finding.line_upgrade_late", "fact", "observed", ("metrics", "catalog"), "military", "upgrades",
         verdict="improvement", review_window="known_window", practice_habit="match_upgrade_with_line"),
    Rule("finding.counter_upgrade_late", "fact", "observed", ("metrics", "catalog"), "military", "upgrades"),
    Rule("finding.counter_check", "hypothesis", "estimated", ("metrics", "catalog"), "military", "matchup",
         strategic=True),
    Rule("finding.counter_option", "hypothesis", "estimated", ("metrics", "catalog"), "military", "matchup",
         verdict="improvement", review_window="known_window", practice_habit="prepare_counter"),
    Rule("finding.counter_late", "hypothesis", "estimated", ("metrics", "catalog"), "military", "matchup",
         verdict="improvement", review_window="known_window", practice_habit="prepare_counter"),
    Rule("finding.early_military_gap", "difference", "observed", ("metrics",), "military", "military",
         strategic=True, practice_habit="scout_first_military"),
    Rule("finding.villager_production_gap", "estimate", "estimated", ("metrics",), "performance", "economy",
         verdict="improvement", review_window="known_window", practice_habit="keep_tc_queue"),
    Rule("finding.villager_production_steady", "estimate", "estimated", ("metrics",), "performance", "economy",
         verdict="strength"),
    Rule("finding.civ_edge", "fact", "estimated", ("metrics", "catalog"), "military", "civ", strategic=True),
    Rule("finding.civ_edge_unused", "fact", "estimated", ("metrics", "catalog"), "military", "civ", strategic=True),
    Rule("finding.upgrade_denied", "fact", "observed", ("metrics", "catalog"), "military", "civ", strategic=True),
    Rule("finding.investment_overview", "estimate", "estimated", ("i1",), "economy", "economy"),
    Rule("recommendation.review_window", "recommendation", None, (), None, "timing"),
    Rule("recommendation.practice_habit", "recommendation", None, (), None, "timing"),
)}

Verdict = Literal["strength", "improvement"]
CheckVerdict = Verdict | Literal["context"]
CheckStatus = Literal["flagged", "clear", "insufficient", "no_opportunity"]
MatchupStatus = Literal["already_ordered", "composition", "answered", "late", "not_ordered", "too_short", "unknown"]
AgeBasis = Literal["observed", "estimated"]

CHECK_VERDICTS: dict[str, tuple[CheckVerdict, ...]] = {
    **{key: ("context",) for key in COHERENCE_IDS},
    "finding.age_click_gap": ("strength", "improvement"),
    "finding.age_followthrough": ("strength", "improvement"),
    "finding.age_window": ("strength", "improvement"),
    "finding.counter_check": ("strength",),
    "finding.counter_upgrade_late": ("context",),
    "finding.counter_option": ("improvement",),
    "finding.counter_late": ("improvement",),
    "finding.early_military_gap": ("improvement",),
    "finding.line_upgrade_not_ordered": ("improvement",),
    "finding.line_upgrade_on_time": ("strength",),
    "finding.line_upgrade_late": ("improvement",),
    "finding.villager_production_gap": ("improvement",),
    "finding.villager_production_steady": ("strength",),
}


class Checks:
    """Acumula las oportunidades de la perspectiva propia a medida que se evalúan."""

    def __init__(self):
        self.status: dict[tuple[str, str], CheckStatus] = {
            (id_, verdict): "no_opportunity" for id_, verdicts in CHECK_VERDICTS.items() for verdict in verdicts
        }

    def record(self, id_: str, status: CheckStatus, verdict: CheckVerdict | None = None) -> None:
        order = ("no_opportunity", "insufficient", "clear", "flagged")
        for side in CHECK_VERDICTS[id_] if verdict is None else (verdict,):
            key = (id_, side)
            if order.index(status) > order.index(self.status[key]):
                self.status[key] = status

    def report(self, findings: list[dict], me: int | None) -> list[dict]:
        if me is None:
            return []
        flagged = {(row["id"], row["verdict"]) for row in findings if me in row["players"]
                   and (row["id"] not in COHERENCE_IDS or "review" in row["params"])}
        return [dict(id=id_, verdict=verdict, status="flagged" if (id_, verdict) in flagged else status)
                for (id_, verdict), status in sorted(self.status.items())]
