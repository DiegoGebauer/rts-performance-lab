"""Clasifica las intenciones registradas en las órdenes de cada participante."""

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from operator import eq, ge, lt
from typing import TYPE_CHECKING, NamedTuple

from rtslab.knowledge.names import resolve

from .investment import ECONOMIC_UNITS, SUPPORT_UNITS, summarize
from .strategy_rules import (
    DEFAULT_THRESHOLDS,
    LEVELS,
    LINE_CLASSES,
    MAP_CLASSES,
    MILITARY_CLASSES,
    RULES,
    RULES_VERSION,
    TAXONOMY,
    Condition,
)

if TYPE_CHECKING:
    from rtslab.knowledge.catalog import Catalog


ALGORITHM_VERSION = 5
_TOWERS = frozenset({"Watch Tower", "Guard Tower", "Keep"})
_MAP_BY_NAME = {name.casefold(): kind for name, kind in MAP_CLASSES.items()}
_OPERATORS = {"eq": eq, "ge": ge, "lt": lt, "ge_if_known": ge}
_EVALUATED = frozenset({"classified", "mixed", "ambiguous"})
_COUNT_WINDOWS = ("dark", "feudal", "castle", "plan")
_TIMING_KEYS = ("feudal_arrival_s", "castle_click_s", "castle_arrival_s")
_TRUNCATION_KEYS = ("opening_window_truncated", "transition_window_truncated")
# other_military solo avisa de órdenes sin regla (navales, únicas): no prueba agresión.
_NON_AGGRESSIVE_OPENINGS = {"opening.fast_castle", "opening.drush", "opening.drush_fc", "opening.other_military"}
# Señal -> (unidad mejorada, raíz de su línea). El catálogo no nombra estas tecnologías: se llega por la unidad.
_UPGRADES = {"man_at_arms": ("Man-at-Arms", "Militia"), "crossbowman": ("Crossbowman", "Archer")}

Scalar = str | int | float | bool | None
Window = tuple[int, int]


class Signal(NamedTuple):
    value: Scalar = None
    t_ms: int | None = None
    evidence: str = "observed"


@dataclass(frozen=True)
class Order:
    kind: str
    id: int
    name: str | None
    t_ms: int
    amount: int
    military_class: str | None = None
    castle_unit: bool = False


def _seconds(t_ms: int | None) -> float | None:
    return None if t_ms is None else t_ms / 1000


def _known_civ(catalog: "Catalog", civ: str | None) -> bool:
    if not civ:
        return False
    if civ in catalog.data["civs"]:
        return True
    # available aplica los alias del catálogo. La presencia en el árbol es
    # independiente de que la entidad elegida esté listada para esa civ.
    for kind, entities in catalog.data["entities"].items():
        if entities:
            return catalog.available(civ, kind, next(iter(entities))) != "unknown"
    return False


def _resolve_orders(rows: Sequence[Mapping], catalog: "Catalog", civ: str,
                    limits: set[str]) -> list[Order]:
    resolved: list[Order] = []
    identities: dict[tuple[str, int], tuple[str | None, str | None, bool]] = {}
    for row in sorted(rows, key=lambda item: (item["t_ms"], item["seq"])):
        kind, ident = row["kind"], row["id"]
        amount = row.get("amount", 1)
        if amount is None and kind != "unit":
            amount = 1
        if type(amount) is not int or amount < 1:
            limits.add("invalid_order_amount")
            continue
        key = (kind, ident)
        if key not in identities:
            name = resolve(catalog, kind, ident).name
            military_class = None
            castle_unit = False
            if kind == "unit" and name:
                root = catalog.line_root(civ, ident)
                root_name = resolve(catalog, "unit", root).name
                military_class = LINE_CLASSES.get(root_name) if root_name is not None else None
                if military_class is None and name not in ECONOMIC_UNITS | SUPPORT_UNITS:
                    military_class = "other_military"
                    limits.add("unclassified_military_line")
                building = catalog.building(civ, "unit", ident)
                castle_unit = resolve(catalog, "building", building).name == "Castle"
            identities[key] = name, military_class, castle_unit
        name, military_class, castle_unit = identities[key]
        if kind == "unit" and not name:
            limits.add("unknown_unit_identity")
            continue
        resolved.append(Order(kind, ident, name, row["t_ms"], amount, military_class, castle_unit))
    return resolved


