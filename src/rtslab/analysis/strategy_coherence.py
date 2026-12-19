"""Seguimiento experimental de hipótesis S1 desde el cierre de cada ventana."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite

from rtslab.knowledge.availability import unit_in_tree
from rtslab.knowledge.catalog import Catalog

from . import age_estimate, strategy
from .review_rules import COHERENCE_IDS, Checks
from .strategy import Order

OPENING, TRANSITION, ECONOMY, PIVOT = COHERENCE_IDS


@dataclass
class Read:
    hypothesis: dict
    evidence: list[dict]
    orders: list[Order]
    line: str
    root: int | None

    @property
    def end(self) -> float:
        return self.hypothesis["known_at_s"]


def _dominant(orders: list[Order]) -> tuple[str | None, int]:
    counts: Counter[str] = Counter()
    for row in orders:
        if row.military_class:
            counts[row.military_class] += row.amount
    top = counts.most_common(2)
    if not top or len(top) == 2 and top[0][1] == top[1][1]:
        return None, 0
    return top[0]


def _ms(seconds: float) -> int:
    return int((Decimal(str(seconds)) * 1000).to_integral_value(rounding=ROUND_HALF_UP))


def _stable(level: str, detail: dict, rows: list, orders: list[Order], facts: Mapping,
            me: int, civ: str, catalog: Catalog) -> bool:
    ages = (facts.get("ages") or {}).get(me, {})
    if any(item.get("unverified_arrival") or
           (item.get("arrival_s") is not None and item.get("evidence", "observed") != "observed")
           for item in ages.values()):
        return False
    observed = {age: _ms(item["arrival_s"]) for age, item in ages.items() if item.get("arrival_s") is not None}
    estimated = {age: _ms(item["arrival_est_s"]["lo"]) for age, item in ages.items() if item.get("arrival_est_s")}
    end = _ms(detail["window"]["to_s"])
    duration = facts.get("duration_s")
    rows_at_end = [row for row in rows if row["t_ms"] <= end]

    def matches(arrivals: dict, estimates: dict) -> bool:
        prefix = strategy.classify(
            rows_at_end, catalog, "ok", players=[dict(player=me, civ=civ)],
            age_arrivals={me: arrivals}, estimated_arrivals={me: estimates},
            map_name=facts.get("map_name"), usable=True, duration_s=duration,
            thresholds=facts["strategy"].get("thresholds"),
        )["participants"][0][level]
        return all(prefix[key] == detail[key] for key in ("status", "labels", "window", "evidence"))

    # Primero aislar el efecto de las órdenes posteriores con las mismas llegadas.
    if not matches(observed, estimated):
        return False
    known = {age: t for age, t in observed.items() if t <= end}
    clicks = {(me, age): [t for t in map(_ms, times) if t <= end]
              for age, times in (facts.get("age_clicks_s") or {}).get(me, {}).items()}
    estimates = age_estimate.estimate_arrivals(
        clicks, {(me, age): t for age, t in known.items()}, {me: civ},
        _ms(duration) if duration is not None else None)
    if not matches(known, age_estimate.usable(estimates).get(me, {})):
        return False
    # Un segundo clic también puede mover T dentro de la ventana nominal.
    if level == "opening":
        arrivals = estimated | observed
        feudal = arrivals.get("Feudal Age", 0)
        if any(row.kind == "tech" and row.name == "Castle Age" and feudal <= row.t_ms < end
               for row in orders):
            return False
    return True


def _verified_root(orders: list[Order], line: str, catalog: Catalog, civ: str, limits: set[str]) -> int | None:
    units = {row.id for row in orders if row.military_class == line}
    roots = {catalog.line_root(civ, ident) for ident in units}
    if (None in roots or len(roots) != 1 or any(unit_in_tree(catalog, civ, ident) is None
            or catalog.tree_status(civ, "unit", ident) == "not_available" for ident in units)):
        limits.add("coherence_line_unverified")
        return None
    return roots.pop()


def _read(level: str, detail: dict, orders: list[Order], catalog: Catalog, civ: str,
          limits: set[str], *, boom: bool = False) -> Read | None:
    window = detail["window"]
    start, end = window["from_s"], window["to_s"]
    prior = [row for row in orders if start <= row.t_ms / 1000 < end]
    line, _ = _dominant(prior)
    root = None
    if boom:
        line = "boom"
    elif line:
        root = _verified_root(prior, line, catalog, civ, limits)
        if root is None:
            return None
    else:
        return None

    evidence = [item for item in detail["evidence"] if item["t_s"] is None or item["t_s"] <= end]
    for label in detail["labels"]:
        items = [item for item in evidence if item["rule_id"] == label["rule_id"]]
        if boom:
            matches = label["id"] == "transition.boom"
        elif label["id"] == "transition.unique_unit":
            matches = any(row.id == label["unit_id"] and row.military_class == line for row in prior)
        else:
            matches = any(item["signal"] in (f"dark_{line}", f"opening_{line}", f"feudal_{line}", f"castle_{line}")
                          for item in items)
            matches |= label["id"] == "opening.drush_fc" and line == "militia"
            matches |= label["id"] == "transition.crossbows" and line == "archer"
        if matches and items:
            hypothesis = dict(level=level, label=label["id"], rule_id=label["rule_id"],
                              status=detail["status"], known_at_s=end, window=window)
            return Read(hypothesis, items, prior, line, root)
    return None


def _params(read: Read, start: float, end: float, outcome: str, observed: dict,
            rows: list[Order], *, economy: bool = False, flagged: bool = False) -> dict:
    support = [item for item in read.evidence if item["supports"] == "for"]
    against = [item for item in read.evidence if item["supports"] == "against"]
    for row in rows:
        economic = (row.kind, row.name) in (("unit", "Villager"), ("building", "Town Center"))
        if not row.military_class and not economic:
            continue
        if economy:
            agrees = economic or read.line != "boom"
        else:
            agrees = row.military_class == read.line
            if economic and outcome != "economic_path" and outcome != "ceased":
                continue
        (support if agrees else against).append(dict(
            kind=row.kind, id=row.id, amount=row.amount, t_s=row.t_ms / 1000,
            military_class=row.military_class, evidence="observed", phase="follow"))
    alternatives = ["deliberate_pivot", "economy_focus"]
    limits = ["orders_not_execution", "rival_knowledge_unknown", "outcome_not_used"]
    if economy:
        limits.append("resources_unknown")
        if read.line != "boom" and outcome == "ceased":
            alternatives = ["military_commit", "saturated_economy"]
    params = dict(hypothesis=read.hypothesis, support=support, against=against,
                  follow=dict(from_s=start, to_s=end, outcome=outcome, observed=observed),
                  alternatives=alternatives, limits=limits)
    if flagged:
        params["review"] = dict(from_s=start, to_s=end)
    return params


def _follow(read: Read, rows: list[Order], end: float, minimum: float, catalog: Catalog,
            civ: str, limits: set[str], *, economy: bool) -> dict | None:
    current, amount = _dominant(rows)
    military = [row for row in rows if row.military_class]
    if not any(row.name for row in rows):
        return None
    if military and amount < minimum and read.line != "boom":
        return None
    observed: dict = dict(origin=read.line, destination=current,
                          military=sum(row.amount for row in military), evidence="reconstructed")
    if economy:
        if read.line != "boom" and not military:
            return None
        villagers = sum(row.amount for row in rows if row.kind == "unit" and row.name == "Villager")
        centers = sum(row.amount for row in rows if row.kind == "building" and row.name == "Town Center")
        observed.update(villagers=villagers, town_centers=centers)
        continued = villagers or (read.line == "boom" and centers)
        outcome = "continued" if continued else "ceased"
    elif not military:
        outcome = "ceased"
    elif sum(row.amount for row in military if row.military_class == read.line) >= minimum:
        if _verified_root(military, read.line, catalog, civ, limits) != read.root:
            limits.add("coherence_line_unverified")
            return None
        observed["destination"] = read.line
        outcome = "continued"
    elif current is None or _verified_root(military, current, catalog, civ, limits) is None:
        return None
    elif read.hypothesis["level"] == "opening":
        outcome = "shifted"
    else:
        # Dos segmentos adyacentes, recortados a las ventanas reales (420 y 300 s por defecto).
        width = _ms(max(end - read.end, read.end - read.hypothesis["window"]["from_s"]))
        change = strategy._switch(read.orders + rows, _ms(read.end) - width, width)
        if not change:
            return None
        observed.update(switch=change["switch_class_change"].value)
        outcome = "changed"
    flagged = outcome == "ceased" and (not economy or read.line == "boom")
    return _params(read, read.end, end, outcome, observed, rows, economy=economy, flagged=flagged)


def evaluate_coherence(facts: Mapping, me: int, civ: str | None, catalog: Catalog | None,
                       thresholds: Mapping, checks: Checks, limits: set[str]) -> list[tuple[str, dict]]:
    participant = next((p for p in (facts.get("strategy") or {}).get("participants", [])
                        if p["player"] == me), None)
    if not (facts.get("complete") is True and facts.get("catalog_state") == "ok" and catalog and civ
            and participant and facts.get("orders") is not None):
        for key in COHERENCE_IDS:
            checks.record(key, "insufficient")
        return []

    duration = facts.get("duration_s")
    rows = [row for row in facts.get("strategy_orders", facts.get("orders")) or ()
            if row["player"] == me and (duration is None or row["t_ms"] / 1000 <= duration)]
    valid = []
    invalid = set()
    for row in rows:
        amount = row.get("amount")
        if (row.get("id") is None or row["t_ms"] < 0 or row["kind"] not in ("unit", "tech", "building")
                or row["kind"] == "unit" and (type(amount) is not int or amount <= 0)):
            invalid.add(row["t_ms"] / 1000)
        else:
            valid.append(row)
    orders = strategy._resolve_orders(valid, catalog, civ, set())
    orders.sort(key=lambda row: (row.t_ms, row.kind, row.id, row.amount))
    last = max((row.t_ms / 1000 for row in orders if row.name), default=-1)
    known = {(row.kind, row.id) for row in orders if row.name or row.kind == "tech"}
    invalid.update(row["t_ms"] / 1000 for row in valid if (row["kind"], row["id"]) not in known)

    def covered(start: float, end: float) -> bool:
        if end > last or duration is not None and (not isfinite(duration) or end > duration):
            limits.add("follow_window_incomplete")
            return False
        return not any(start <= t < end for t in invalid)

    reads: dict[str, Read | None] = {}
    nonmilitary = set()
    for level in ("opening", "transition"):
        detail = participant[level]
        if detail["status"] not in ("classified", "mixed") or not detail.get("window"):
            continue
        window = detail["window"]
        if any(window["from_s"] <= t < window["to_s"] for t in invalid):
            continue
        if not _stable(level, detail, rows, orders, facts, me, civ, catalog):
            limits.add("hypothesis_window_unstable")
            continue
        labels = {label["id"] for label in detail["labels"]}
        if "transition.boom" in labels:
            reads["boom"] = _read(level, detail, orders, catalog, civ, limits, boom=True)
        if labels - {"opening.fast_castle", "opening.trush", "transition.boom"}:
            reads[level] = _read(level, detail, orders, catalog, civ, limits)
        else:
            nonmilitary.add(level)

    transition = reads.get("boom") or reads.get("transition")
    results = []
    for key in COHERENCE_IDS:
        read = reads.get("opening" if key in (OPENING, PIVOT) else "transition")
        if key == ECONOMY:
            read = transition
        params = None
        if read and key == PIVOT and transition and transition.end > read.end:
            start = transition.hypothesis["window"]["from_s"]
            if participant.get("signals", {}).get("transition_window_truncated"):
                limits.add("follow_window_incomplete")
            elif start >= read.end and covered(start, transition.end):
                outcome = ("economic_path" if transition.line == "boom" else
                           "same_line" if read.root == transition.root else "new_line")
                observed = dict(origin=read.line, destination=transition.line, origin_root=read.root,
                                destination_root=transition.root, label=transition.hypothesis["label"],
                                military=sum(row.amount for row in transition.orders if row.military_class),
                                evidence="reconstructed")
                params = _params(read, start, transition.end, outcome, observed, transition.orders)
        elif read and key != PIVOT:
            end = read.end + thresholds["coherence_follow_s"]
            if covered(read.end, end):
                follow = [row for row in orders if read.end <= row.t_ms / 1000 < end]
                params = _follow(read, follow, end, thresholds["coherence_units_min"],
                                 catalog, civ, limits, economy=key == ECONOMY)
        if params:
            checks.record(key, "flagged" if "review" in params else "clear")
            results.append((key, params))
        elif ((key == TRANSITION and "transition" in nonmilitary)
              or (key in (OPENING, PIVOT) and "opening" in nonmilitary)):
            checks.record(key, "no_opportunity")
        else:
            checks.record(key, "insufficient")
    return sorted(results, key=lambda pair: "review" not in pair[1])
