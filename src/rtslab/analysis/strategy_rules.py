"""Taxonomía y reglas declarativas de intención estratégica."""

from typing import NamedTuple, TypedDict


RULES_VERSION = 4
DEFAULT_THRESHOLDS: dict[str, int | float] = {
    "opening_feudal_window_s": 600,
    "transition_window_s": 420,
    "drush_militia_min": 3,
    "fc_max_feudal_s": 540,
    "fc_max_feudal_military": 4,
    "fc_ambiguity_military_min": 1,
    "maa_min": 2,
    "archers_min": 2,
    "champi_min": 2,
    "eagles_min": 2,
    "other_military_min": 2,
    "scouts_min": 2,
    "skirms_min": 2,
    "spears_min": 2,
    "trush_towers_min": 3,
    "transition_unit_min": 4,
    "transition_siege_min": 2,
    "boom_extra_tc_min": 2,
    "aggression_military_share": 0.4,
    "all_in_no_villager_s": 300,
    "all_in_latest_start_s": 420,
    "segment_s": 300,
    "switch_min_units": 5,
}

LEVELS = ("opening", "transition", "plan")
LINE_CLASSES = {
    "Archer": "archer",
    "Skirmisher": "skirmisher",
    "Scout Cavalry": "scout",
    "Knight": "knight",
    "Militia": "militia",
    "Spearman": "spear",
    "Camel Rider": "camel",
    "Cavalry Archer": "cavalry_archer",
    "Eagle Scout": "eagle",
    "Champi Scout": "champi",
    "Battle Elephant": "elephant",
    "Monk": "monk",
    "Mangonel": "siege",
    "Battering Ram": "siege",
    "Scorpion": "siege",
}
MILITARY_CLASSES = (*dict.fromkeys(LINE_CLASSES.values()), "other_military")

# Curación S1.1 a partir de los tipos de terreno del pool Random Map.
# Nombres de mapa del proyecto: knowledge/refdata.py (aocref).
MAP_CLASSES_SOURCE = "S1.1 Random Map terrain curation; rtslab.knowledge.refdata (aocref)"
MAP_CLASSES = {
    "Arabia": "land_open",
    "Arena": "land_closed",
    "Black Forest": "land_closed",
    "Four Lakes": "hybrid",
    "Islands": "water",
    "Team Islands": "water",
}

GLOSSARY = "research/competitive_glossary.md (English-first)"
OPENINGS = "AoE2 Openings"


class Condition(NamedTuple):
    signal: str
    operator: str
    threshold: str | bool


class Rule(TypedDict):
    id: str
    level: str
    label: str
    source: str
    requires: tuple[tuple[Condition, ...], ...]
    contradicts: tuple[Condition, ...]


def _rule(level: str, name: str, source: str, *requires: Condition,
          alternative: tuple[Condition, ...] = (),
          contradicts: tuple[Condition, ...] = ()) -> Rule:
    label = f"{level}.{name}"
    return {
        "id": label, "level": level, "label": label, "source": source,
        "requires": (requires, alternative) if alternative else (requires,),
        "contradicts": contradicts,
    }


_FC_CONTRADICTION = Condition("feudal_military", "ge", "fc_ambiguity_military_min")
_BOOM_CONTRADICTION = Condition("castle_villager_orders", "eq", False)
RULES = (
    _rule("opening", "drush", f"{OPENINGS}: drush; {GLOSSARY}",
          Condition("dark_militia", "ge", "drush_militia_min")),
    _rule("opening", "fast_castle", f"{OPENINGS}: fast_castle",
          Condition("feudal_to_castle_click_s", "lt", "fc_max_feudal_s"),
          Condition("feudal_fc_military", "lt", "fc_max_feudal_military"),
          contradicts=(_FC_CONTRADICTION,)),
    _rule("opening", "drush_fc", f"{OPENINGS}: drush_fc",
          Condition("opening.drush", "eq", True),
          Condition("opening.fast_castle", "eq", True),
          contradicts=(_FC_CONTRADICTION,)),
    _rule("opening", "maa", f"{OPENINGS}: maa_rush_light; {GLOSSARY}",
          Condition("opening_militia", "ge", "maa_min"),
          Condition("man_at_arms", "eq", True)),
    _rule("opening", "militia_line", GLOSSARY,
          Condition("feudal_militia", "ge", "maa_min"),
          Condition("man_at_arms", "eq", False)),
    _rule("opening", "champi", GLOSSARY, Condition("opening_champi", "ge", "champi_min")),
    _rule("opening", "eagles", GLOSSARY, Condition("opening_eagle", "ge", "eagles_min")),
    _rule("opening", "other_military", "PI-1.1", Condition("opening_other_military", "ge", "other_military_min")),
    _rule("opening", "archers", f"{OPENINGS}: archer_rush_light",
          Condition("feudal_archer", "ge", "archers_min"),
          Condition("archery_range", "eq", True)),
    _rule("opening", "scouts", f"{OPENINGS}: scout_rush_light",
          Condition("feudal_scout", "ge", "scouts_min"),
          Condition("stable", "eq", True)),
    _rule("opening", "skirms_spears", f"{OPENINGS}: pike_skirm",
          Condition("feudal_skirmisher", "ge", "skirms_min"),
          Condition("feudal_spear", "ge", "spears_min")),
    _rule("opening", "trush", f"{OPENINGS}: tower_rush",
          Condition("feudal_towers", "ge", "trush_towers_min")),
    *(
        _rule("transition", label, f"{GLOSSARY}; {OPENINGS}: Castle Age thresholds",
              Condition(f"castle_{line}", "ge", minimum),
              alternative=alternative)
        for label, line, minimum, alternative in (
            ("knights", "knight", "transition_unit_min", ()),
            ("crossbows", "archer", "transition_unit_min", (Condition("crossbowman", "eq", True),)),
            ("camels", "camel", "transition_unit_min", ()),
            ("cavalry_archers", "cavalry_archer", "transition_unit_min", ()),
            ("eagles", "eagle", "transition_unit_min", ()),
            ("champi", "champi", "transition_unit_min", ()),
            ("elephants", "elephant", "transition_unit_min", ()),
            ("monks", "monk", "transition_unit_min", ()),
            ("siege", "siege", "transition_siege_min", ()),
        )
    ),
    _rule("transition", "unique_unit", GLOSSARY,
          Condition("castle_unique_units", "ge", "transition_unit_min")),
    _rule("transition", "boom", GLOSSARY,
          Condition("castle_town_centers", "ge", "boom_extra_tc_min"),
          contradicts=(_BOOM_CONTRADICTION,)),
    _rule("plan", "early_aggression", GLOSSARY,
          Condition("military_opening", "eq", True),
          Condition("feudal_military_share", "ge_if_known", "aggression_military_share")),
    _rule("plan", "boom", GLOSSARY,
          Condition("transition.boom", "eq", True),
          contradicts=(_BOOM_CONTRADICTION,)),
    _rule("plan", "all_in", GLOSSARY,
          Condition("military_without_villager_s", "ge", "all_in_no_villager_s"),
          Condition("military_without_villager_start", "eq", True)),
    _rule("plan", "tech_switch", GLOSSARY,
          Condition("switch_class_change", "present", True),
          Condition("switch_prior_units", "ge", "switch_min_units"),
          Condition("switch_current_units", "ge", "switch_min_units")),
)
TAXONOMY = {
    level: tuple(rule["label"] for rule in RULES if rule["level"] == level)
    for level in LEVELS
}
