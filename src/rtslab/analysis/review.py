"""Interpreta las señales de una partida a partir de hechos neutrales."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from math import isfinite, nextafter
from typing import Any, NamedTuple

from rtslab.knowledge.availability import resolve as resolve_availability, unit_in_tree, unlock_age
from rtslab.knowledge.catalog import EXTENDED_SCHEMA, Catalog
from rtslab.knowledge.names import resolve, upgraded_units

from .civ_effects import COMBAT_KINDS, Effect, effects_extended, value_at
from .counters import (ALREADY_ANSWERS, COUNTERS, LINE_BY_NAME, LINE_UPGRADES, MILITARY_UPGRADES,
                       PROGRESSION_FOCUS, Matchup)
from .investment import AGE_UP_TECHS, AGES, ECONOMIC_UNITS, RESOURCES, SUPPORT_UNITS
from .review_rules import (DEFAULT_THRESHOLDS, MAX_FINDING_SIZE, OPENING_FAMILIES, REVIEW_RULES_VERSION,
                           RULES, AgeBasis, Checks, MatchupStatus)
from .strategy_coherence import evaluate_coherence
from .strategy_rules import LEVELS


from .age_estimate import IDLE_ESTIMATED_BOUNDARY_ISSUE

REVIEW_ALGORITHM_VERSION = 12
_DARK, _FEUDAL, _CASTLE, _IMPERIAL = AGES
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
    unit_id: int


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

    def age_pending(self, age: str) -> bool:
        return any(self.ages.get(later) for later in AGES[AGES.index(age):])

    def with_age_bounds(self, bound: str) -> tuple["Participant", set[str]]:
        ages = dict(self.ages)
        estimated = set()
        for age, row in self.ages.items():
            if row.get("arrival_s") is None and (time := (row.get("arrival_est_s") or {}).get(bound)) is not None:
                ages[age] = dict(row, arrival_s=time)
                estimated.add(age)
        return self._replace(ages=ages), estimated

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
             size: float = 0, window: Window | None = None, verdict: str | None = None,
             evidence: str | None = None) -> Candidate:
    rule = RULES[id_]
    return Candidate(dict(id=id_, type=rule.type, players=list(players), params=params,
                          evidence=evidence or rule.evidence, sources=list(rule.sources), section=rule.section, t_s=t_s,
                          verdict=verdict or rule.verdict, theme=rule.theme),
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


def _opening_family(item: Row) -> str | None:
    opening = item.get("opening") or {}
    labels = opening.get("labels") or []
    if opening.get("status") == "classified" and len(labels) == 1:
        return OPENING_FAMILIES.get(labels[0]["id"])
    return None


def comparable_openings(left: Row, right: Row, age: str) -> bool:
    """Exige dos lecturas S1 unívocas de la misma familia."""
    first, second = _opening_family(left), _opening_family(right)
    return age in AGES[1:] and first is not None and first == second


def _timings(p: Participant, limits: set[str]) -> Iterable[Candidate]:
    for age in AGES:
        click, arrival = p.time(age, "click_s"), p.time(age)
        if click is not None or arrival is not None:
            params: dict[str, Any] = dict(age=age, click_s=click, arrival_s=arrival)
            evidence = None
            if click is not None and arrival is None and (estimate := p.ages[age].get("arrival_est_s")):
                params.update(arrival_est_s=[estimate["lo"], estimate["hi"]], arrival_basis="estimated")
                evidence = "estimated"
                limits.add("age_arrivals_estimated")
            yield _finding("finding.age_timing", (p.player,), params,
                           t_s=click if click is not None else arrival, evidence=evidence)


def _villagers_at(p: Participant, click: float, catalog: Catalog | None) -> int | None:
    count = 0
    for row in p.orders:
        if row["t_ms"] / 1000 >= click:
            break
        if row["kind"] != "unit":
            continue
        name = resolve(catalog, "unit", row["id"]).name
        if name is None:
            return None
        if name == "Villager":
            if (amount := _amount(row)) is None:
                return None
            count += amount
    return count


def _click_gaps(pair: Sequence[Participant], reads: Mapping[int, Row], minimum: float, me: int | None,
                catalog: Catalog | None, orders_known: bool, checks: Checks) -> Iterable[Candidate]:
    rule = "finding.age_click_gap"
    a, b = pair
    for age in AGES[1:]:
        if not comparable_openings(reads.get(a.player, {}), reads.get(b.player, {}), age):
            if any(first is None for first in (_opening_family(reads.get(a.player, {})),
                                                _opening_family(reads.get(b.player, {})))):
                checks.record(rule, "insufficient")
            continue
        first, second = a.time(age, "click_s"), b.time(age, "click_s")
        if first is None or second is None:
            if a.age_pending(age) or b.age_pending(age):
                checks.record(rule, "insufficient")
            continue
        gap = round(abs(first - second), 3)
        if gap < minimum:
            checks.record(rule, "clear")
        if gap >= minimum:
            earlier, later = sorted((first, second))
            own_click = first if me == a.player else second if me == b.player else None
            user_side = None if own_click is None else ("earlier" if own_click == earlier else "later")
            villagers = [_villagers_at(a, first, catalog), _villagers_at(b, second, catalog)]
            if not orders_known:
                villagers = [None, None]
            own, rival = villagers if me == a.player else villagers[::-1]
            verdict = "context"
            if own is not None and rival is not None:
                checks.record(rule, "clear")
                if user_side == "earlier" and own >= rival:
                    verdict = "strength"
                elif user_side == "later" and own <= rival:
                    verdict = "improvement"
            else:
                checks.record(rule, "insufficient")
            candidate = _finding(rule, (a.player, b.player),
                           dict(age=age, click_s=[first, second], gap_s=gap, user_side=user_side,
                                villagers_at_click=villagers, civ_bonuses_unmodelled=True),
                           t_s=earlier, size=gap / minimum, window=(earlier, later), verdict=verdict)
            if age == _IMPERIAL:
                candidate.finding["type"] = "fact"
            yield candidate


def _amount(row: Row) -> int | None:
    amount = row.get("amount", 1)
    return amount if type(amount) is int and amount > 0 else None


def _military_unit(name: str | None) -> bool | None:
    return None if name is None else name not in ECONOMIC_UNITS and name not in SUPPORT_UNITS


class TimedOrder(NamedTuple):
    kind: str
    id: int
    name: str
    t_s: float
    amount: int


def _first_age_order(p: Participant, age: str, catalog: Catalog) -> tuple[TimedOrder | None, bool]:
    arrival = p.time(age)
    if arrival is None:
        return None, False
    for row in p.orders:
        t_s = row["t_ms"] / 1000
        if t_s < arrival or (p.duration_s is not None and t_s > p.duration_s):
            continue
        kind, ident = row["kind"], row["id"]
        name = resolve(catalog, kind, ident).name
        if name in AGE_UP_TECHS or name in {"Villager", "House"}:
            continue
        unlock = catalog.age(p.civ, kind, ident)
        tc = name == "Town Center" and age in (_CASTLE, _IMPERIAL)
        if not tc and unlock not in AGES:
            return None, False
        if tc or unlock == age:
            if name is None or ident is None:
                return None, False
            return TimedOrder(kind, ident, name, t_s, _amount(row) or 1), True
    return None, True


def _age_followthrough(p: Participant, rival: Participant | None, catalog: Catalog,
                       thresholds: Row, checks: Checks) -> Iterable[Candidate]:
    rule = "finding.age_followthrough"
    if p.duration_s is None or catalog.lines(p.civ) is None:
        checks.record(rule, "insufficient")
        return
    fast, slow = thresholds["age_use_fast_s"], thresholds["age_use_slow_s"]
    for age in AGES[1:]:
        arrival = p.time(age)
        if arrival is None or arrival > p.duration_s:
            if arrival is None and p.age_pending(age):
                checks.record(rule, "insufficient", "improvement")
                if age != _FEUDAL:
                    checks.record(rule, "insufficient", "strength")
            continue
        first, known = _first_age_order(p, age, catalog)
        if not known:
            checks.record(rule, "insufficient", "improvement")
            if age != _FEUDAL:
                checks.record(rule, "insufficient", "strength")
            continue
        elapsed = round(p.duration_s - arrival, 3)
        delay = round(first.t_s - arrival, 3) if first is not None else None
        if delay is not None or elapsed >= slow:
            checks.record(rule, "clear", "improvement")
        if age != _FEUDAL and (delay is not None or elapsed >= fast):
            checks.record(rule, "clear", "strength")
        if delay is not None and delay <= fast and age != _FEUDAL:
            verdict, size = "strength", 1 + (fast - delay) / fast
        elif (elapsed if delay is None else delay) >= slow:
            verdict, size = "improvement", (elapsed if delay is None else delay) / slow
        else:
            continue
        other_delay = None
        if rival is not None and (other_arrival := rival.time(age)) is not None:
            other, _ = _first_age_order(rival, age, catalog)
            if other is not None:
                other_delay = round(other.t_s - other_arrival, 3)
        yield _finding(rule, (p.player,),
                       dict(age=age, arrival_s=arrival, delay_s=delay, elapsed_s=elapsed,
                            first_kind=first.kind if first else None, first_id=first.id if first else None,
                            first_name=first.name if first else None, rival_delay_s=other_delay),
                       t_s=arrival, size=size, verdict=verdict)


def _window_use(p: Participant, age: str, span: Window, catalog: Catalog) -> tuple[str, list[dict]] | None:
    military, expansion = [], []
    uncertain = False
    for row in _within(p.orders, span):
        kind, ident = row["kind"], row["id"]
        name = resolve(catalog, kind, ident).name
        amount = _amount(row) if kind == "unit" else 1
        if kind == "building":
            if name == "Town Center":
                expansion.append(dict(t_s=row["t_ms"] / 1000, name=name, amount=1))
            uncertain |= name is None
            continue
        if kind == "unit":
            relevant = _military_unit(name)
        elif kind == "tech":
            relevant = name is None or name in MILITARY_UPGRADES or any(
                _military_unit(resolve(catalog, "unit", unit).name) is not False
                for unit in (upgraded_units(catalog, ident) if ident is not None else ())
            )
        else:
            continue
        if relevant is False:
            continue
        unlock = catalog.age(p.civ, kind, ident)
        if unlock in AGES and unlock != age:
            continue
        if name is None or unlock is None or amount is None:
            uncertain = True
        elif unlock == age:
            military.append(dict(t_s=row["t_ms"] / 1000, name=name, amount=amount))
    if military:
        return "military", military
    if uncertain:
        return None
    return ("expansion", expansion) if expansion else ("none", [])


def _age_windows(pair: Sequence[Participant], me: int | None, catalog: Catalog,
                 thresholds: Row, descriptions: Sequence[Effect], checks: Checks) -> Iterable[Candidate]:
    rule = "finding.age_window"
    a, b = pair
    for age in AGES[1:]:
        first, second = a.time(age), b.time(age)
        if first is None or second is None:
            own = a if a.player == me else b
            rival = b if own is a else a
            if own.age_pending(age) and rival.age_pending(age):
                checks.record(rule, "insufficient", "strength")
                if age != _FEUDAL:
                    checks.record(rule, "insufficient", "improvement")
            continue
        earlier, later = (a, b) if first <= second else (b, a)
        span = min(first, second), max(first, second)
        gap = round(span[1] - span[0], 3)
        if gap < thresholds["age_window_min_s"]:
            continue
        subject = me == earlier.player
        if catalog.lines(earlier.civ) is None:
            if subject:
                checks.record(rule, "insufficient", "strength")
                if age != _FEUDAL and gap >= thresholds["age_window_idle_min_s"]:
                    checks.record(rule, "insufficient", "improvement")
            continue
        classified = _window_use(earlier, age, span, catalog)
        if classified is None:
            if subject:
                checks.record(rule, "insufficient", "strength")
                if age != _FEUDAL and gap >= thresholds["age_window_idle_min_s"]:
                    checks.record(rule, "insufficient", "improvement")
            continue
        use, orders = classified
        user_side = None if me is None else ("earlier" if me == earlier.player else "later")
        verdict = "context"
        if user_side == "earlier":
            checks.record(rule, "clear", "strength")
            if age != _FEUDAL and gap >= thresholds["age_window_idle_min_s"]:
                checks.record(rule, "clear", "improvement")
            if use == "military":
                verdict = "strength"
            elif use == "none":
                if age == _FEUDAL or gap < thresholds["age_window_idle_min_s"]:
                    continue
                verdict = "improvement"
        minimum = thresholds["age_window_idle_min_s" if verdict == "improvement" else "age_window_min_s"]
        params: dict[str, Any] = dict(age=age, start_s=span[0], end_s=span[1], gap_s=gap, user_side=user_side,
                      use=use, orders=orders[:4])
        if verdict == "improvement":
            params["tree_options"] = _tree_options(earlier, age, span, catalog, descriptions)
            params["instead"] = _instead(earlier, span, catalog)
        yield _finding(rule, (a.player, b.player), params,
                       t_s=span[0], size=gap / minimum, window=span, verdict=verdict)


def _first_military(p: Participant, catalog: Catalog | None) -> TimedOrder | None:
    for row in p.orders:
        if row["kind"] != "unit":
            continue
        ident = row["id"]
        name = resolve(catalog, "unit", ident).name
        if _military_unit(name) is False:
            continue
        amount = _amount(row)
        if ident is None or name is None or amount is None:
            return None
        return TimedOrder("unit", ident, name, row["t_ms"] / 1000, amount)
    return None


def _early_military_gap(pair: Sequence[Participant], me: int | None, catalog: Catalog | None,
                        reads: Mapping[int, Row], minimum: float, checks: Checks, complete: bool) -> Iterable[Candidate]:
    rule = "finding.early_military_gap"
    a, b = pair
    if a.time(_FEUDAL) is None or b.time(_FEUDAL) is None:
        if not complete or (a.age_pending(_FEUDAL) and b.age_pending(_FEUDAL)):
            checks.record(rule, "insufficient")
        return
    first, second = _first_military(a, catalog), _first_military(b, catalog)
    if first is None or second is None:
        if not complete or any(_military_unit(resolve(catalog, "unit", row["id"]).name) is not False
                               for p, first_order in ((a, first), (b, second)) if first_order is None
                               for row in p.orders if row["kind"] == "unit"):
            checks.record(rule, "insufficient")
        return
    own = None if me is None else (a if a.player == me else b)
    fast_castle = me is not None and _opening_family(reads.get(me, {})) == "fast_castle"
    feudal_game = own is not None and own.time(_CASTLE) is None and own.time(_CASTLE, "click_s") is None
    if feudal_game and not fast_castle:
        checks.record(rule, "clear")
    gap = round(abs(first.t_s - second.t_s), 3)
    if gap < minimum:
        return
    start, end = sorted((first.t_s, second.t_s))
    user_side = None if me is None else ("earlier" if (a.player == me) == (first.t_s == start) else "later")
    yield _finding(rule, (a.player, b.player),
                   dict(first_s=[first.t_s, second.t_s], first_name=[first.name, second.name],
                        gap_s=gap, user_side=user_side),
                   t_s=start, size=gap / minimum,
                   verdict="improvement" if user_side == "later" and feudal_game and not fast_castle else "context")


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


def _line_root(catalog: Catalog, civ: str | None, ident: int | None) -> int | None:
    root = catalog.line_root(civ, ident)
    if root is None and civ is not None and ident is not None:
        return catalog.line_root(civ, unit_in_tree(catalog, civ, ident))
    return root


def _line_orders(rows: Sequence[Row], civ: str | None, catalog: Catalog, *,
                 include_support: bool = False, require_amount: bool = False) -> tuple[list[LineOrder], bool]:
    orders: list[LineOrder] = []
    known = True
    for row in rows:
        kind, ident = row["kind"], row["id"]
        if kind != "unit":
            continue
        name = resolve(catalog, kind, ident).name
        if name in ECONOMIC_UNITS or (name in SUPPORT_UNITS and not include_support):
            continue
        root = _line_root(catalog, civ, ident)
        amount = _amount(row)
        if ident is None or root is None or amount is None or not name or (require_amount and "amount" not in row):
            known = False
            continue
        root_name = resolve(catalog, "unit", root).name
        line = LINE_BY_NAME.get(root_name or "", f"unit:{root}")
        orders.append(LineOrder(root, line, row["t_ms"] / 1000, amount, ident))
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
    age = unlock_age(catalog, civ, kind, ident)
    return age if age in AGES else None


def _key_upgrades(line: str, catalog: Catalog) -> list[int]:
    ids = []
    for rule in LINE_UPGRADES.get(line, ()):
        matches = catalog.named_ids("tech", rule.name)
        if len(matches) == 1:
            ids.append(matches[0])
    return ids


def _tech_orders(p: Participant) -> dict[int | None, list[float]]:
    ordered: dict[int | None, list[float]] = defaultdict(list)
    for row in p.orders:
        if row["kind"] == "tech":
            ordered[row["id"]].append(row["t_ms"] / 1000)
    return ordered


def _next_upgrade(line: str, rows: Sequence[LineOrder], catalog: Catalog, civ: str | None,
                  techs: Mapping[int | None, list[float]], end: float) -> int | None:
    roots = {row.root for row in rows if row.line == line}
    if len(roots) != 1:
        return None
    for _, unit in (catalog.lines(civ) or {}).get(next(iter(roots)), ()):
        tech = catalog.upgrade_tech(unit)
        if tech is None:
            return None
        if tech not in techs or techs[tech][0] >= end:
            return tech
    return None


def _upgrade_candidates(line: str, rows: Sequence[LineOrder], catalog: Catalog, civ: str | None,
                        keys: list[int], techs: Mapping[int | None, list[float]],
                        end: float) -> tuple[list[int], list[int]]:
    next_step = _next_upgrade(line, rows, catalog, civ, techs, end)
    # Una mejora ordenada al comienzo del tramo puede ser su último paso observado.
    roots = {row.root for row in rows if row.line == line}
    step_techs = [tech for root in sorted(roots) for _, unit in (catalog.lines(civ) or {}).get(root, ())
                  if (tech := catalog.upgrade_tech(unit)) is not None]
    upgrades = list(dict.fromkeys(([next_step] if next_step is not None else []) + keys))
    return step_techs + keys, upgrades


def _tech_requirement(catalog: Catalog, civ: str | None, tech: int) -> Row | None:
    requirement = catalog.requires(civ, "tech", tech)
    if requirement is not None or civ is None:
        return requirement
    availability = resolve_availability(catalog, civ, "tech", tech)
    if availability.via != "unit_upgrade":
        return None
    target = unit_in_tree(catalog, civ, int(availability.notes[0].removeprefix("unit:")))
    for root, steps in (catalog.lines(civ) or {}).items():
        for index, (_, unit) in enumerate(steps):
            if unit == target:
                if index == 0:
                    return dict(kind="unit", id=root)
                prior = catalog.upgrade_tech(steps[index - 1][1])
                return dict(kind="tech", id=prior) if prior is not None else None
    return catalog.requires(civ, "unit", target) if target is not None else None


def _missing_upgrade(p: Participant, age: str, span: Window, line: str, amount: int, catalog: Catalog,
                     thresholds: Row, upgrades: Sequence[int],
                      techs: Mapping[int | None, list[float]], checks: Checks) -> Candidate | None:
    rule = "finding.line_upgrade_not_ordered"
    stay = span[1] - span[0]
    if stay < thresholds["line_upgrade_age_min_s"]:
        return None
    if None in techs:
        checks.record(rule, "insufficient")
        return None
    missing = []
    for tech in upgrades:
        unlock = _unlock(catalog, p.civ, "tech", tech)
        if unlock is None:
            if p.civ is None or resolve_availability(catalog, p.civ, "tech", tech).state != "not_in_tree":
                checks.record(rule, "insufficient")
            continue
        if AGES.index(unlock) > AGES.index(age):
            continue
        if p.start(unlock) is None:
            checks.record(rule, "insufficient")
            continue
        requirement = _tech_requirement(catalog, p.civ, tech)
        if not requirement or not _known_requirement(catalog, p, requirement, span[1]):
            checks.record(rule, "insufficient")
            continue
        if requirement["kind"] == "tech":
            prior_orders = techs.get(requirement["id"])
            if not prior_orders or prior_orders[0] >= span[1]:
                continue
        if (name := resolve(catalog, "tech", tech).name) is None:
            checks.record(rule, "insufficient")
            continue
        checks.record(rule, "clear")
        if tech not in techs:
            missing.append(dict(tech_id=tech, tech_name=name, unlock_age=unlock))
    if not missing:
        return None
    return _finding(rule, (p.player,),
                    dict(age=age, start_s=span[0], end_s=span[1], line=line, line_units=amount,
                         missing=missing[:3], age_time_s=stay, catalog_id=catalog.id, confirmed_error=False,
                         rule_status="hypothesis"),
                    t_s=span[0],
                    size=min(amount / thresholds["line_units_min"], stay / thresholds["line_upgrade_age_min_s"]))


def _on_time_upgrade(p: Participant, age: str, line: str, amount: int, catalog: Catalog,
                     thresholds: Row, upgrades: Sequence[int],
                      techs: Mapping[int | None, list[float]], checks: Checks) -> Candidate | None:
    rule = "finding.line_upgrade_on_time"
    timed = []
    if None in techs:
        checks.record(rule, "insufficient")
    for tech in upgrades:
        unlock = _unlock(catalog, p.civ, "tech", tech)
        orders = techs.get(tech)
        if unlock is None:
            if orders:
                checks.record(rule, "insufficient")
            continue
        if AGES.index(unlock) > AGES.index(age):
            continue
        if (arrival := p.start(unlock)) is None:
            checks.record(rule, "insufficient")
            continue
        name = resolve(catalog, "tech", tech).name
        if name is None:
            checks.record(rule, "insufficient")
            continue
        checks.record(rule, "clear")
        for ordered in orders or ():
            delay = round(ordered - arrival, 3)
            if 0 <= delay <= thresholds["upgrade_on_time_s"]:
                timed.append((delay, ordered, tech, unlock, name))
                break
    if not timed:
        return None
    delay, ordered, tech, unlock, name = min(timed)
    return _finding(rule, (p.player,),
                    dict(line=line, line_units=amount, tech_id=tech, tech_name=name,
                         age=unlock, ordered_s=ordered, after_arrival_s=delay),
                    t_s=ordered, size=amount / thresholds["line_units_min"])


def _requirement_age(catalog: Catalog, civ: str | None, kind: str, ident: int) -> str | None:
    return catalog.age(civ, kind, ident) if kind == "building" else _unlock(catalog, civ, kind, ident)


def _known_requirement(catalog: Catalog, p: Participant, requirement: Row, t_s: float) -> bool:
    kind, ident = requirement.get("kind"), requirement.get("id")
    if kind not in ("building", "unit", "tech") or type(ident) is not int or ident <= 0:
        return False
    if kind == "building" and catalog.tree_status(p.civ, kind, ident) == "not_available":
        return False
    age = _requirement_age(catalog, p.civ, kind, ident)
    if age not in AGES:
        return kind == "building" and catalog.fact(kind, ident, "name").value is not None
    start = p.start(age)
    return start is not None and start <= t_s


def _tech_access(catalog: Catalog, p: Participant, tech: int, t_s: float) -> str | None:
    age = _unlock(catalog, p.civ, "tech", tech)
    if age is None or (start := p.start(age)) is None or start > t_s:
        return None
    seen = {tech}
    requirement = _tech_requirement(catalog, p.civ, tech)
    while requirement:
        if requirement["kind"] != "tech":
            return age if _known_requirement(catalog, p, requirement, t_s) else None
        prior = requirement["id"]
        if prior in seen or not _known_requirement(catalog, p, requirement, t_s):
            break
        seen.add(prior)
        prior_age = _unlock(catalog, p.civ, "tech", prior)
        if prior_age is None:
            break
        age = max(age, prior_age, key=AGES.index)
        requirement = _tech_requirement(catalog, p.civ, prior)
    return None


def _unit_access(catalog: Catalog, p: Participant, ident: int, t_s: float) -> tuple[str, int | None] | None:
    """Desbloqueo del árbol, incluida la investigación que habilita la variante."""
    if p.civ is None or (tree_id := unit_in_tree(catalog, p.civ, ident)) is None:
        return None
    age = _unlock(catalog, p.civ, "unit", ident)
    ident = tree_id
    root = catalog.line_root(p.civ, ident)
    if age is None or root is None:
        return None
    start = p.start(age)
    if start is None or t_s < start:
        return None
    requirement = catalog.requires(p.civ, "unit", ident)
    if requirement and not _known_requirement(catalog, p, requirement, t_s):
        return None
    tech_id = catalog.upgrade_tech(ident) if ident != root else (
        requirement["id"] if requirement and requirement["kind"] == "tech" else None
    )
    if tech_id is None:
        return (age, None) if ident == root and requirement else None
    tech_age = _tech_access(catalog, p, tech_id, t_s)
    return (max(age, tech_age, key=AGES.index), tech_id) if tech_age is not None else None


def _counter(p: Participant, rival: Participant, age: str, span: Window, line: str, matchup: Matchup,
              catalog: Catalog) -> Candidate | None:
    if p.civ is None:
        return None
    rows, _ = _line_orders(_within(p.orders, span), p.civ, catalog, include_support=True)
    for row in sorted(rows, key=lambda item: (item.t_s, item.root)):
        for option in matchup.options:
            compatible = [
                dict(unit_id=ident, unit_name=resolve(catalog, "unit", ident).name,
                     required_tech_id=unlock[1], required_tech_name=resolve(catalog, "tech", unlock[1]).name)
                for ident in option.unit_ids
                if catalog.line_root(p.civ, unit_in_tree(catalog, p.civ, ident)) == row.root
                and (unlock := _unit_access(catalog, p, ident, row.t_s)) is not None
            ]
            if compatible:
                return _finding("finding.counter_check", (p.player, rival.player),
                                dict(age=age, ages=[age], opposing_line=line, ordered_line=row.line,
                                     ordered_root_id=row.root, ordered_root_name=resolve(catalog, "unit", row.root).name,
                                     counter=option.id, options=compatible,
                                     catalog_id=catalog.id, rule_source=option.source, rule_status=option.status),
                                 t_s=row.t_s)
    return None


def _within(rows: Sequence[Row], span: Window) -> list[Row]:
    return [row for row in rows if span[0] <= row["t_ms"] / 1000 < span[1]]


def _instead(p: Participant, span: Window, catalog: Catalog) -> dict:
    units: Counter[str] = Counter()
    techs: dict[str, None] = {}
    town_centers = 0
    for row in _within(p.orders, span):
        kind = row["kind"]
        if (name := resolve(catalog, kind, row["id"]).name) is None:
            continue
        if kind == "unit" and "amount" in row and (amount := _amount(row)) is not None:
            units[name] += amount
        elif kind == "tech":
            techs[name] = None
        elif kind == "building" and name == "Town Center":
            town_centers += 1
    return dict(units=[dict(name=name, amount=amount) for name, amount in units.most_common(4)],
                techs=list(techs)[:4], town_centers=town_centers)


def _combat_effects(descriptions: Sequence[Effect]) -> list[Effect]:
    return [effect for effect in descriptions if effect["kind"] in COMBAT_KINDS and effect["versus"] is None]


def _unit_option(p: Participant, catalog: Catalog, ident: int, t_s: float, age: str | None,
                 descriptions: Sequence[Effect]) -> dict | None:
    if (access := _unit_access(catalog, p, ident, t_s)) is None:
        return None
    unlock, tech = access
    name = resolve(catalog, "unit", ident).name
    required_name = resolve(catalog, "tech", tech).name
    if name is None or (tech is not None and required_name is None):
        return None
    bonuses = [dict(kind=effect["kind"], damage=effect["damage"], value=value, target_text=effect["target_text"])
               for effect in descriptions if ident in effect["unit_ids"] and age is not None
               and (value := value_at(effect, age)) is not None]
    return dict(unit_id=ident, unit_name=name, required_tech_name=required_name, age=unlock, civ_effects=bonuses)


def _tree_options(p: Participant, age: str, span: Window, catalog: Catalog,
                  descriptions: Sequence[Effect]) -> list[dict]:
    if p.civ is None:
        return []
    ordered = {unit_in_tree(catalog, p.civ, row["id"]) for row in _within(p.orders, span)
               if row["kind"] == "unit" and row["id"] is not None}
    options = []
    for ident in map(int, catalog.data["entities"]["unit"]):
        if ident in ordered or unit_in_tree(catalog, p.civ, ident) != ident:
            continue
        if not _military_unit(resolve(catalog, "unit", ident).name):
            continue
        option = _unit_option(p, catalog, ident, span[0], age, descriptions)
        if option is not None and AGES.index(option["age"]) <= AGES.index(age):
            options.append(option)
    return sorted(options, key=lambda item: (not item["civ_effects"], AGES.index(item["age"]), item["unit_id"]))[:4]


def _requirement_times(catalog: Catalog, p: Participant, requirement: Row | None,
                       techs: Mapping[int | None, list[float]]) -> tuple[list[float], set[str]] | None:
    """Acota requisitos del árbol con edades y primeras órdenes de investigación."""
    times: list[float] = []
    ages: set[str] = set()
    seen: set[int] = set()
    while requirement:
        kind, ident = requirement.get("kind"), requirement.get("id")
        if kind not in ("building", "unit", "tech") or type(ident) is not int or ident <= 0:
            return None
        age = catalog.age(p.civ, kind, ident) if kind == "building" else _unlock(catalog, p.civ, kind, ident)
        if age in AGES:
            if (arrival := p.start(age)) is None:
                return None
            ages.add(age)
            times.append(arrival)
        if kind != "tech":
            # Los requisitos de edificio/unidad representan enlaces del árbol.
            if not _known_requirement(catalog, p, requirement, float("inf")):
                return None
            return times, ages
        if ident in seen or not (ordered := techs.get(ident)):
            return None
        seen.add(ident)
        times.append(ordered[0])
        requirement = _tech_requirement(catalog, p.civ, ident)
    return None


def _threshold_time(rows: Sequence[LineOrder], minimum: float) -> float | None:
    count = 0
    for row in rows:
        count += row.amount
        if count >= minimum:
            return row.t_s
    return None


def _late_upgrades(p: Participant, catalog: Catalog, thresholds: Row, checks: Checks) -> Iterable[Candidate]:
    rule = "finding.line_upgrade_late"
    rows, known = _line_orders(p.orders, p.civ, catalog, require_amount=True)
    techs = _tech_orders(p)
    if not known or None in techs or p.duration_s is None:
        checks.record(rule, "insufficient")
        return
    timed, estimated = p.with_age_bounds("hi")
    groups: dict[str, list[LineOrder]] = defaultdict(list)
    for row in rows:
        if row.t_s <= p.duration_s:
            groups[row.line].append(row)
    minimum = thresholds["line_units_min"]
    for line, units in groups.items():
        tree = catalog.lines(p.civ) or {}
        steps = {tech: root for root in sorted({row.root for row in units}) for _, unit in tree.get(root, ())
                 if (tech := catalog.upgrade_tech(unit)) is not None}
        late = []
        for tech in dict.fromkeys([*steps, *_key_upgrades(line, catalog)]):
            if not (orders := techs.get(tech)):
                continue
            # La mejora de una unidad solo concierne a esa unidad; una de la línea (Forging), a todas.
            affected = [row for row in units if tech not in steps or row.root == steps[tech]]
            if (established := _threshold_time(affected, minimum)) is None:
                continue
            ordered = orders[0]
            age = _unlock(catalog, p.civ, "tech", tech)
            name = resolve(catalog, "tech", tech).name
            requirements = _requirement_times(catalog, timed, _tech_requirement(catalog, p.civ, tech), techs)
            if (age is None or (arrival := timed.start(age)) is None or name is None or requirements is None
                    or ordered > p.duration_s):
                checks.record(rule, "insufficient")
                continue
            times, ages = requirements
            relevant = max(established, arrival, *times)
            delay = round(ordered - relevant, 3)
            meanwhile = sum(row.amount for row in affected if relevant < row.t_s < ordered)
            checks.record(rule, "clear")
            if delay <= thresholds["upgrade_late_s"] or meanwhile < minimum:
                continue
            basis = "estimated" if estimated.intersection(ages | {age}) else "observed"
            tech_names = list(dict.fromkeys(
                other for row in _within(p.orders, (relevant, ordered))
                if row["kind"] == "tech" and row["id"] != tech and row["t_ms"] / 1000 > relevant
                and (other := resolve(catalog, "tech", row["id"]).name) is not None
            ))[:4]
            late.append(_finding(rule, (p.player,),
                                 dict(line=line, tech_id=tech, tech_name=name, age=age, relevant_s=relevant,
                                      ordered_s=ordered, delay_s=delay, units_meanwhile=meanwhile,
                                      start_s=relevant, end_s=ordered, techs_meanwhile=tech_names, age_basis=basis),
                                 t_s=ordered, size=meanwhile / minimum, window=(relevant, ordered), evidence=basis))
        if late:
            yield max(late, key=lambda item: item.finding["params"]["units_meanwhile"])


def _timed_counter_options(p: Participant, matchup: Matchup, threat: float, catalog: Catalog,
                           descriptions: Sequence[Effect], estimated: set[str]) -> list[tuple[str, dict, bool]]:
    if p.civ is None or p.duration_s is None:
        return []
    options = []
    for counter in matchup.options:
        for ident in counter.unit_ids:
            tree_id = unit_in_tree(catalog, p.civ, ident)
            access = _unit_access(catalog, p, ident, p.duration_s)
            if tree_id is None or access is None:
                continue
            age, tech = access
            # Disponible por árbol y edad: ordenar la mejora necesaria es parte de la respuesta.
            if (available := p.start(age)) is None or available > p.duration_s:
                continue
            at = max(threat, available)
            option = _unit_option(p, catalog, ident, at, _age_at(p, at), descriptions)
            root = catalog.line_root(p.civ, tree_id)
            unit_age = _unlock(catalog, p.civ, "unit", ident)
            if option is not None and root is not None and unit_age is not None:
                options.append((counter.id, dict(option, available_from_s=available, root=root,
                                                required_tech_id=tech, rule_source=counter.source,
                                                rule_status=counter.status),
                                bool(estimated.intersection({age, unit_age}))))
    return options


def _matchup_status(p: Participant, line: str, span: Window, threat: float, ready: float | None,
                    response: TimedOrder | None, catalog: Catalog, complete: bool, late_s: float) -> MatchupStatus:
    if not complete or ready is None or p.duration_s is None:
        return "unknown"
    if response is not None:
        if response.t_s < threat:
            return "already_ordered"
        if round(response.t_s - ready, 3) <= late_s:
            return "answered"
    elif any(row["kind"] == "unit" and (row["id"] is None or "amount" not in row or _amount(row) is None
                                     or resolve(catalog, "unit", row["id"]).name is None)
           for row in p.orders if threat <= row["t_ms"] / 1000 <= p.duration_s):
        return "unknown"
    own, known = _line_orders(_within(p.orders, (span[0], nextafter(p.duration_s, float("inf")))), p.civ, catalog,
                              require_amount=True)
    if not known:
        return "unknown"
    if (dominant := _dominant(own)) and (dominant[0] == line or dominant[0] in ALREADY_ANSWERS.get(line, ())):
        return "composition"
    if response is not None:
        return "late"
    return "not_ordered" if round(p.duration_s - ready, 3) >= late_s else "too_short"


def _late_counter_upgrades(p: Participant, orders: Sequence[LineOrder], techs: Mapping[int | None, list[float]],
                           candidates: Sequence[int], threat: float, basis: AgeBasis | None, estimated: set[str],
                           catalog: Catalog, thresholds: Row, context: Row, checks: Checks) -> Iterable[Candidate]:
    rule = "finding.counter_upgrade_late"
    if p.duration_s is None or (established := _threshold_time(orders, thresholds["line_units_min"])) is None:
        return
    for tech in dict.fromkeys(candidates):
        if not (times_ordered := techs.get(tech)):
            continue
        ordered = times_ordered[0]
        age = _unlock(catalog, p.civ, "tech", tech)
        name = resolve(catalog, "tech", tech).name
        requirements = _requirement_times(catalog, p, _tech_requirement(catalog, p.civ, tech), techs)
        if age is None or (arrival := p.start(age)) is None or name is None or requirements is None:
            checks.record(rule, "insufficient")
            continue
        times, ages = requirements
        relevant = max(threat, established, arrival, *times)
        delay = round(ordered - relevant, 3)
        checks.record(rule, "clear")
        if delay <= thresholds["counter_response_late_s"] or ordered >= p.duration_s:
            continue
        age_basis = "estimated" if basis == "estimated" or estimated.intersection(ages | {age}) else "observed"
        end = min(ordered, relevant + thresholds["review_window_max_s"])
        yield _finding(rule, (p.player,),
                       dict(context, line=context["focus_line"], tech_id=tech, tech_name=name, age=age,
                            line_units=sum(row.amount for row in orders if row.t_s <= relevant),
                            pressure_s=threat, relevant_s=relevant, ordered_s=ordered, delay_s=delay,
                            start_s=relevant, end_s=end, age_basis=age_basis, catalog_id=catalog.id),
                       t_s=ordered, size=delay / thresholds["counter_response_late_s"],
                       window=(relevant, end), evidence=age_basis)


def _counter_progression(p: Participant, matchup_age: str, threat: float, line: str, status: MatchupStatus,
                         basis: AgeBasis | None, estimated: set[str], catalog: Catalog,
                         thresholds: Row, checks: Checks) -> Iterable[Candidate]:
    focus = PROGRESSION_FOCUS[line]
    techs = _tech_orders(p)
    rows, known = _line_orders(p.orders, p.civ, catalog, require_amount=True)
    if not known or None in techs or p.duration_s is None:
        checks.record("finding.counter_upgrade_late", "insufficient")
        return

    focus_orders = [row for row in rows if row.line == focus]
    keys = _key_upgrades(focus, catalog)
    scratch = Checks()
    context = dict(scope="counter_progression", opposing_line=line, matchup_status=status,
                   focus_line=focus, confirmed_error=False, rule_status="hypothesis")
    if any(resolve(catalog, "tech", tech).name is None for tech in techs):
        checks.record("finding.counter_upgrade_late", "insufficient")
    else:
        ordered_units = [row for row in focus_orders if row.t_s < p.duration_s]
        upgrade_techs, _ = _upgrade_candidates(focus, ordered_units, catalog, p.civ, keys, techs, p.duration_s)
        yield from _late_counter_upgrades(p, ordered_units, techs, upgrade_techs, threat, basis, estimated,
                                          catalog, thresholds, context, checks)
    missing, timely = None, None
    for age in AGES[AGES.index(matchup_age):]:
        if (window := p.window(age)) is None:
            continue
        start = max(window[0], threat)
        span = (start, min(window[1], start + thresholds["review_window_max_s"]))
        if span[1] <= span[0]:
            continue
        orders = [row for row in focus_orders if row.t_s <= span[1]]
        amount = sum(row.amount for row in orders)
        if amount < thresholds["line_units_min"]:
            continue
        on_time_techs, upgrades = _upgrade_candidates(focus, orders, catalog, p.civ, keys, techs, span[1])
        window_estimated = (basis == "estimated" or age in estimated
                            or any(p.start(later) == window[1] for later in estimated))
        if timely is None and (timely := _on_time_upgrade(
            p, age, focus, amount, catalog, thresholds, on_time_techs, techs, scratch
        )):
            age_basis = "estimated" if window_estimated or timely.finding["params"]["age"] in estimated else "observed"
            timely.finding.update(evidence=age_basis)
            timely.finding["params"].update(context, age_basis=age_basis)
            yield timely
        if missing is None and (missing := _missing_upgrade(
            p, age, span, focus, amount, catalog, thresholds, upgrades, techs, scratch
        )):
            needed_ages = {item["unlock_age"] for item in missing.finding["params"]["missing"]}
            for item in missing.finding["params"]["missing"]:
                if requirement := _tech_requirement(catalog, p.civ, item["tech_id"]):
                    needed_ages.add(_requirement_age(catalog, p.civ, requirement["kind"], requirement["id"]))
            age_basis = "estimated" if window_estimated or estimated.intersection(needed_ages) else "observed"
            missing.finding.update(evidence=age_basis, verdict="context")
            missing.finding["params"].update(context, age_basis=age_basis)
            yield missing._replace(window=span)
        if timely is not None and missing is not None:
            break


def _matchups(p: Participant, rival: Participant, catalog: Catalog, thresholds: Row,
              descriptions: Sequence[Effect], complete: bool, checks: Checks,
              matchups: list[dict]) -> Iterable[Candidate]:
    minimum, late_s = thresholds["counter_threat_units_min"], thresholds["counter_response_late_s"]
    rules = ("finding.counter_check", "finding.counter_option", "finding.counter_late")
    upgrade_rule = "finding.counter_upgrade_late"
    timed, estimated = p.with_age_bounds("hi")
    opposing, lower = rival.with_age_bounds("lo")
    seen: set[str] = set()
    if not complete or catalog.lines(rival.civ) is None or rival.duration_s is None:
        for rule in (*rules, upgrade_rule):
            checks.record(rule, "insufficient")
    for age in AGES:
        span = opposing.window(age)
        if span is None:
            if opposing.age_pending(age) and opposing.start(age) is None:
                for rule in (*rules, upgrade_rule):
                    checks.record(rule, "insufficient")
            continue
        rows, known = _line_orders(_within(rival.orders, span), rival.civ, catalog, require_amount=True)
        if not known:
            for rule in (*rules, upgrade_rule):
                checks.record(rule, "insufficient")
            continue
        if (dominant := _dominant(rows)) is None:
            continue
        line, amount = dominant
        if line in seen or amount < minimum or (matchup := COUNTERS.get(line)) is None:
            continue
        threat = _threshold_time([row for row in rows if row.line == line], minimum)
        if threat is None:
            continue
        seen.add(line)
        threat_units = sum(row.amount for row in rows if row.line == line and row.t_s <= threat)
        options = _timed_counter_options(timed, matchup, threat, catalog, descriptions, estimated)
        first = min((item[1]["available_from_s"] for item in options), default=None)
        ready = max(threat, first) if first is not None else None
        roots = {option["root"] for _, option, _ in options}
        ids = {option["unit_id"] for _, option, _ in options}
        prior: dict[int, dict] = {}
        response = None
        for row in p.orders:
            t_s, ident = row["t_ms"] / 1000, row["id"]
            if (p.civ is None or row["kind"] != "unit" or ident is None or p.duration_s is None
                    or t_s > p.duration_s or "amount" not in row or (quantity := _amount(row)) is None):
                continue
            root = _line_root(catalog, p.civ, ident)
            if (ident not in ids and root not in roots) or (name := resolve(catalog, "unit", ident).name) is None:
                continue
            if response is None:
                response = TimedOrder("unit", ident, name, t_s, quantity)
            if t_s < threat:
                entry = prior.setdefault(ident, dict(unit_id=ident, unit_name=name, amount=0, last_t_s=t_s))
                entry["amount"] += quantity
                entry["last_t_s"] = t_s
        estimated_boundary = age in lower or any(opposing.start(later) == span[1] for later in lower)
        basis: AgeBasis | None = None
        if ready is not None:
            basis = "estimated" if estimated_boundary or any(uses_estimate for _, _, uses_estimate in options) else "observed"
        response_s = response.t_s if response else None
        status = _matchup_status(p, line, span, threat, ready, response, catalog, complete, late_s)
        matchups.append(dict(opposing_line=line, status=status, threat_s=threat, ready_s=ready,
                             response_s=response_s, age_basis=basis,
                             prior_units=sum(entry["amount"] for entry in prior.values())))
        if line in PROGRESSION_FOCUS:
            if status == "unknown":
                checks.record(upgrade_rule, "insufficient")
            elif status in ("answered", "late", "already_ordered", "composition"):
                yield from _counter_progression(timed, age, threat, line, status, basis, estimated, catalog, thresholds,
                                                checks)
        for rule in rules:
            if status == "unknown":
                checks.record(rule, "insufficient")
            elif status in ("answered", "late", "not_ordered"):
                checks.record(rule, "clear")
        if ready is None or p.duration_s is None or status not in ("already_ordered", "answered", "late", "not_ordered"):
            continue
        params: dict[str, Any] = dict(age=age, start_s=span[0], opposing_line=line, opposing_units=amount,
                      threat_units=threat_units,
                      options=[{key: value for key, value in option.items()
                                if key not in ("root", "required_tech_id", "rule_source", "rule_status")}
                               for _, option, _ in options],
                      rule_status=matchup.status, threat_s=threat, prior_orders=[prior[key] for key in sorted(prior)],
                      age_basis=basis)
        end = response_s if response_s is not None else min(p.duration_s, ready + thresholds["review_window_max_s"])
        delay = round(response_s - ready, 3) if response_s is not None else None
        if status != "already_ordered":
            params.update(ready_s=ready, response_s=response_s, delay_s=delay, end_s=end,
                          response_unit_name=response.name if response else None, instead=_instead(p, (ready, end), catalog))
        players = p.player, rival.player
        if status == "answered" and response is not None:
            root = _line_root(catalog, p.civ, response.id)
            # Solo es fortaleza si la opción reconocida ya existía al pedirla (un Spearman antes de Pikeman no lo es).
            matched = [item for item in options if (item[1]["root"] == root or item[1]["unit_id"] == response.id)
                       and item[1]["available_from_s"] <= response.t_s]
            if not matched:
                continue
            counter, option, _ = matched[0]
            compatible = [dict(unit_id=row["unit_id"], unit_name=row["unit_name"],
                               required_tech_id=row["required_tech_id"], required_tech_name=row["required_tech_name"])
                          for id_, row, _ in options if id_ == counter and row["root"] == option["root"]]
            params.update(ages=[age], ordered_line=LINE_BY_NAME.get(
                          resolve(catalog, "unit", option["root"]).name or "", f"unit:{option['root']}"),
                          ordered_root_id=option["root"], ordered_root_name=resolve(catalog, "unit", option["root"]).name,
                          counter=counter, options=compatible, catalog_id=catalog.id,
                          rule_source=option["rule_source"], rule_status=option["rule_status"])
            yield _finding("finding.counter_check", players, params, t_s=response.t_s, verdict="strength")
        elif status == "late":
            yield _finding("finding.counter_late", players, params, t_s=threat, size=(delay or 0) / late_s,
                           window=(threat, end))
        else:
            yield _finding("finding.counter_option", players, params, t_s=threat, size=amount / minimum,
                           verdict="context" if status == "already_ordered" else "improvement",
                           window=None if status == "already_ordered" else (threat, end))


def _military(p: Participant, responder: Participant | None, catalog: Catalog, thresholds: Row,
              me: int | None, complete: bool, checks: Checks, reported: set[str]) -> Iterable[Candidate]:
    reported_missing, reported_on_time = set(), set()
    denied = False
    techs = _tech_orders(p)
    counter_checks: dict[tuple[str, str, int, str], Candidate] = {}
    for age in AGES:
        span = p.window(age)
        if span is None:
            if p.player == me and (p.age_pending(age) or (age == _DARK and p.duration_s is None)):
                checks.record("finding.line_upgrade_not_ordered", "insufficient")
                checks.record("finding.line_upgrade_on_time", "insufficient")
            continue
        rows, known = _line_orders(_within(p.orders, span), p.civ, catalog)
        if not known and p.player == me:
            checks.record("finding.line_upgrade_not_ordered", "insufficient")
            checks.record("finding.line_upgrade_on_time", "insufficient")
        if not known or (dominant := _dominant(rows)) is None:
            continue
        line, amount = dominant
        if amount >= thresholds["line_units_min"]:
            keys = _key_upgrades(line, catalog)
            if p.player == me:
                on_time_techs, upgrades = _upgrade_candidates(line, rows, catalog, p.civ, keys, techs, span[1])
                if complete and line not in reported_missing and (
                    missing := _missing_upgrade(p, age, span, line, amount, catalog, thresholds, upgrades, techs, checks)
                ):
                    reported_missing.add(line)
                    yield missing
                if line not in reported_on_time and (
                    timely := _on_time_upgrade(p, age, line, amount, catalog, thresholds, on_time_techs, techs, checks)
                ):
                    reported_on_time.add(line)
                    yield timely
            if not denied:
                names = [name for tech in keys if p.civ is not None
                         and (availability := resolve_availability(catalog, p.civ, "tech", tech)).state == "not_in_tree"
                         and availability.via == "tree_status"
                         and (name := resolve(catalog, "tech", tech).name)]
                if names:
                    denied = True
                    yield _finding("finding.upgrade_denied", (p.player,),
                                   dict(player=p.player, line=line, line_units=amount, tech_names=names),
                                   t_s=span[0], size=amount / thresholds["line_units_min"])
        if responder is not None and (matchup := COUNTERS.get(line)) is not None:
            if responder.player == me and line in reported:
                continue
            check = _counter(responder, p, age, span, line, matchup, catalog)
            if check is not None:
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


def _estimated_idle(row) -> bool:
    return isinstance(row, Mapping) and IDLE_ESTIMATED_BOUNDARY_ISSUE in (row.get("issues") or ())


def _comparable_idle(row, age: str, *, allow_estimated: bool = False) -> float | None:
    if not isinstance(row, Mapping):
        return None
    # La excepción permite evaluar umbrales absolutos de una ventana estimada.
    # Toda comparación con el rival sigue exigiendo filas comparables.
    if row.get("comparable") is not True and not (
        allow_estimated and set(row.get("issues") or ()) == {IDLE_ESTIMATED_BOUNDARY_ISSUE}
    ):
        return None
    idle = row.get("idle_s")
    if idle is None or age != _CASTLE:
        return idle
    count = row.get("tc_equivalent")
    if count is None:
        count = row.get("n_tcs")
    return idle / max(count, 1) if count is not None else None


def _idle(p: Participant, rival: Participant | None, idle_tc: Mapping, thresholds: Row,
          limits: set[str], checks: Checks) -> Iterable[Candidate]:
    gap_rule, steady_rule = "finding.villager_production_gap", "finding.villager_production_steady"
    own = idle_tc.get(p.player) or {}
    opposing = (idle_tc.get(rival.player) or {}) if rival is not None else {}
    for age in AGES[:-1]:
        row = own.get(age) or {}
        estimated = _estimated_idle(row)
        start = p.start(age)
        if start is None and estimated:
            start = ((p.ages.get(age) or {}).get("arrival_est_s") or {}).get("lo")
        if start is None:
            if p.age_pending(age):
                checks.record(gap_rule, "insufficient")
            continue
        idle = _comparable_idle(row, age, allow_estimated=True)
        if idle is None:
            checks.record(gap_rule, "insufficient")
            limits.add("idle_tc_not_comparable")
            continue
        other = None
        if not estimated and rival is not None and rival.start(age) is not None:
            other = _comparable_idle(opposing.get(age), age)
            if other is None:
                limits.add("idle_tc_not_comparable")
        gap = round(idle - other, 3) if other is not None else None
        high = idle > thresholds["idle_tc_high_s"]
        larger = gap is not None and gap >= thresholds["idle_tc_gap_min_s"]
        checks.record(gap_rule, "clear")
        if high or larger:
            players = (p.player, rival.player) if larger and rival is not None else (p.player,)
            params: dict[str, Any] = dict(age=age, idle_tc_s=idle, per_tc=age == _CASTLE)
            if estimated:
                params["age_boundary"] = "estimated"
            else:
                params.update(opponent_idle_tc_s=other if larger else None, gap_s=gap if larger else None)
            yield _finding(gap_rule, players, params,
                           t_s=start, size=max(idle / thresholds["idle_tc_high_s"] if high else 0,
                                               gap / thresholds["idle_tc_gap_min_s"] if larger else 0),
                           window=None if estimated else p.window(age))

    ages = (_DARK, _FEUDAL)
    estimated = any(_estimated_idle(own.get(age) or {}) for age in ages)
    steady = {age: _comparable_idle(own.get(age), age, allow_estimated=True) for age in ages}
    low = thresholds["idle_tc_low_s"]
    reached = p.time(_FEUDAL) is not None or (estimated and (p.ages.get(_FEUDAL) or {}).get("arrival_est_s"))
    if reached:
        checks.record(steady_rule, "clear" if all(value is not None for value in steady.values()) else "insufficient")
    elif p.age_pending(_FEUDAL):
        checks.record(steady_rule, "insufficient")
    if reached and all(value is not None and value <= low for value in steady.values()):
        params = dict[str, Any](ages=list(ages), idle_tc_s=steady)
        if estimated:
            params["age_boundary"] = "estimated"
        else:
            other_steady = {age: _comparable_idle(opposing.get(age), age) for age in ages}
            params["opponent_idle_tc_s"] = other_steady if (
                rival is not None and rival.time(_FEUDAL) is not None
                and all(value is not None for value in other_steady.values())
            ) else None
        yield _finding(steady_rule, (p.player,), params,
                       t_s=0, size=1 + (low - max(value for value in steady.values() if value is not None)) / low)


def _age_at(p: Participant, t_s: float) -> str | None:
    for age in reversed(AGES):
        if (start := p.start(age)) is not None and start <= t_s:
            # Un clic sin llegada deja sin fijar la edad durante el avance.
            later = AGES[AGES.index(age) + 1:]
            if any(p.time(other) is None and (click := p.time(other, "click_s")) is not None and click <= t_s
                   for other in later):
                return None
            return age
    return None


def _civ_orders(p: Participant, catalog: Catalog) -> tuple[list[tuple[TimedOrder, str | None]], bool]:
    orders: list[tuple[TimedOrder, str | None]] = []
    known = True
    for row in p.orders:
        if row["kind"] != "unit":
            continue
        ident, t_s = row["id"], row["t_ms"] / 1000
        name = resolve(catalog, "unit", ident).name
        amount = _amount(row)
        if ident is None or name is None or amount is None:
            known = False
            continue
        orders.append((TimedOrder("unit", ident, name, t_s, amount), _age_at(p, t_s)))
    return orders, known


def _civ_edge(p: Participant, effect: Effect,
              orders: Sequence[tuple[TimedOrder, str | None]], minimum: float, catalog: Catalog,
              user: Participant | None) -> Candidate | None:
    groups: dict[int, list[tuple[TimedOrder, str]]] = defaultdict(list)
    for order, age in orders:
        if age is not None and order.id in effect["unit_ids"] and (value := value_at(effect, age)) is not None:
            groups[value].append((order, age))
    if not groups:
        return None
    value, matches = max(groups.items(), key=lambda item: sum(order.amount for order, _ in item[1]))
    first, age = matches[0]
    amount = sum(order.amount for order, _ in matches)
    params = _civ_params(p, effect, age, value, amount, sorted({order.name for order, _ in matches}))
    if user is not None and effect["kind"] == "armor" and effect["damage"] in ("melee", "pierce"):
        attack = _line_attack_class(user, p.window(age), catalog)
        params["opposes_your_line_damage"] = None if attack is None else attack == effect["damage"]
    return _finding("finding.civ_edge", (p.player,), params, t_s=first.t_s, size=amount / minimum)


def _line_attack_class(p: Participant, span: Window | None, catalog: Catalog) -> str | None:
    if span is None:
        return None
    rows, known = _line_orders(_within(p.orders, span), p.civ, catalog)
    if not known or (dominant := _dominant(rows)) is None:
        return None
    units = {row.unit_id for row in rows if row.line == dominant[0]}
    ages = {ident: _unlock(catalog, p.civ, "unit", ident) for ident in units}
    if any(age is None for age in ages.values()):
        return None
    latest = max(ages.values(), key=AGES.index)
    classes = set()
    for ident, age in ages.items():
        if age != latest:
            continue
        attacks = catalog.stat("unit", ident, "attacks").value or ()
        primary = {entry["Class"] for entry in attacks
                   if isinstance(entry, dict) and entry.get("Class") in (3, 4)
                   and type(entry.get("Amount")) in (float, int) and entry["Amount"] > 0}
        if len(primary) != 1:
            return None
        classes.update(primary)
    return {3: "pierce", 4: "melee"}.get(next(iter(classes))) if len(classes) == 1 else None


def _civ_params(p: Participant, effect: Effect, age: str, value: int, amount: int, names: list[str]) -> dict:
    return dict(player=p.player, kind=effect["kind"], damage=effect["damage"], value=value, age=age,
                target_text=effect["target_text"], units=amount, unit_names=names, status=effect["status"],
                scope=effect["scope"])


def _unused_edge(p: Participant, catalog: Catalog, descriptions: Sequence[Effect],
                 orders: Sequence[tuple[TimedOrder, str | None]], minimum: float) -> Candidate | None:
    other_units = sum(order.amount for order, _ in orders if _military_unit(order.name))
    if other_units < minimum:
        return None
    ordered = {order.id for order, _ in orders}
    for effect in descriptions:
        if ordered.intersection(effect["unit_ids"]):
            continue
        for age in AGES:
            start, span, value = p.start(age), p.window(age), value_at(effect, age)
            if start is None or span is None or value is None:
                continue
            end = nextafter(span[1], float("-inf"))
            names = sorted({name for ident in effect["unit_ids"]
                            if _unit_access(catalog, p, ident, end) is not None
                            and (name := resolve(catalog, "unit", ident).name)})
            if names:
                return _finding("finding.civ_edge_unused", (p.player,),
                                dict(_civ_params(p, effect, age, value, 0, names), other_units=other_units),
                                t_s=start, size=other_units / minimum)
    return None


def _civilization(p: Participant, catalog: Catalog, descriptions: Sequence[Effect], minimum: float,
                  allow_unused: bool, user: Participant | None) -> Iterable[Candidate]:
    orders, known = _civ_orders(p, catalog)
    used = [edge for effect in descriptions if (edge := _civ_edge(p, effect, orders, minimum, catalog, user))]
    yield from sorted(used, key=lambda edge: -edge.finding["params"]["units"])[:2]
    if allow_unused and known and (unused := _unused_edge(p, catalog, descriptions, orders, minimum)):
        yield unused


def _deduplicate_counter_upgrades(candidates: Sequence[Candidate]) -> Iterable[Candidate]:
    covered = set()
    for candidate in candidates:
        item = candidate.finding
        params = item["params"]
        if item["id"] in ("finding.line_upgrade_late", "finding.line_upgrade_on_time"):
            covered.add((tuple(item["players"]), params["line"], params["tech_id"]))
        elif item["id"] == "finding.line_upgrade_not_ordered":
            covered.update((tuple(item["players"]), params["line"], tech["tech_id"]) for tech in params["missing"])

    best: dict[tuple[tuple[int, ...], str], Candidate] = {}
    for candidate in candidates:
        item = candidate.finding
        if item["id"] != "finding.counter_upgrade_late":
            yield candidate
            continue
        params = item["params"]
        players = tuple(item["players"])
        if (players, params["line"], params["tech_id"]) in covered:
            continue
        key = (players, params["opposing_line"])
        if key not in best or params["delay_s"] > best[key].finding["params"]["delay_s"]:
            best[key] = candidate
    yield from best.values()


def _recommend(candidate: Candidate, me: int, max_window: float) -> Iterable[Candidate]:
    finding = candidate.finding
    rule = RULES[finding["id"]]
    context = dict(finding_id=finding["id"], finding_players=finding["players"], **{
        key: finding["params"][key] for key in (
            "age", "line", "user_side", "first_name", "opposing_line", "options", "missing", "tech_name",
            "start_s", "threat_s", "end_s",
        )
        if key in finding["params"]
    })
    if missing := context.get("missing"):
        context.update(tech_id=missing[0]["tech_id"], tech_name=missing[0]["tech_name"])
    if finding["id"] == "finding.age_click_gap" and context.get("age") == _IMPERIAL:
        return
    items = []
    focus_window = finding["id"] in ("finding.line_upgrade_late", "finding.counter_late", "finding.counter_option")
    if candidate.window is not None and (focus_window or candidate.window[1] - candidate.window[0] <= max_window) and (
        rule.review_window == "known_window"
        or (rule.review_window == "later_click" and context.get("user_side") == "later")
    ):
        start, end = candidate.window
        items.append(("recommendation.review_window", dict(context, t_start=start, t_end=end), start))
    if finding["verdict"] == "improvement" and rule.practice_habit is not None and (
        rule.practice_habit != "keep_tc_queue" or context.get("age") in (_DARK, _FEUDAL)
    ):
        items.append(("recommendation.practice_habit", dict(context, habit=rule.practice_habit), finding["t_s"]))
    for id_, params, t_s in items:
        yield Candidate(dict(finding, id=id_, type=RULES[id_].type, players=[me], params=params, t_s=t_s,
                             verdict="context"),
                        candidate.size, None, actionable=True)


def _priority(candidate: Candidate, me: int | None) -> tuple:
    item = candidate.finding
    recommendation = item["type"] == "recommendation"
    original_type = RULES[item["params"]["finding_id"]].type if recommendation else item["type"]
    level = 2 if original_type == "hypothesis" else (0 if item["evidence"] == "observed" else 1)
    return (level, -candidate.size, me is not None and me not in item["players"], not candidate.actionable,
            item["t_s"] if item["t_s"] is not None else float("inf"), item["id"], tuple(item["players"]))


def _diverse(items: Iterable[dict[str, Any]], maximum: int) -> list[int]:
    """Primero un hallazgo por tema; después se rellena sin repetir la misma regla."""
    themes: set[str] = set()
    rules: set[str] = set()
    unique, remaining = [], []
    for item in items:
        if item["theme"] not in themes:
            unique.append(item)
            themes.add(item["theme"])
        else:
            remaining.append(item)
    chosen = []
    for item in unique + remaining:
        rule = item["params"].get("habit") or item["id"]
        if rule not in rules and len(chosen) < maximum:
            chosen.append(item["priority"])
            rules.add(rule)
    return sorted(chosen)


def _select(findings: Sequence[dict[str, Any]], verdict: str, maximum: int) -> list[int]:
    eligible = [item for item in findings if item["verdict"] == verdict and (
        RULES[item["id"]].strategic if verdict == "context"
        else item["id"] != "finding.age_click_gap" or item["params"]["age"] != _IMPERIAL
    )]
    windows = {item["params"]["age"] for item in eligible if item["id"] == "finding.age_window"}
    # La ventana de una edad ya cuenta lo que dirían el clic o el uso de esa misma edad.
    covered = ("finding.age_click_gap", "finding.age_followthrough")
    return _diverse((item for item in eligible
                     if item["id"] not in covered or item["params"]["age"] not in windows), maximum)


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
    for orders in by_player.values():
        orders.sort(key=lambda row: (row["t_ms"], row.get("seq", 0), row["kind"], row["id"] or 0))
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
    by_read = {item["player"]: item for item in reads}
    orders_known = facts.get("orders") is not None
    complete = orders_known and facts.get("complete", True) is True
    limits = {"orders_not_execution"}
    checks = Checks()
    matchups: list[dict] = []
    descriptions: dict[str | None, list[Effect]] = {}
    if catalog is not None and catalog.schema == EXTENDED_SCHEMA:
        limits.add("civ_effects_described_only")
        for civ in dict.fromkeys(p.civ for p in participants):
            parsed, total, interpreted = effects_extended(civ, catalog)
            descriptions[civ] = _combat_effects(parsed)
            if interpreted < total:
                limits.add("civ_effects_partial")
    else:
        limits.add("civ_specific_rules_not_modelled")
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
        candidates.extend(_timings(p, limits))
    if pair and (duel or own is not None):
        candidates.extend(_click_gaps(participants, by_read, effective["age_gap_min_s"], me, catalog, complete, checks))
    if duel and investment.get("status") == "ok":
        candidates.extend(_investment(participants, investment, me, effective, limits))
    others = {p.player: next(other for other in participants if other.player != p.player)
              for p in participants} if duel else {}
    if duel:
        candidates.extend(_early_military_gap(participants, me, catalog, by_read, effective["early_military_gap_s"],
                                               checks, complete))
    if own is not None:
        if not complete or catalog is None or catalog.lines(own.civ) is None:
            for rule in ("age_followthrough", "line_upgrade_not_ordered", "line_upgrade_on_time", "line_upgrade_late"):
                checks.record(f"finding.{rule}", "insufficient")
        if duel and (not complete or catalog is None):
            for rule in ("age_window", "counter_check", "counter_option", "counter_late", "counter_upgrade_late"):
                checks.record(f"finding.{rule}", "insufficient")
    if catalog is not None:
        rival = others.get(own.player) if own is not None else None
        if own is not None and rival is not None:
            candidates.extend(_matchups(own, rival, catalog, effective, descriptions.get(own.civ, []),
                                        complete, checks, matchups))
        reported = {row["opposing_line"] for row in matchups if row["status"] in ("answered", "late")}
        if duel and complete:
            candidates.extend(_age_windows(participants, me, catalog, effective,
                                           descriptions.get(own.civ, []) if own is not None else [], checks))
        if own is not None and complete:
            candidates.extend(_age_followthrough(own, rival, catalog, effective, checks))
            if catalog.lines(own.civ) is not None:
                candidates.extend(_late_upgrades(own, catalog, effective, checks))
        for p in participants:
            responder = others.get(p.player)
            candidates.extend(_military(p, responder, catalog, effective, me, complete, checks, reported))
            if duel or p.player == me:
                candidates.extend(_civilization(p, catalog, descriptions.get(p.civ, []),
                                                effective["line_units_min"], complete and p.player == me,
                                                own if responder is own else None))
    military_upgrades = {(item["id"], tuple(item["players"]), item["params"]["line"])
                         for item in (candidate.finding for candidate in candidates)
                         if item["id"] in ("finding.line_upgrade_not_ordered", "finding.line_upgrade_on_time")
                         and item["params"].get("scope") != "counter_progression"}
    candidates = [candidate for candidate in candidates
                  if candidate.finding["params"].get("scope") != "counter_progression"
                  or (candidate.finding["id"], tuple(candidate.finding["players"]),
                      candidate.finding["params"]["line"]) not in military_upgrades]
    candidates = list(_deduplicate_counter_upgrades(candidates))
    practice_origins: dict[int, int] = {}
    if own is not None:
        candidates.extend(_idle(own, others.get(own.player), facts.get("idle_tc") or {}, effective, limits, checks))
        recommendations = []
        for index, candidate in enumerate(candidates):
            if own.player not in candidate.finding["players"]:
                continue
            if actions := list(_recommend(candidate, own.player, effective["review_window_max_s"])):
                candidates[index] = candidate._replace(actionable=True)
                recommendations.extend(actions)
                for action in actions:
                    if action.finding["id"] == "recommendation.practice_habit":
                        practice_origins[id(action.finding)] = id(candidate.finding)
        candidates.extend(recommendations)

    ranked = [item.finding for item in sorted(candidates, key=lambda candidate: _priority(candidate, me))]
    if any(item["theme"] == "civ" or item["id"] in ("finding.counter_option", "finding.counter_late") for item in ranked):
        limits.add("combat_advantage_not_quantified")
    findings: list[dict[str, Any]] = [dict(item, priority=index) for index, item in enumerate(ranked, 1)]
    strengths = _select(findings, "strength", 2) if own is not None and state != "insufficient" else []
    improvements = _select(findings, "improvement", 3) if own is not None and state != "insufficient" else []
    strategic = _select(findings, "context", 4) if state != "insufficient" else []
    chosen = {id(ranked[priority - 1]) for priority in improvements}
    practice: dict[str, dict[str, Any]] = {}
    for raw, item in zip(ranked, findings):
        if practice_origins.get(id(raw)) in chosen:
            practice.setdefault(item["params"]["habit"], item)
    coherence = []
    if own is not None:
        for key, params in evaluate_coherence(facts, own.player, own.civ, catalog, effective, checks, limits):
            item = _finding(key, (own.player,), params, t_s=params["follow"]["from_s"]).finding
            coherence.append(dict(item, priority=len(findings) + len(coherence) + 1))
        findings.extend(coherence)
    return dict(review_algorithm_version=REVIEW_ALGORITHM_VERSION, review_rules_version=REVIEW_RULES_VERSION,
                thresholds=effective, state=state, strategy=reads, findings=findings,
                strengths=strengths, improvements=improvements, strategic=strategic,
                # Con el límite de tres, una oportunidad de revisión nunca cede su sitio a una observación de continuidad.
                coherence=_diverse(sorted(coherence, key=lambda item: "review" not in item["params"]), 3),
                practice=_diverse(practice.values(), 2), limits=sorted(limits),
                checks=checks.report([item for item in findings if item["params"].get("scope") != "counter_progression"
                                      or item["id"] == "finding.counter_upgrade_late"], me), matchups=matchups)