def _upgrade_techs(catalog: "Catalog", civ: str, unit_name: str, root_name: str) -> frozenset[int] | None:
    """IDs de las tecnologías que mejoran la línea `root_name` hasta `unit_name` en esta civ.

    Vacío: la civ no tiene la mejora. None: el catálogo no permite saberlo.
    """
    units = [int(ident) for ident in catalog.data["entities"]["unit"]
             if resolve(catalog, "unit", int(ident)).name == unit_name]
    techs = set()
    for unit_id in units:
        root = catalog.line_root(civ, unit_id)
        if root is not None and resolve(catalog, "unit", root).name == root_name:
            tech_id = catalog.upgrade_tech(unit_id)
            if tech_id is not None:
                techs.add(tech_id)
    if techs:
        return frozenset(techs)
    statuses = {catalog.tree_status(civ, "unit", unit_id) for unit_id in units}
    # Una variante regional ajena a la civ no figura en su árbol (None).
    if "not_available" in statuses and statuses <= {"not_available", None}:
        return frozenset()
    return None


def _upgrade_ordered(orders: Sequence[Order], techs: frozenset[int] | None) -> Signal:
    """Indica si consta la orden, no si la mejora terminó. Sin IDs no se afirma ni se niega."""
    if techs is None:
        return Signal()
    return _present(order for order in orders if order.kind == "tech" and order.id in techs)


def _select(orders: Sequence[Order], bounds: Window) -> list[Order]:
    start, end = bounds
    return [order for order in orders if start <= order.t_ms < end]


def _count(orders: Iterable[Order]) -> Signal:
    count, last = 0, None
    for order in orders:
        count += order.amount
        last = order.t_ms
    return Signal(count, last)


def _present(orders: Iterable[Order]) -> Signal:
    first = next(iter(orders), None)
    return Signal(first is not None, first.t_ms if first is not None else None)


def _named(orders: Sequence[Order], kind: str, names: Collection[str]) -> Iterable[Order]:
    return (order for order in orders if order.kind == kind and order.name is not None and order.name in names)


def _line_counts(orders: Sequence[Order], prefix: str, signals: dict[str, Signal]) -> None:
    grouped: dict[str, list[Order]] = defaultdict(list)
    for order in orders:
        if order.military_class is not None:
            grouped[order.military_class].append(order)
    for line in MILITARY_CLASSES:
        signals[f"{prefix}_{line}"] = _count(grouped[line])


def _castle_click(orders: Sequence[Order], feudal: int | None, castle: int | None) -> int | None:
    clicks = [order.t_ms for order in _named(orders, "tech", ("Castle Age",))
              if (feudal is None or order.t_ms >= feudal)
              and (castle is None or order.t_ms <= castle)]
    if not clicks:
        return None
    return clicks[-1] if castle is not None else clicks[0]


def _military_share(investment: Mapping | None, player: int, limits: set[str]) -> float | None:
    if investment is None:
        return None
    participant = investment["players"].get(player) or investment["players"].get(str(player))
    if not participant:
        return None
    ratio = participant["coverage"]["ratio"]
    if ratio is not None and ratio < 1:
        limits.add("investment_partial_coverage")
    views = participant["views"]
    if not views:
        return None
    categories = views["principal"]["by_age_category"]["Feudal Age"]
    total = sum(sum(resources.values()) for resources in categories.values())
    return sum(categories["military_unit"].values()) / total if total else None


