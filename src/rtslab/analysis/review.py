"""Interpreta las señales de una partida a partir de hechos neutrales."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from math import isfinite
from typing import Any, NamedTuple

from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.names import resolve

from .counters import COUNTERS, LINE_BY_NAME, LINE_UPGRADES, Matchup
from .investment import AGES, ECONOMIC_UNITS, RESOURCES, SUPPORT_UNITS
from .review_rules import DEFAULT_THRESHOLDS, MAX_FINDING_SIZE, OPENING_FAMILIES, REVIEW_RULES_VERSION, RULES
from .strategy_rules import LEVELS


REVIEW_ALGORITHM_VERSION = 4
_DARK, _FEUDAL, _CASTLE, _IMPERIAL = AGES
_AVAILABLE = {"available", "requires_research"}
Row = Mapping[str, Any]
Window = tuple[float, float]


class Candidate(NamedTuple):
    finding: dict
    size: float
    window: Window | None
    actionable: bool = False


class LineOrder(NamedTuple):
    root: int
    line: str
    t_s: float
    amount: int


class Participant(NamedTuple):
    player: int
    civ: str | None
    team: int | None
    ages: Row
    orders: Sequence[Row]
    duration_s: float | None

    def time(self, age: str, kind: str = "arrival_s") -> float | None:
        return (self.ages.get(age) or {}).get(kind)

    def start(self, age: str) -> float | None:
        if age == AGES[0] and (self.time(_FEUDAL) is not None
                               or all(self.time(later) is None for later in AGES[2:])):
            return 0.0
        return self.time(age)

    def window(self, age: str) -> Window | None:
        start = self.start(age)
        later = AGES[AGES.index(age) + 1:]
        end = self.time(later[0]) if later else None
        if end is None and later:
            # El clic posterior acota el tramo si falta su llegada.
            end = self.time(later[0], "click_s")
            if end is None and any(self.time(other) is not None or self.time(other, "click_s") is not None
                                   for other in later[1:]):
                return None
        if end is None:
            end = self.duration_s
        elif self.duration_s is not None:
            end = min(end, self.duration_s)
        return (start, end) if start is not None and end is not None and start < end else None

    def investment(self, report: Row) -> Row:
        entries = report.get("players") or {}
        return entries.get(self.player) or entries.get(str(self.player)) or {}


def _finding(id_: str, players: Iterable[int], params: dict, *, t_s: float | None = None,
             size: float = 0, window: Window | None = None) -> Candidate:
    rule = RULES[id_]
    return Candidate(dict(id=id_, type=rule.type, players=list(players), params=params,
                          evidence=rule.evidence, sources=list(rule.sources), section=rule.section, t_s=t_s),
                     min(size, MAX_FINDING_SIZE), window)


def _strategy(report: Row, participants: set[int]) -> list[dict]:
    return [
        dict(player=item["player"], experimental=True, **{
            level: dict(status=item[level]["status"], labels=[
                {key: label[key] for key in ("id", "rule_id", "unit_id", "unit_name") if key in label}
                for label in item[level]["labels"]
            ]) for level in LEVELS
        }) for item in sorted(report.get("participants", ()), key=lambda row: row["player"])
        if item["player"] in participants
    ]


def comparable_openings(left: Row, right: Row, age: str) -> bool:
    """Exige dos lecturas S1 unívocas de la misma familia.

    Fast Castle y Drush FC forman una familia propia, también en el clic a Castle.
    MAA y Militia Line comparten la familia de milicia de Feudal.
    """
    def family(item: Row) -> str | None:
        opening = item.get("opening") or {}
        labels = opening.get("labels") or []
        if opening.get("status") == "classified" and len(labels) == 1:
            return OPENING_FAMILIES.get(labels[0]["id"])
        return None

    first, second = family(left), family(right)
    return age in AGES[1:] and first is not None and first == second


def _timings(p: Participant) -> Iterable[Candidate]:
    for age in AGES:
        click, arrival = p.time(age, "click_s"), p.time(age)
        if click is not None or arrival is not None:
            yield _finding("finding.age_timing", (p.player,), dict(age=age, click_s=click, arrival_s=arrival),
                           t_s=click if click is not None else arrival)


def _click_gaps(pair: Sequence[Participant], reads: Mapping[int, Row], minimum: float,
                me: int | None) -> Iterable[Candidate]:
    a, b = pair
    for age in AGES[1:]:
        if not comparable_openings(reads.get(a.player, {}), reads.get(b.player, {}), age):
            continue
        first, second = a.time(age, "click_s"), b.time(age, "click_s")
        if first is None or second is None:
            continue
        gap = round(abs(first - second), 3)
        if gap >= minimum:
            earlier, later = sorted((first, second))
            own_click = first if me == a.player else second if me == b.player else None
            user_side = None if own_click is None else ("earlier" if own_click == earlier else "later")
            candidate = _finding("finding.age_click_gap", (a.player, b.player),
                           dict(age=age, click_s=[first, second], gap_s=gap, user_side=user_side,
                                civ_bonuses_unmodelled=True),
                           t_s=earlier, size=gap / minimum, window=(earlier, later))
            if age == _IMPERIAL:
                candidate.finding["type"] = "fact"
            yield candidate


def _resources(values: Row | None) -> list[int] | None:
    if values is None or any(type(values.get(resource)) is not int for resource in RESOURCES):
        return None
    return [values[resource] for resource in RESOURCES]


def _feudal_investment(view: Row) -> tuple[int, int] | None:
    total = _resources((view.get("by_age") or {}).get(_FEUDAL))
    categories = (view.get("by_age_category") or {}).get(_FEUDAL) or {}
    military = _resources(categories.get("military_unit"))
    if total is None or military is None:
        return None
    return sum(total), sum(military)


def _investment(pair: Sequence[Participant], report: Row, me: int | None,
                thresholds: Row, limits: set[str]) -> Iterable[Candidate]:
    entries = [p.investment(report) for p in pair]
    coverage = [entry.get("coverage") or {} for entry in entries]
    partial = any(item.get("partial") is True for item in coverage)
    if partial:
        limits.add("investment_partial_coverage")
    if any(type(item.get("partial")) is not bool or item.get("ratio") is None for item in coverage):
        return
    views = [(entry.get("views") or {}).get("principal") or {} for entry in entries]
    ids = [p.player for p in pair]
    first, second = (_feudal_investment(view) for view in views)
    left, right = (p.time(_FEUDAL) for p in pair)
    if first is not None and second is not None and left is not None and right is not None:
        total_a, military_a = first
        total_b, military_b = second
        if not partial or (total_a > 0 and total_b > 0):
            shares = [military_a / total_a if total_a else None, military_b / total_b if total_b else None]
            share_a, share_b = shares
            share_gap = round(abs(share_a - share_b), 12) if share_a is not None and share_b is not None else None
            amount_gap = abs(military_a - military_b)
            size = max(amount_gap / thresholds["feudal_military_amount_gap_min"],
                       share_gap / thresholds["feudal_military_share_gap_min"] if share_gap is not None else 0)
            if size >= 1:
                own_window = next((p.window(_FEUDAL) for p in pair if p.player == me), None)
                yield _finding("finding.feudal_military_investment_gap", ids,
                               dict(age=_FEUDAL, military_amount=[military_a, military_b],
                                    military_share=shares, amount_gap=amount_gap, share_gap=share_gap,
                                    partial_coverage=partial, scenario="amount_total"),
                               t_s=max(left, right), size=size, window=own_window)

    if partial:
        return
    total_a, total_b = (_resources(view.get("total")) for view in views)
    if total_a is not None and total_b is not None:
        gaps = [abs(a - b) for a, b in zip(total_a, total_b)]
        index = max(range(len(gaps)), key=gaps.__getitem__)
        gap = gaps[index]
        if gap >= thresholds["investment_gap_min"]:
            yield _finding("finding.investment_overview", ids,
                           dict(resource=RESOURCES[index], amount=[total_a[index], total_b[index]],
                                gap=gap, scenario="amount_total"),
                           size=gap / thresholds["investment_gap_min"])


def _line_orders(rows: Sequence[Row], civ: str | None, catalog: Catalog) -> tuple[list[LineOrder], bool]:
    orders: list[LineOrder] = []
    known = True
    for row in rows:
        kind, ident = row["kind"], row["id"]
        if kind not in ("unit", "building"):
            continue
        name = resolve(catalog, kind, ident).name
        if kind == "building":
            if name is not None and LINE_BY_NAME.get(name) == "tower":
                orders.append(LineOrder(ident, "tower", row["t_ms"] / 1000, 1))
            continue
        if name in ECONOMIC_UNITS or (name in SUPPORT_UNITS and name != "Monk"):
            continue
        root = catalog.line_root(civ, ident)
        amount = row.get("amount", 1)
        if root is None or type(amount) is not int or amount < 1 or not name:
            known = False
            continue
        root_name = resolve(catalog, "unit", root).name
        line = LINE_BY_NAME.get(root_name or "", f"unit:{root}")
        orders.append(LineOrder(root, line, row["t_ms"] / 1000, amount))
    return orders, known


def _dominant(orders: Sequence[LineOrder]) -> tuple[str, int] | None:
    counts: Counter[str] = Counter()
    for row in orders:
        counts[row.line] += row.amount
    top = counts.most_common(2)
    if top and (len(top) == 1 or top[0][1] > top[1][1]):
        return top[0]
    return None


def _unlock(catalog: Catalog, civ: str | None, kind: str, ident: int) -> str | None:
    if catalog.tree_status(civ, kind, ident) not in _AVAILABLE:
        return None
    age = catalog.age(civ, kind, ident)
    return age if age in AGES else None


def _upgrade(p: Participant, age: str, span: Window, line: str, amount: int, catalog: Catalog,
             thresholds: Row) -> Candidate | None:
    rule = LINE_UPGRADES.get(line)
    stay = span[1] - span[0]
    if rule is None or amount < thresholds["line_units_min"] or stay < thresholds["line_upgrade_age_min_s"]:
        return None
    unlock = _unlock(catalog, p.civ, "tech", rule.tech_id)
    if unlock is None or AGES.index(unlock) > AGES.index(age):
        return None
    if resolve(catalog, "tech", rule.tech_id).name != rule.name:
        return None
    techs = {row["id"] for row in p.orders if row["kind"] == "tech"}
    if rule.tech_id in techs or None in techs:
        return None
    requirement = catalog.requires(p.civ, "tech", rule.tech_id)
    if not requirement or (requirement["kind"] == "tech" and requirement["id"] not in techs):
        return None
    return _finding("finding.line_upgrade_not_ordered", (p.player,),
                    dict(age=age, unlock_age=unlock, line=line, line_units=amount, tech_id=rule.tech_id,
                         age_time_s=stay, catalog_id=catalog.id, confirmed_error=False,
                         rule_source=rule.source, rule_status=rule.status),
                    t_s=span[0],
                    size=min(amount / thresholds["line_units_min"], stay / thresholds["line_upgrade_age_min_s"]))


def _counter_unit(catalog: Catalog, p: Participant, ident: int, root: int, t_s: float) -> tuple[int | None] | None:
    """Devuelve el requisito si la opción era accesible en el momento de la orden."""
    age = _unlock(catalog, p.civ, "unit", ident)
    if age is None or catalog.line_root(p.civ, ident) != root:
        return None
    start = p.start(age)
    if start is None or t_s < start:
        return None
    requirement = catalog.requires(p.civ, "unit", ident)
    if not requirement:
        return None
    tech_id = catalog.upgrade_tech(ident) if ident != root else (
        requirement["id"] if requirement["kind"] == "tech" else None
    )
    if tech_id is None:
        return (None,) if ident == root and catalog.tree_status(p.civ, "unit", ident) == "available" else None
    tech_age = _unlock(catalog, p.civ, "tech", tech_id)
    tech_start = p.start(tech_age) if tech_age is not None else None
    return (tech_id,) if tech_start is not None and tech_start <= t_s else None


def _counter(p: Participant, rival: Participant, age: str, span: Window, line: str, matchup: Matchup,
             catalog: Catalog) -> Candidate | None:
    rows, _ = _line_orders(_within(p.orders, span), p.civ, catalog)
    for row in sorted(rows, key=lambda item: (item.t_s, item.root)):
        if row.line == "tower":
            continue
        for option in matchup.options:
            compatible = [
                (ident, unlock[0]) for ident in option.unit_ids
                if (unlock := _counter_unit(catalog, p, ident, row.root, row.t_s)) is not None
            ]
            if compatible:
                return _finding("finding.counter_check", (p.player, rival.player),
                                dict(age=age, ages=[age], opposing_line=line, ordered_line=row.line,
                                     ordered_root_id=row.root, counter=option.id,
                                     options=[dict(unit_id=ident, required_tech_id=tech_id)
                                              for ident, tech_id in compatible],
                                     catalog_id=catalog.id, rule_source=option.source, rule_status=option.status),
                                t_s=row.t_s)
    return None


def _within(rows: Sequence[Row], span: Window) -> list[Row]:
    return [row for row in rows if span[0] <= row["t_ms"] / 1000 < span[1]]


def _military(p: Participant, responder: Participant | None, catalog: Catalog,
              thresholds: Row) -> Iterable[Candidate]:
    reported_upgrades = set()
    counter_checks: dict[tuple[str, str, int, str], Candidate] = {}
    for age in AGES:
        span = p.window(age)
        if span is None:
            continue
        rows, known = _line_orders(_within(p.orders, span), p.civ, catalog)
        if not known or (dominant := _dominant(rows)) is None:
            continue
        line, amount = dominant
        if line not in reported_upgrades:
            upgrade = _upgrade(p, age, span, line, amount, catalog, thresholds)
            if upgrade:
                reported_upgrades.add(line)
                yield upgrade
        if responder is not None and (matchup := COUNTERS.get(line)) is not None:
            if check := _counter(responder, p, age, span, line, matchup, catalog):
                params = check.finding["params"]
                key = (params["opposing_line"], params["ordered_line"], params["ordered_root_id"], params["counter"])
                # Cada llamada mantiene el mismo par de participantes y recorre las edades en orden.
                if earlier := counter_checks.get(key):
                    combined = earlier.finding["params"]
                    combined["ages"].append(age)
                    for option in params["options"]:
                        if option not in combined["options"]:
                            combined["options"].append(option)
                else:
                    counter_checks[key] = check
    yield from counter_checks.values()


def _comparable_idle(row, age: str) -> float | None:
    if not isinstance(row, Mapping) or row.get("comparable") is not True:
        return None
    idle = row.get("idle_s")
    if idle is None or age != _CASTLE:
        return idle
    count = row.get("n_tcs")
    return idle / max(count, 1) if count is not None else None


def _idle(p: Participant, rival: Participant | None, idle_tc: Mapping, thresholds: Row,
          limits: set[str]) -> Iterable[Candidate]:
    own = idle_tc.get(p.player) or {}
    opposing = (idle_tc.get(rival.player) or {}) if rival is not None else {}
    for age in AGES[:-1]:
        start = p.start(age)
        if start is None:
            continue
        idle = _comparable_idle(own.get(age), age)
        if idle is None:
            limits.add("idle_tc_not_comparable")
            continue
        other = None
        if rival is not None and rival.start(age) is not None:
            other = _comparable_idle(opposing.get(age), age)
            if other is None:
                limits.add("idle_tc_not_comparable")
        gap = round(idle - other, 3) if other is not None else None
        high = idle > thresholds["idle_tc_high_s"]
        larger = gap is not None and gap >= thresholds["idle_tc_gap_min_s"]
        if high or larger:
            players = (p.player, rival.player) if larger and rival is not None else (p.player,)
            yield _finding("finding.villager_production_gap", players,
                           dict(age=age, idle_tc_s=idle, opponent_idle_tc_s=other if larger else None,
                                gap_s=gap if larger else None, per_tc=age == _CASTLE),
                           t_s=start, size=max(idle / thresholds["idle_tc_high_s"] if high else 0,
                                               gap / thresholds["idle_tc_gap_min_s"] if larger else 0),
                           window=p.window(age))


def _recommend(candidate: Candidate, me: int, max_window: float) -> Iterable[Candidate]:
    finding = candidate.finding
    rule = RULES[finding["id"]]
    context = dict(finding_id=finding["id"], finding_players=finding["players"], **{
        key: finding["params"][key] for key in ("age", "line", "tech_id", "user_side")
        if key in finding["params"]
    })
    if finding["id"] == "finding.age_click_gap" and context.get("age") == _IMPERIAL:
        return
    items = []
    if candidate.window is not None and candidate.window[1] - candidate.window[0] <= max_window and (
        rule.review_window == "known_window"
        or (rule.review_window == "later_click" and context.get("user_side") == "later")
    ):
        start, end = candidate.window
        items.append(("recommendation.review_window", dict(context, t_start=start, t_end=end), start))
    if rule.practice_habit is not None and (
        rule.practice_habit != "keep_tc_queue" or context.get("age") in (_DARK, _FEUDAL)
    ):
        items.append(("recommendation.practice_habit", dict(context, habit=rule.practice_habit), finding["t_s"]))
    for id_, params, t_s in items:
        yield Candidate(dict(finding, id=id_, type=RULES[id_].type, players=[me], params=params, t_s=t_s),
                        candidate.size, None, actionable=True)


def _priority(candidate: Candidate, me: int | None) -> tuple:
    item = candidate.finding
    recommendation = item["type"] == "recommendation"
    original_type = RULES[item["params"]["finding_id"]].type if recommendation else item["type"]
    level = 2 if original_type == "hypothesis" else (0 if item["evidence"] == "observed" else 1)
    return (me is not None and me not in item["players"], level, -candidate.size, not candidate.actionable,
            item["t_s"] if item["t_s"] is not None else float("inf"), item["id"], tuple(item["players"]))


def review(facts: Mapping, *, thresholds: Mapping[str, float] | None = None) -> dict:
    """Proyecta un informe de solo lectura con hallazgos y recomendaciones versionados."""
    overrides = dict(thresholds or {})
    if unknown := overrides.keys() - DEFAULT_THRESHOLDS.keys():
        raise ValueError(f"Umbrales desconocidos: {', '.join(sorted(unknown))}")
    effective = DEFAULT_THRESHOLDS | overrides
    for name, value in effective.items():
        if type(value) not in (float, int) or not isfinite(value) or value <= 0:
            raise ValueError(f"El umbral {name} debe ser positivo y finito")

    ages = facts.get("ages") or {}
    by_player: dict[int, list[Row]] = defaultdict(list)
    for order in facts.get("orders") or ():
        by_player[order["player"]].append(order)
    participants = [Participant(item["player"], item.get("civ"), item.get("team"),
                                ages.get(item["player"]) or {}, by_player[item["player"]], facts.get("duration_s"))
                    for item in sorted(facts.get("players") or (), key=lambda item: item["player"])]
    by_id = {p.player: p for p in participants}
    me = facts.get("me")
    own = by_id.get(me) if me is not None else None
    me = own.player if own is not None else None
    pair = len(participants) == 2 and not (
        participants[0].team is not None and participants[0].team == participants[1].team
    )
    duel = pair and facts.get("duel_confirmed") is True
    strategy = facts.get("strategy") or {}
    investment = facts.get("investment") or {}
    catalog = facts.get("catalog")
    if facts.get("catalog_state") != "ok" or catalog is None or catalog.schema < 3:
        catalog = None
    reads = _strategy(strategy, set(by_id))
    limits = {"orders_not_execution", "civ_specific_rules_not_modelled"}
    limits.update(strategy.get("limits") or ())
    if not reads:
        limits.add("strategy_unavailable")
    if investment.get("status") != "ok":
        limits.add("investment_unavailable")
    if catalog is None:
        limits.add("catalog_unavailable")
    if not any(p.orders or any(p.time(age) is not None or p.time(age, "click_s") is not None for age in AGES)
               for p in participants):
        state = "insufficient"
    elif not reads or investment.get("status") != "ok" or catalog is None:
        state = "limited"
    else:
        state = "ready"

    candidates = [_finding("finding.strategy_read", (item["player"],), {
        key: value for key, value in item.items() if key != "player"
    }) for item in reads]
    for p in ([own] if own is not None else participants):
        candidates.extend(_timings(p))
    if pair and (duel or own is not None):
        candidates.extend(_click_gaps(participants, {item["player"]: item for item in reads},
                                      effective["age_gap_min_s"], me))
    if duel and investment.get("status") == "ok":
        candidates.extend(_investment(participants, investment, me, effective, limits))
    others = {p.player: next(other for other in participants if other.player != p.player)
              for p in participants} if duel else {}
    if catalog is not None:
        for p in participants:
            responder = others.get(p.player) if me != p.player else None
            candidates.extend(_military(p, responder, catalog, effective))
    if own is not None:
        candidates.extend(_idle(own, others.get(own.player), facts.get("idle_tc") or {}, effective, limits))
        recommendations = []
        for index, candidate in enumerate(candidates):
            if own.player not in candidate.finding["players"]:
                continue
            if actions := list(_recommend(candidate, own.player, effective["review_window_max_s"])):
                candidates[index] = candidate._replace(actionable=True)
                recommendations.extend(actions)
        candidates.extend(recommendations)

    findings: list[dict[str, Any]] = [dict(item.finding, priority=index) for index, item in enumerate(
        sorted(candidates, key=lambda candidate: _priority(candidate, me)), 1
    )]
    headline = [item["priority"] for item in findings if RULES[item["id"]].headline
                and not (item["id"] == "finding.age_click_gap" and item["params"]["age"] == _IMPERIAL)][:3]
    practice_by_source: dict[str, int] = {}
    for item in findings:
        if item["type"] == "recommendation":
            practice_by_source.setdefault(item["params"]["finding_id"], item["priority"])
            if len(practice_by_source) == 2:
                break
    return dict(review_algorithm_version=REVIEW_ALGORITHM_VERSION, review_rules_version=REVIEW_RULES_VERSION,
                thresholds=effective, state=state, strategy=reads, findings=findings,
                headline=headline if own is not None or pair else [],
                practice=list(practice_by_source.values()), limits=sorted(limits))
