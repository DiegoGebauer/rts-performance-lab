"""Proyecciones de las tablas del motor, ejecutables también sin pandas."""

import re
from collections import Counter, defaultdict
from typing import Any, Literal

Age = Literal["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"]
AGES: tuple[Age, ...] = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
AGE_ES = dict(zip(AGES, ("Oscura", "Feudal", "Castillos", "Imperial")))
AGE_KEYS = ("dark", "feudal", "castle", "imperial")
ORDERS_NOTE = "Órdenes emitidas, no unidades producidas."
AMOUNTS_NOTE = "Dos lecturas sin verificar del campo amount: total y por edificio."
COMMANDS_NOTE = "Comandos registrados por minuto. No es eAPM."
NO_AGES = "No se detectó la llegada a cada edad. Puede deberse a incompatibilidad del formato."
EXTRA = {"BUY": "Compra en el mercado", "SELL": "Venta en el mercado", "RESIGN": "Rendición",
         "DELETE": "Borrado", "TOWN_BELL": "Campana"}
MARKET_RESOURCES = {0: "food", 1: "wood", 2: "stone", 3: "gold"}
MILITARY_TECHS = {
    "Man-at-Arms", "Long Swordsman", "Two-Handed Swordsman", "Champion", "Pikeman", "Halberdier",
    "Crossbowman", "Arbalester", "Elite Skirmisher", "Light Cavalry", "Hussar", "Heavy Cavalry Archer",
    "Parthian Tactics", "Thumb Ring", "Forging", "Iron Casting", "Blast Furnace", "Fletching",
    "Bodkin Arrow", "Bracer", "Scale Mail Armor", "Chain Mail Armor", "Plate Mail Armor",
    "Padded Archer Armor", "Leather Archer Armor", "Ring Archer Armor", "Scale Barding Armor",
    "Chain Barding Armor", "Plate Barding Armor", "Bloodlines", "Husbandry", "Squires", "Gambesons",
    "Arson", "Ballistics", "Chemistry", "Siege Engineers", "Conscription", "Murder Holes",
    "Heated Shot", "Elite Cavalry Archer",
}
VILLAGER_LABEL = re.compile(r"Villager x\d+ \(acum\. \d+\)")
TRAIN_QUANTITY = re.compile(r" x\d+(?= \(acum\. \d+\)$|$)")
Row = dict[str, Any]
Tables = dict[str, list[Row]]


def age_at(time_ms: int, arrivals: dict[Age, int]) -> Age:
    current = AGES[0]
    for age in AGES[1:]:
        if age in arrivals and time_ms >= arrivals[age]:
            current = age
    return current


def amount_pair(row: Row) -> tuple[int, int]:
    amount = row["amount"]
    return amount, amount * max(1, len(set(row.get("building_ids") or [])))


def order_amounts(rows: list[Row]) -> tuple[int, int]:
    total = per_building = 0
    for row in rows:
        a, b = amount_pair(row)
        total += a
        per_building += b
    return total, per_building


def amount_value(total: int, per_building: int) -> int | str:
    return total if total == per_building else f"{total} o {per_building}"


def metric_data(value, evidence="observed", *, note=None, unit=None) -> Row:
    return dict(value=value, evidence=evidence if value is not None else "unknown", note=note, unit=unit)


def cum_orders(rows: list[Row], players: list[int], duration_ms: int, *, houses=False) -> Row:
    groups = defaultdict(list)
    for row in rows:
        groups[row["player"]].append(row)
    points = []
    for player in players if rows else []:
        total = per_building = 0
        points.append(dict(player=player, minute=0.0, total=0, per_building=None))
        for row in sorted(groups[player], key=lambda r: r["t_ms"]):
            a, b = (1, 1) if houses else amount_pair(row)
            total += a
            per_building += b
            points.append(dict(player=player, minute=row["t_ms"] / 60_000, total=total,
                               per_building=None if total == per_building else per_building))
        if duration_ms:
            points.append(dict(points[-1], minute=duration_ms / 60_000))
    return dict(evidence="observed" if houses else "reconstructed",
                note=ORDERS_NOTE if houses else f"{ORDERS_NOTE} {AMOUNTS_NOTE}", points=points)