def _all_in(orders: Sequence[Order], imperial: int | None, start_cutoff: float | None) -> dict[str, Signal]:
    first = None
    longest_s, best_start, best_end = 0.0, None, None
    for order in orders:
        if imperial is not None and order.t_ms >= imperial:
            break
        if order.kind == "unit" and order.name == "Villager":
            first = None
        if order.military_class is not None:
            if first is None:
                if start_cutoff is not None and order.t_ms >= start_cutoff:
                    break
                first = order.t_ms
            duration = (order.t_ms - first) / 1000
            if duration > longest_s:
                longest_s, best_start, best_end = duration, first, order.t_ms
    if best_end is None:
        return {}
    return dict(
        military_without_villager_s=Signal(longest_s, best_end),
        military_without_villager_start=Signal(True, best_start),
    )


def _switch(orders: Sequence[Order], castle: int, segment_ms: int) -> dict[str, Signal]:
    segments: dict[int, Counter[str]] = defaultdict(Counter)
    times: dict[tuple[int, str], int] = {}
    for order in orders:
        if order.t_ms >= castle and order.military_class is not None:
            segment = (order.t_ms - castle) // segment_ms
            segments[segment][order.military_class] += order.amount
            times[segment, order.military_class] = order.t_ms

    dominant: dict[int, tuple[str, int]] = {}
    for segment, counts in segments.items():
        top = counts.most_common(2)
        if len(top) == 1 or top[0][1] > top[1][1]:
            dominant[segment] = top[0]

    strongest = 0
    signals: dict[str, Signal] = {}
    for segment, (current, current_count) in dominant.items():
        previous = dominant.get(segment - 1)
        if previous is None:
            continue
        prior, prior_count = previous
        strength = min(prior_count, current_count)
        if prior != current and strength > strongest:
            strongest = strength
            current_time = times[segment, current]
            signals = {
                "switch_class_change": Signal(f"{prior}->{current}", current_time),
                "switch_prior_units": Signal(prior_count, times[segment - 1, prior]),
                "switch_current_units": Signal(current_count, current_time),
            }
    return signals


def _check(condition: Condition, signals: Mapping[str, Signal],
           thresholds: Mapping[str, int | float], unknown_passes: bool = True) -> tuple[bool, dict | None]:
    signal = signals.get(condition.signal, Signal())
    threshold = thresholds[condition.threshold] if isinstance(condition.threshold, str) else condition.threshold
    if signal.value is None:
        return unknown_passes and condition.operator == "ge_if_known", None
    if condition.operator == "present":
        matches = bool(signal.value) == threshold
    else:
        matches = _OPERATORS[condition.operator](signal.value, threshold)
    return matches, dict(signal=condition.signal, value=signal.value, threshold=threshold,
                         t_s=_seconds(signal.t_ms), evidence=signal.evidence)


def _evaluate(level: str, window: dict | None, signals: dict[str, Signal],
              thresholds: Mapping[str, int | float], *,
              unique_units: Mapping[int, Signal] | None = None, unsupported: bool = False,
              unknown_passes: bool = True) -> dict:
    labels: list[dict] = []
    evidence: list[dict] = []
    result: dict = dict(status="unsupported" if unsupported else "insufficient_signals",
                        labels=labels, window=window, evidence=evidence, execution="not_evaluated")
    if window is None:
        return result

    contradictions: set[str] = set()
    for rule in RULES:
        if rule["level"] != level:
            continue
        rule_id = rule["id"]
        candidates = sorted((unique_units or {}).items()) if rule_id == "transition.unique_unit" else [(None, None)]
        for unit_id, unit_signal in candidates:
            if unit_signal is not None:
                signals["castle_unique_units"] = unit_signal
            supporting = []
            matched = False
            for clause in rule["requires"]:
                checks = [_check(condition, signals, thresholds, unknown_passes) for condition in clause]
                if all(passed for passed, _ in checks):
                    matched = True
                    supporting.extend(item for _, item in checks if item is not None)
            if not matched:
                continue

            label: dict = dict(id=rule["label"], rule_id=rule_id)
            if unit_id is not None:
                label["unit_id"] = unit_id
            labels.append(label)
            times = [item["t_s"] for item in supporting if item["t_s"] is not None]
            signals[rule_id] = Signal(True, round(max(times) * 1000) if times else None)
            for item in supporting:
                evidence.append(dict(item, rule_id=rule_id, supports="for"))
            for condition in rule["contradicts"]:
                passed, item = _check(condition, signals, thresholds)
                if passed and item is not None:
                    contradictions.add(rule_id)
                    evidence.append(dict(item, rule_id=rule_id, supports="against"))

    if "opening.drush_fc" in signals and level == "opening":
        superseded = {"opening.fast_castle", "opening.drush"}
        labels[:] = [label for label in labels if label["id"] not in superseded]
        contradictions.difference_update(superseded)

    if level == "opening" and "opening.drush" in signals:
        militia = next((label["id"] for label in labels
                        if label["id"] in ("opening.maa", "opening.militia_line")), None)
        if militia is not None:
            labels[:] = [label for label in labels if label["id"] != "opening.drush"]
            for item in evidence:
                if item["rule_id"] == "opening.drush":
                    item["rule_id"] = militia

    label_ids = {label["id"] for label in labels}
    if contradictions:
        result["status"] = "ambiguous"
    elif len(label_ids) > 1:
        result["status"] = "mixed"
    elif label_ids:
        result["status"] = "classified"
    return result


