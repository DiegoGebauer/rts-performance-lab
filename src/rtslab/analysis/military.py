"""Reconstrucción experimental de selecciones, entidades y grupos."""

from collections import defaultdict
from functools import lru_cache
from typing import Any

from ..knowledge import refdata
from . import spatial

MILITARY_ACTIONS = {"FORMATION", "STANCE", "PATROL", "STOP", "FOLLOW", "ATTACK_GROUND",
                    "DE_ATTACK_MOVE", "DE_AUTOSCOUT"}
VILLAGER_ACTIONS = {"BUILD", "WALL", "REPAIR"}
BUILDING_ACTIONS = {"DE_QUEUE", "RESEARCH", "GATHER_POINT", "BUY", "SELL", "BACK_TO_WORK", "DELETE"}
GATHER_TARGETS = {"wood", "gold", "stone", "berries"}
EXCLUDED = {"villager", "building", "animal"}
GATHER_RULE = "order_on_initial_resource"
SCOUT_IDS = {448, 751, 1755}  # Scout Cavalry, Eagle Scout, Camel Scout.
GROUP_GAP_MS = 120_000
GROUP_SIMILARITY = 0.5
Row = dict[str, Any]


def aligned(events, commands, *, reuse=True) -> list[Row]:
    if commands.get("status") != "ok" or commands["actions"] != len(events):
        return []
    rows = []
    for event in sorted(events, key=spatial.chronology):
        row = commands["by_seq"].get(event["seq"])
        if row is None or row.get("layout_mismatch"):
            continue
        if event["action"] not in (row["action"], "ERROR"):
            continue
        if row["ids_source"] == "reused" and not reuse:
            row = dict(row, ids=[], ids_source="unknown")
        if "t_ms" in row and row["t_ms"] != event["t_ms"]:
            return []
        rows.append(dict(row, seq=event["seq"], t_ms=event["t_ms"], p=event.get("p", {})))
    return rows


def _value(value, rule, evidence="reconstructed", **extra):
    return dict(value=value, rule=rule, evidence=evidence, **extra)


def _class_rule(row, initial, rules):
    action = row["action"]
    if rules == 2 and action == "BUILD":
        building = row.get("building_id")
        if building == 199:
            return "fishing_ship", "build_fish_trap"
        if building in {598, 1665}:
            return None
    if action in VILLAGER_ACTIONS:
        return "villager", "selected_in_" + action.lower()
    target = initial.get(row.get("target_id"), {})
    if action == "ORDER" and not target.get("off_map") and target.get("category") in GATHER_TARGETS:
        return "villager", GATHER_RULE
    if action in BUILDING_ACTIONS or (action == "SPECIAL" and row.get("order_id") == 4):
        return "building", "selected_in_" + action.lower()
    if action in MILITARY_ACTIONS:
        return "military", "selected_in_" + action.lower()
    return None


def _initial_class(obj):
    if obj["category"] == "villager" or obj["object_id"] in refdata.villager_ids():
        return "villager"
    if obj["class_id"] == 80:
        return "building"
    if obj["category"] in {"herdable", "huntable", "predator"}:
        return "animal"
    if obj["class_id"] == 70 and obj["object_id"] in SCOUT_IDS:
        return "military"
    return None


@lru_cache(maxsize=2048)
def _non_military(unit_id):
    return (unit_id in refdata.villager_ids() or unit_id in {13, 17, 128, 545}
            or refdata.obj(unit_id) in {"Villager", "Fishing Ship", "Trade Cart", "Trade Cog", "Transport Ship"})


def requested_military(rows, civs, catalog=None) -> list[Row]:
    result = []
    for row in rows:
        if row["action"] != "DE_QUEUE":
            continue
        queue = row.get("queue", row.get("p", {}))
        ident, player = queue.get("unit_id"), row["player"]
        if type(ident) is not int or not queue.get("amount", 1) or _non_military(ident):
            continue
        line = catalog.line_root(civs.get(player), ident) if catalog is not None else ident
        result.append(dict(seq=row["seq"], t_ms=row["t_ms"], player=player, unit_id=ident, line=line))
    return result


def _families(selected, entities, requests, initial, civs, catalog):
    lines: dict[int, set[int]] = defaultdict(set)
    unresolved: dict[int, set[int]] = defaultdict(set)
    cursor = 0
    for ident, row in selected.items():
        while cursor < len(requests) and spatial.chronology(requests[cursor]) <= spatial.chronology(row):
            order = requests[cursor]
            key, line = order["player"], order["line"]
            if line is None:
                unresolved[key].add(order["unit_id"])
            else:
                lines[key].add(line)
            cursor += 1
        entity = entities[ident]
        if entity["class"]["value"] != "military" or ident in initial:
            continue
        owner = entity["owner"]["value"]
        candidates = sorted(lines[owner])
        missing = sorted(unresolved[owner])
        known = owner is not None and len(candidates) == 1 and not missing
        reason = ("single_requested_line" if known else "owner_unknown" if owner is None
                  else "unresolved_requested_line" if missing else "multiple_requested_lines"
                  if candidates else "no_requested_line")
        entity["family"] = _value(candidates[0] if known else None, reason,
                                  candidates=candidates, unresolved_unit_ids=missing)
    for ident, obj in initial.items():
        if _initial_class(obj) == "military" and entities[ident]["class"]["value"] == "military":
            unit = obj["object_id"]
            line = catalog.line_root(civs.get(obj["owner"]), unit) if catalog is not None else unit
            entities[ident]["family"] = _value(line, "initial_scout" if line is not None else "line_unavailable",
                                                "reconstructed" if catalog is not None else "observed")


