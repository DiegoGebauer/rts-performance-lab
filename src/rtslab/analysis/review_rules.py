"""Política versionada del Coach competitivo."""

from typing import Literal, NamedTuple


REVIEW_RULES_VERSION = 4
DEFAULT_THRESHOLDS: dict[str, int | float] = {
    "age_gap_min_s": 30,
    "feudal_military_share_gap_min": 0.20,
    "feudal_military_amount_gap_min": 200,
    "line_units_min": 6,
    "line_upgrade_age_min_s": 180,
    "idle_tc_high_s": 90,
    "idle_tc_gap_min_s": 45,
    "review_window_max_s": 600,
    "investment_gap_min": 200,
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
    conditions: tuple[str, ...]
    headline: bool
    review_window: Literal["known_window", "later_click"] | None = None
    practice_habit: str | None = None


RULES = {rule.id: rule for rule in (
    Rule("finding.strategy_read", "hypothesis", "estimated", ("s1",), "strategy",
         ("s1_participant",), headline=False),
    Rule("finding.age_timing", "fact", "observed", ("metrics",), "strategy",
         ("selected_participant", "click_or_arrival"), headline=False),
    Rule("finding.age_click_gap", "difference", "observed", ("metrics", "s1"), "strategy",
         ("duel_or_identified_1v1", "same_classified_opening_family", "both_clicks", "age_gap_min_s"),
         headline=True, review_window="later_click"),
    Rule("finding.feudal_military_investment_gap", "difference", "estimated", ("i1", "metrics"), "military",
         ("duel", "both_feudal_arrivals", "principal_feudal_coverage",
          "feudal_military_share_gap_min_or_feudal_military_amount_gap_min"),
         headline=True, review_window="known_window"),
    Rule("finding.line_upgrade_not_ordered", "fact", "observed", ("metrics", "catalog"), "military",
         ("known_dominant_line", "catalog_upgrade_available", "unlock_age_reached",
          "line_upgrade_age_min_s", "line_units_min", "upgrade_order_absent"),
         headline=True, practice_habit="match_upgrade_with_line"),
    Rule("finding.counter_check", "hypothesis", "estimated", ("metrics", "catalog"), "military",
         ("duel", "known_dominant_opposing_line", "compatible_line_ordered_in_window", "catalog_unlock"),
         headline=True),
    Rule("finding.villager_production_gap", "estimate", "estimated", ("metrics",), "performance",
         ("identified_user", "age_reached", "comparable_idle_tc", "idle_tc_high_s_or_duel_idle_tc_gap_min_s"),
         headline=True, review_window="known_window", practice_habit="keep_tc_queue"),
    Rule("finding.investment_overview", "estimate", "estimated", ("i1",), "economy",
         ("duel", "both_principal_totals_full_coverage", "largest_resource_gap", "investment_gap_min"), headline=False),
    Rule("recommendation.review_window", "recommendation", None, (), None,
         ("identified_user", "eligible_source_rule", "known_time_window", "review_window_max_s"), headline=False),
    Rule("recommendation.practice_habit", "recommendation", None, (), None,
         ("identified_user", "eligible_source_rule", "concrete_habit"), headline=False),
)}