def _opening(orders: Sequence[Order], feudal: int | None, castle: int | None, click: int | None,
             signals: dict[str, Signal], thresholds: Mapping[str, int | float],
             duration_s: float | None, upgrades: Mapping[str, frozenset[int] | None]) -> dict:
    if feudal is None:
        return _evaluate("opening", None, signals, thresholds)
    end = feudal + round(1000 * thresholds["opening_feudal_window_s"])
    end = min(time for time in (end, click, castle) if time is not None)
    truncated = duration_s is not None and duration_s < end / 1000
    _line_counts(_select(orders, (0, feudal)), "dark", signals)
    feudal_orders = _select(orders, (feudal, end))
    _line_counts(feudal_orders, "feudal", signals)
    opening_end = round(duration_s * 1000) if truncated and duration_s is not None else end
    _line_counts(_select(orders, (0, opening_end)), "opening", signals)
    signals.update(
        opening_window_truncated=Signal(truncated),
        feudal_to_castle_click_s=Signal(_seconds(click - feudal), click) if click is not None else Signal(),
        feudal_fc_military=_count(order for order in feudal_orders
                                  if order.military_class in ("militia", "archer", "scout")),
        feudal_military=_count(order for order in feudal_orders if order.military_class is not None),
        man_at_arms=_upgrade_ordered(feudal_orders, upgrades["man_at_arms"]),
        archery_range=_present(_named(feudal_orders, "building", ("Archery Range",))),
        stable=_present(_named(feudal_orders, "building", ("Stable",))),
        feudal_towers=_count(_named(feudal_orders, "building", _TOWERS)),
    )
    window = dict(from_s=0.0, to_s=duration_s if truncated else end / 1000)
    return _evaluate("opening", window, signals, thresholds)


def _transition(orders: Sequence[Order], castle: int | None, signals: dict[str, Signal],
                thresholds: Mapping[str, int | float], duration_s: float | None,
                upgrades: Mapping[str, frozenset[int] | None]) -> dict:
    if castle is None:
        return _evaluate("transition", None, signals, thresholds)
    end = castle + round(1000 * thresholds["transition_window_s"])
    truncated = duration_s is not None and duration_s < end / 1000
    castle_orders = _select(orders, (castle, end))
    _line_counts(castle_orders, "castle", signals)
    signals.update(
        transition_window_truncated=Signal(truncated),
        crossbowman=_upgrade_ordered(castle_orders, upgrades["crossbowman"]),
        castle_town_centers=_count(_named(castle_orders, "building", ("Town Center",))),
        castle_villager_orders=_present(_named(castle_orders, "unit", ("Villager",))),
    )
    unique: dict[int, list[Order]] = defaultdict(list)
    for order in castle_orders:
        if order.castle_unit:
            unique[order.id].append(order)
    window = dict(from_s=castle / 1000, to_s=duration_s if truncated else end / 1000)
    result = _evaluate("transition", window, signals, thresholds,
                       unique_units={unit_id: _count(group) for unit_id, group in unique.items()})
    for label in result["labels"]:
        if "unit_id" in label:
            label["unit_name"] = unique[label["unit_id"]][0].name
    return result