def infer(events, commands, objects, catalog=None, *, players=(), reuse=True, rules=1, until=None) -> dict:
    """Usa las selecciones de la partida completa; la familia se corta en la primera selección."""
    rows = aligned(events, commands, reuse=reuse)
    initial = {o["instance_id"]: o for o in objects}
    civs = {p["number"]: p.get("civ_id", p.get("civ")) for p in players}
    moved = set()
    if rules == 2:
        full_rows = rows if reuse else aligned(events, commands)
        moved = {ident for row in full_rows if row["action"] == "MOVE" for ident in row["ids"]}
    if until is not None:
        rows = [row for row in rows if row["t_ms"] <= until]
    selected: dict[int, Row] = {}
    owners: dict[int, set[int]] = defaultdict(set)
    classes: dict[int, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in rows:
        rule = _class_rule(row, initial, rules)
        player = row["player"]
        if type(player) is not int or (civs and player not in civs):
            continue
        for ident in row["ids"]:
            if ident <= 0:
                continue
            selected.setdefault(ident, row)
            owners[ident].add(player)
            if rule and (row["action"] != "DELETE" or ident not in moved):
                kind, reason = rule
                classes[ident][kind].add(reason)
    entities = {}
    for ident in sorted(initial.keys() | selected.keys()):
        obj = initial.get(ident)
        owner_ids = sorted(owners[ident])
        owner = (_value(None, "multiple_selecting_players", candidates=owner_ids) if len(owner_ids) > 1 else
                 _value(obj["owner"], "initial_header", "observed") if obj is not None else
                 _value(owner_ids[0], "selecting_player") if owner_ids else _value(None, "owner_unknown"))
        evidence = classes[ident]
        kind = _initial_class(obj) if obj is not None else None
        if kind is not None:
            evidence[kind].add("initial_header")
        if rules == 2 and ("military" in evidence or "fishing_ship" in evidence):
            if evidence.get("villager") == {GATHER_RULE}:
                del evidence["villager"]
        if any(k in evidence for k in EXCLUDED) or "fishing_ship" in evidence:
            if kind != "military":
                evidence.pop("military", None)
        if len(evidence) == 1:
            label, reasons = next(iter(evidence.items()))
            classification = _value(label, sorted(reasons)[0] if kind != label else "initial_header",
                                    "observed" if kind == label else "reconstructed", rules=sorted(reasons))
        else:
            classification = _value("unknown", "class_conflict" if evidence else "insufficient_class_evidence",
                                    candidates={k: sorted(v) for k, v in sorted(evidence.items())})
        first = selected.get(ident)
        entities[ident] = dict(id=ident, owner=owner, initial=obj is not None, **{"class": classification},
                               first_selection=None if first is None else first["t_ms"],
                               family=_value(None, "family_unknown"))
        if obj is not None:
            entities[ident]["initial_owner"] = _value(obj["owner"], "initial_header", "observed")
    requests = requested_military(rows, civs, catalog)
    _families(selected, entities, requests, initial, civs, catalog)
    return dict(entities=entities, rows=rows, requests=requests)


def groups(rows, entities, *, military_only=False) -> dict:
    seen: dict[int, list[Row]] = defaultdict(list)
    memberships: dict[int, Row] = {}
    result = []
    for row in rows:
        player, now = row["player"], row["t_ms"]
        if type(player) is not int or row.get("layout_mismatch"):
            continue
        ids = {i for i in row["ids"] if i in entities
               and entities[i]["class"]["value"] not in EXCLUDED | {"fishing_ship"}
               and (not military_only or entities[i]["class"]["value"] == "military")}
        if not ids:
            continue
        active = seen[player] = [g for g in seen[player] if now - g["last_ms"] <= GROUP_GAP_MS]
        scores = [(len(ids & g["last"]) / len(ids | g["last"]), g) for g in active]
        score, match = max(scores, key=lambda item: item[0], default=(0.0, None))
        group: Row
        if match is None or score < GROUP_SIMILARITY:
            group = dict(id=f"p{player}-g{len(result) + 1}", player=player, first_ms=now, first_seq=row["seq"],
                         members=set(), evidence="reconstructed")
            active.append(group)
            result.append(group)
        else:
            group = match
        group["members"].update(ids)
        group.update(last=ids, last_ms=now, last_seq=row["seq"])
        memberships[row["seq"]] = dict(group=group["id"], ids=sorted(ids))
    return dict(groups=[dict({k: v for k, v in g.items() if k != "last"}, members=sorted(g["members"]),
                             last_members=sorted(g["last"])) for g in result], by_seq=memberships)