def unit_distribution(military: list[Row]) -> list[Row]:
    groups = defaultdict(list)
    for row in military:
        groups[row["player"], row.get("unit")].append(row)
    rows = []
    for (player, unit), group in groups.items():
        total, per_building = order_amounts(group)
        rows.append(dict(player=player, unit=unit, ordered_total=total, ordered_per_building=per_building,
                         first_order_s=min(r["t_ms"] for r in group) / 1000, evidence="reconstructed"))
    return rows


def military_techs(tables: Tables, players: list[int]) -> list[Row]:
    return [dict(player=r["player"], t_s=r["t_ms"] / 1000, tech=r["tech"],
                 is_military=r["tech"] in MILITARY_TECHS, evidence="observed")
            for r in tables.get("research_orders", [])
            if r["player"] in players and not r.get("is_age_up")]


def market_orders(extra: list[Row] | None, players: list[int]) -> dict[int, Row] | None:
    if extra is None:
        return None
    counts = Counter((r["player"], r["action"]) for r in extra if r["action"] in ("BUY", "SELL"))
    if not counts:
        return {}
    resources = Counter((r["player"], r["action"], resource) for r in extra if r["action"] in ("BUY", "SELL")
                        if (resource := MARKET_RESOURCES.get(r.get("resource"))) is not None)
    return {n: dict(buys=metric_data(counts[n, "BUY"]), sells=metric_data(counts[n, "SELL"]),
                    resources=[dict(resource=resource, kind="buys" if action == "BUY" else "sells", orders=metric_data(total))
                               for (player, action, resource), total in sorted(resources.items()) if player == n]) for n in players}


def orders_for_display(tables: Tables, arrivals: dict[int, dict[Age, int]]) -> tuple[list[Row], list[Row]]:
    production = {(r["player"], r["seq"], r["t_ms"]): r for r in tables.get("production_orders", []) if "seq" in r}
    build, timeline = [], []
    for row in tables.get("build_order", []):
        player, time, kind, what = (row[key] for key in ("player", "t_ms", "kind", "what"))
        if player not in arrivals:
            continue
        if kind == "research" and what in AGES:
            kind = "age"
        order = production.get((player, row.get("seq"), time)) if kind == "train" else None
        total, per_building = amount_pair(order) if order is not None else (None, None)
        event = dict(player=player, t_s=time / 1000, kind=kind, what=what,
                     age=age_at(time, arrivals[player]), evidence="observed")
        if what is None:
            event["evidence"] = "unknown"
        elif total != per_building:
            event["evidence"] = "reconstructed"
        build.append(dict(event, qty_total=total, qty_per_building=per_building))
        if kind == "train" and (order or {}).get("category") == "villager":
            continue
        if kind == "train" and VILLAGER_LABEL.fullmatch(what or ""):
            continue
        if what is not None and total is not None and per_building is not None and total != per_building:
            event["what"] = TRAIN_QUANTITY.sub(f" x{amount_value(total, per_building)}", what, count=1)
        timeline.append(event)
    return sorted(build, key=lambda r: r["t_s"]), timeline


def timeline_events(timeline: list[Row], extra: list[Row] | None, arrivals: dict[int, dict[Age, int]]) -> list[Row]:
    events = list(timeline)
    for player, ages in arrivals.items():
        for age, time in ages.items():
            events.append(dict(player=player, t_s=time / 1000, kind="age", what=f"Llegada a {AGE_ES[age]}",
                               age=age, evidence="observed"))
    for row in extra or ():
        player, time, action = row["player"], row["t_ms"], row["action"]
        if player in arrivals and action in EXTRA:
            events.append(dict(player=player, t_s=time / 1000, kind="market" if action in ("BUY", "SELL") else "other",
                               what=EXTRA[action], age=age_at(time, arrivals[player]), evidence="observed"))
    return sorted(events, key=lambda r: r["t_s"])