def _participant(orders: Sequence[Order], arrivals: Mapping[str, int], end_s: float | None,
                 share: float | None, thresholds: Mapping[str, int | float], duration_s: float | None,
                 upgrades: Mapping[str, frozenset[int] | None], unknown_passes: bool = True) -> dict:
    signals: dict[str, Signal] = {}
    feudal, castle, imperial = (arrivals.get(age) for age in ("Feudal Age", "Castle Age", "Imperial Age"))
    click = _castle_click(orders, feudal, castle)
    opening = _opening(orders, feudal, castle, click, signals, thresholds, duration_s, upgrades)
    transition = _transition(orders, castle, signals, thresholds, duration_s, upgrades)

    military_openings = [signals[label["id"]] for label in opening["labels"]
                         if label["id"] not in _NON_AGGRESSIVE_OPENINGS]
    times = [signal.t_ms for signal in military_openings if signal.t_ms is not None]
    signals.update(
        military_opening=Signal(bool(military_openings), min(times, default=None)),
        feudal_military_share=Signal(share, evidence="estimated"),
    )
    start_cutoff = None if castle is None else castle + 1000 * thresholds["all_in_latest_start_s"]
    signals.update(_all_in(orders, imperial, start_cutoff))
    if castle is not None:
        signals.update(_switch(orders, castle, round(1000 * thresholds["segment_s"])))
    plan_window = None
    if end_s is not None:
        _line_counts(orders, "plan", signals)
        plan_window = dict(from_s=0.0, to_s=end_s)
    plan = _evaluate("plan", plan_window, signals, thresholds, unknown_passes=unknown_passes)

    feature_signals: dict[str, Scalar] = dict(zip(_TIMING_KEYS, map(_seconds, (feudal, click, castle))))
    for name in _TRUNCATION_KEYS:
        feature_signals[name] = signals.get(name, Signal(False)).value
    for prefix in _COUNT_WINDOWS:
        for line in MILITARY_CLASSES:
            name = f"{prefix}_{line}"
            feature_signals[f"{name}_count"] = signals.get(name, Signal()).value
    return dict(opening=opening, transition=transition, plan=plan, signals=feature_signals)


