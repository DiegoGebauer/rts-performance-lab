"""Puntos de revisión experimentales sobre episodios de destinos ordenados."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import dist
from typing import Any

from .spatial import chronology

Row = dict[str, Any]


@dataclass(frozen=True)
class ReviewOptions:
    id: str = "review/1"
    lead_ms: int = 10_000
    follow_ms: int = 30_000
    pause_ms: int = 20_000
    shift_tiles: float = 20
    min_new_group_ids: int = 3
    context_ms: int = 30_000
    context_tiles: float = 25
    suppression_ms: int = 45_000
    suppression_tiles: float = 25
    primary_count: int = 8
    first_identified_target: float = 3
    new_target_category: float = 2
    resumed_after_pause: float = 2
    target_area_shift: float = 1
    group_joined: float = 1
    approach_without_target: float = .5
    rival_orders_nearby: float = 1
    fortification_ordered: float = 1
    production_change_nearby: float = .5


OPTIONS = ReviewOptions()
TARGET_CATEGORIES = {"enemy_villager", "enemy_building", "enemy_military"}


def windows(rows, time_key="t_ms"):
    times = [row[time_key] for row in rows]

    def between(start, end):
        return rows[bisect_left(times, start):bisect_right(times, end)]

    return between


def _candidates(rows):
    previous = None
    groups: set[str] = set()
    categories: set[str] = set()
    candidates = []
    for i, order in enumerate(rows):
        reasons = []
        if "hostile_target" in order["signals"]:
            category = order["target_class"]
            if previous is None:
                reasons.append("first_identified_target")
            else:
                if category in TARGET_CATEGORIES and category not in categories:
                    reasons.append("new_target_category")
                if order["t_ms"] - previous["t_ms"] >= OPTIONS.pause_ms:
                    reasons.append("resumed_after_pause")
                if dist(order["point"], previous["point"]) >= OPTIONS.shift_tiles:
                    reasons.append("target_area_shift")
            previous = order
            categories.add(category)
        if i and order["group"] not in groups and len(order["ids"]) >= OPTIONS.min_new_group_ids:
            reasons.append("group_joined")
        groups.add(order["group"])
        if reasons:
            candidates.append((order, reasons))
    if previous is None:
        candidates.insert(0, (rows[0], ["approach_without_target"]))
    return candidates


def _rank(row):
    return (-row["score"], -row["target_orders"], -row["distinct_ids"], row["t_ms"], row["seq"])


def _suppress(candidates):
    accepted: list[Row] = []
    by_time: dict[int, list[Row]] = defaultdict(list)
    for point in sorted(candidates, key=_rank):
        bucket = point["t_ms"] // OPTIONS.suppression_ms
        neighbors = (other for b in (bucket - 1, bucket, bucket + 1) for other in by_time[b]
                     if abs(point["t_ms"] - other["t_ms"]) < OPTIONS.suppression_ms
                     and dist(point["point"], other["point"]) <= OPTIONS.suppression_tiles)
        strongest = min(neighbors, key=lambda row: row["rank"], default=None)
        if strongest is not None:
            strongest["absorbed"] += 1
            strongest["absorbed_reasons"].update(point["reasons"])
            continue
        point.update(rank=len(accepted) + 1, absorbed=0, absorbed_reasons=Counter())
        accepted.append(point)
        by_time[bucket].append(point)
    for point in accepted:
        point["absorbed_reasons"] = dict(sorted(point["absorbed_reasons"].items()))
    return sorted(accepted, key=chronology)


def build(episodes, events, context, activity, limitations) -> list[Row]:
    indexed = {ep["id"]: ep for ep in episodes}
    by_episode = {ep["id"]: windows(ep["rows"]) for ep in episodes}
    episode_orders = windows(sorted(
        (dict(order, episode=ep["id"]) for ep in episodes for order in ep["rows"]), key=chronology))
    fortifications = windows([e for e in events if e["type"] == "forward_fortification"], "start_ms")
    production = windows(sorted([*context, *activity], key=chronology))
    candidates = []
    for episode in episodes:
        own_orders = by_episode[episode["id"]]
        for order, reasons in _candidates(episode["rows"]):
            t, point, player = order["t_ms"], order["point"], order["player"]
            near = t - OPTIONS.context_ms, t + OPTIONS.context_ms
            related = {o["episode"] for o in episode_orders(*near)
                       if o["player"] != player and dist(o["point"], point) <= OPTIONS.context_tiles}
            if related:
                reasons.append("rival_orders_nearby")
            if any(e["point"] is not None and dist(e["point"], point) <= OPTIONS.context_tiles
                   for e in fortifications(*near)):
                reasons.append("fortification_ordered")
            involved = [episode, *sorted((indexed[key] for key in related),
                                         key=lambda ep: (ep["start_ms"], ep["rows"][0]["seq"]))]
            players = sorted({ep["player"] for ep in involved})
            if any(r["player"] in players for r in production(*near)):
                reasons.append("production_change_nearby")
            start, end = t - OPTIONS.lead_ms, t + OPTIONS.follow_ms
            following = own_orders(t, end)
            associated_orders = sorted((o for ep in involved for o in by_episode[ep["id"]](start, end)),
                                       key=chronology)
            candidates.append(dict(
                id=f"review-{order['seq']}", seq=order["seq"], t_ms=t, from_ms=start, to_ms=end,
                point=point, zone=order["zone"], players=players, reasons=reasons,
                evidence_tier="identified_target" if "hostile_target" in order["signals"] else "proximity_only",
                score=sum(getattr(OPTIONS, reason) for reason in reasons),
                episodes=[{k: ep[k] for k in ("id", "player", "start_ms", "end_ms")} for ep in involved],
                order_seqs=[o["seq"] for o in associated_orders], claim="review_suggestion", evidence="estimated",
                validation="not_validated", limitations=[*limitations, "heuristic_association"],
                target_orders=sum("hostile_target" in o["signals"] for o in following),
                distinct_ids=len({ident for o in following for ident in o["ids"]}),
            ))
    return [{k: v for k, v in row.items() if k not in {"seq", "target_orders", "distinct_ids"}}
            for row in _suppress(candidates)]