def activity(res: Row, players: list[int], duration_ms: int) -> Row:
    per_minute = []
    if res.get("activity"):
        counts = {(r["player"], r["minute"]): r["n"] for r in res["activity"]}
        per_minute = [dict(player=n, minute=m, commands=counts.get((n, m), 0), evidence="observed")
                      for n in players for m in range(duration_ms // 60_000)]
    by_type = [dict(player=r["player"], action=r["action"], n=r["n"], evidence="observed")
               for r in res.get("action_counts") or () if r["player"] in players]
    totals: Counter[int] = Counter()
    for row in by_type:
        totals[row["player"]] += row["n"]
    cpm = {n: metric_data(round(totals[n] / (duration_ms / 60_000), 1), note=COMMANDS_NOTE, unit="comandos/min")
           if n in totals and duration_ms else metric_data(None, note="Sin registro de actividad o duración.")
           for n in players}
    return dict(per_minute=per_minute, commands_per_min=cpm, by_type=by_type)


def participant_rows(players: list[int], arrivals: dict[int, dict[Age, int]], villagers: list[Row],
                     units: list[Row], houses: list[Row], cpm: dict[int, Row], duration_ms: int) -> list[Row]:
    rows = []

    def add(key, label, evidence, values):
        rows.append(dict(key=key, label=label, evidence=evidence,
                         values=[dict(player=n, metric=m) for n, m in zip(players, values)]))

    for key, age in zip(AGE_KEYS[1:], AGES[1:]):
        times = [arrivals[n].get(age) for n in players]
        if any(time is not None for time in times):
            add(f"age_arrival_{key}", f"Llegada a {AGE_ES[age]}", "observed",
                [metric_data(t / 1000 if t is not None else None, unit="s", note=NO_AGES if t is None else None)
                 for t in times])
    groups = {n: [r for r in units if r["player"] == n] for n in players}
    if units:
        add("first_military_order", "Primera orden militar", "observed",
            [metric_data(min(r["first_order_s"] for r in groups[n]) if groups[n] else None,
                         unit="s", note=ORDERS_NOTE if groups[n] else "Sin órdenes militares registradas.") for n in players])
    if duration_ms >= 600_000 and villagers:
        add("villagers_by_10", "Aldeanos pedidos hasta el minuto 10", "reconstructed",
            [metric_data(amount_value(*order_amounts([r for r in villagers if r["player"] == n and r["t_ms"] <= 600_000])),
                         "reconstructed", note=AMOUNTS_NOTE) for n in players])
    if units:
        add("military_orders", "Unidades militares pedidas", "reconstructed",
            [metric_data(amount_value(sum(r["ordered_total"] for r in groups[n]),
                                      sum(r["ordered_per_building"] for r in groups[n])) if groups[n] else None,
                         "reconstructed", note=AMOUNTS_NOTE if groups[n] else "Sin órdenes militares registradas.")
             for n in players])
    if houses:
        counts = Counter(r["player"] for r in houses)
        add("houses_ordered", "Casas ordenadas", "observed", [metric_data(counts[n], note=ORDERS_NOTE) for n in players])
    if any(m["value"] is not None for m in cpm.values()):
        add("commands_per_min", "Comandos/min (no es eAPM)", "observed", [cpm[n] for n in players])
    return rows


def project(res: Row, arrivals: dict[int, dict[Age, int]]) -> tuple[Row, list[Row]]:
    tables = res["tables"]
    players = sorted(arrivals)
    duration = res["meta"].get("duration_ms") or 0
    extra = res.get("timeline_extra")
    production = [r for r in tables.get("production_orders", []) if r["player"] in arrivals]
    villagers = [r for r in production if r.get("category") == "villager"]
    military = [r for r in production if r.get("category") == "military_or_other"]
    houses = [r for r in tables.get("build_order", [])
              if r["player"] in arrivals and r["kind"] == "build" and r["what"] == "House"]
    build, timeline = orders_for_display(tables, arrivals)
    units = unit_distribution(military)
    commands = activity(res, players, duration)
    return dict(
        comparison=participant_rows(players, arrivals, villagers, units, houses, commands["commands_per_min"], duration),
        economy=dict(villager_series=cum_orders(villagers, players, duration),
                     house_series=cum_orders(houses, players, duration, houses=True),
                     market=market_orders(extra, players)),
        military=dict(units=units, series=cum_orders(military, players, duration),
                      techs=military_techs(tables, players)),
        build_order_totals=dict(Counter(row["player"] for row in build)),
        timeline=timeline_events(timeline, extra, arrivals),
        activity=commands,
    ), build