def classify(orders: Iterable[Mapping], catalog: "Catalog | None", catalog_state: str, *,
             players: Sequence[Mapping], age_arrivals: Mapping[int, Mapping[str, int]],
             map_name: str | None, usable: bool, investment: Mapping | None = None,
             thresholds: Mapping[str, int | float] | None = None, duration_s: float | None = None,
             estimated_arrivals: Mapping[int, Mapping[str, int]] | None = None) -> dict:
    """Aplica las reglas versionadas sin modificar las entradas."""
    overrides = dict(thresholds or {})
    unknown = overrides.keys() - DEFAULT_THRESHOLDS.keys()
    if unknown:
        raise ValueError(f"Umbrales desconocidos: {', '.join(sorted(unknown))}")
    effective = DEFAULT_THRESHOLDS | overrides
    if round(effective["segment_s"] * 1000) <= 0:
        raise ValueError("segment_s debe abarcar al menos un milisegundo")

    map_class = _MAP_BY_NAME.get((map_name or "").strip().casefold(), "unknown")
    team = len(players) > 2
    limits = {"orders_not_execution", "civ_specific_rules_not_modelled"}
    if team:
        limits.add("team_roles_not_modelled")
    if map_class == "unknown":
        limits.add("map_class_unknown")
    if investment is None:
        limits.add("investment_unavailable")

    grouped: dict[int, list[Mapping]] = defaultdict(list)
    known_players = {item["player"] for item in players}
    if duration_s is not None and (not isfinite(duration_s) or duration_s <= 0):
        duration_s = None
    clipped_players: set[int] = set()
    for order in orders:
        if order["player"] in known_players:
            # Las ventanas conservan su límite nominal exclusivo sobre estas órdenes ya recortadas.
            if duration_s is None or order["t_ms"] / 1000 <= duration_s:
                grouped[order["player"]].append(order)
            else:
                clipped_players.add(order["player"])
    end_s = duration_s
    if duration_s is None:
        last_order = max((order["t_ms"] for rows in grouped.values() for order in rows), default=None)
        last_arrival = max((time for player in known_players for time in age_arrivals.get(player, {}).values()),
                           default=None)
        end = max((time for time in (last_order, last_arrival) if time is not None), default=None)
        end_s = _seconds(end)

    participants = []
    for item in sorted(players, key=lambda row: row["player"]):
        player, civ = item["player"], item["civ"]
        if (not usable or catalog_state != "ok" or catalog is None
                or map_class in {"water", "hybrid"} or not _known_civ(catalog, civ)):
            result = {level: _evaluate(level, None, {}, effective, unsupported=True) for level in LEVELS}
            result["signals"] = dict.fromkeys(_TRUNCATION_KEYS, False)
        else:
            limits.add("unique_unit_by_castle_building")
            arrivals = age_arrivals.get(player, {})
            if duration_s is not None:
                arrivals = {age: time for age, time in arrivals.items() if time / 1000 <= duration_s}
            participant_investment = investment
            if player in clipped_players and investment is not None and investment.get("status") == "ok":
                participant_investment = summarize(grouped[player], catalog, catalog_state,
                                                   civs={player: civ}, age_arrivals={player: arrivals})
            share = _military_share(participant_investment, player, limits)
            if share is None:
                limits.add("investment_unavailable")
            resolved = _resolve_orders(grouped[player], catalog, civ, limits)
            upgrades = {signal: _upgrade_techs(catalog, civ, *names) for signal, names in _UPGRADES.items()}
            estimated = {age: time for age, time in (estimated_arrivals or {}).get(player, {}).items()
                         if age not in age_arrivals.get(player, {})
                         and (duration_s is None or time / 1000 <= duration_s)}
            participant_end = end_s
            if estimated and duration_s is None:
                participant_end = max(end_s or 0.0, max(estimated.values()) / 1000)
            # Con fronteras estimadas la cuota militar suele desconocerse: no puede darse por cumplida.
            result = _participant(resolved, dict(arrivals) | estimated, participant_end, share, effective,
                                  duration_s, upgrades, unknown_passes=not estimated)
            if estimated:
                limits.add("age_arrivals_estimated")
                # Las señales de tiempo no llevan evidencia: una llegada estimada queda desconocida.
                for age in estimated:
                    key = f"{age.split()[0].lower()}_arrival_s"
                    if key in result["signals"]:
                        result["signals"][key] = None
                for level in LEVELS:
                    for item in result[level]["evidence"]:
                        if item["evidence"] == "observed":
                            item["evidence"] = "reconstructed"
        participants.append(dict(player=player, civ=civ, **result))

    return dict(algorithm_version=ALGORITHM_VERSION, rules_version=RULES_VERSION,
                catalog_id=catalog.id if catalog is not None else None, thresholds=effective,
                context=dict(map_name=map_name, map_class=map_class, game_type="team" if team else "1v1"),
                participants=participants, limits=sorted(limits))


def features(report: Mapping, player: int) -> dict[str, Scalar]:
    """Proyecta un participante a variables escalares con claves estables."""
    participant = next((item for item in report["participants"] if item["player"] == player), None)
    if participant is None:
        raise KeyError(player)
    result: dict[str, Scalar] = {}
    for level in LEVELS:
        detail = participant[level]
        status = detail["status"]
        labels = {label["id"] for label in detail["labels"]}
        result[f"{level}_status"] = status
        for label in TAXONOMY[level]:
            result[label.replace(".", "_")] = label in labels if status in _EVALUATED else None
    signals = participant["signals"]
    for name in _TIMING_KEYS:
        result[name] = signals.get(name)
    for prefix in _COUNT_WINDOWS:
        for line in MILITARY_CLASSES:
            name = f"{prefix}_{line}_count"
            result[name] = signals.get(name)
    return result
