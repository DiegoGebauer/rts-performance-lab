import re
from collections import Counter
from typing import Any, cast

from .schemas import (
    Age, AgeProduction, AgeUp, BuildEvent, Compatibility, Completeness, Header, IdleTC,
    MatchAnalysis, Metric, Player, Production, Reason, State, Suppressed, Unreadable, metric,
)

Row = dict[str, Any]
Tables = dict[str, list[Row]]
AGES: tuple[Age, ...] = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
ORDERS_NOTE = "órdenes emitidas, no unidades producidas"
NO_AGES = "No se detectó la llegada a cada edad. Puede deberse a incompatibilidad del formato."
NO_CATALOG = "La versión de guardado no está validada para usar el catálogo."
SUPPRESSED = ("civ", "map", "game_build", "age_ups.order_s", "age_ups.effective_start_s",
              "production", "idle_tc", "build_order")
LABELS = {"complete": "Partida completa", "awaiting_end": "Grabación incompleta",
          "end_unverified": "Final no verificable"}
REASONS = {
    "complete": "El tiempo del postgame coincide con la duración del cuerpo.",
    "awaiting_end": "Aún no se encontró el postgame.",
    "end_unverified": "El postgame no confirma la duración del cuerpo.",
}


def unreadable(meta: Row) -> Unreadable:
    # Las excepciones del parser pueden interpolar texto del archivo o rutas.
    stages: dict[str, Reason] = {"header": "header", "meta": "meta", "body": "body"}
    reasons: list[Reason] = list(dict.fromkeys(stages[stage] for error in meta.get("errors", [])
                                               if (stage := error.partition(":")[0]) in stages))
    if not reasons:
        reasons.append("inconsistent_header")
    return Unreadable(reasons=reasons)


def seconds(value: int | float | None, evidence: str = "observed") -> Metric:
    return metric(value / 1000 if value is not None else None, evidence, unit="s")


def postgame_rating(value: int | None) -> Metric:
    if value is None or value <= 0:
        return metric(None, note="El postgame no incluye rating.")
    return metric(value, note="Rating del postgame.")


def age_at(time_ms: int, arrivals: dict[Age, int]) -> Age:
    current = AGES[0]
    for age in AGES[1:]:
        if age in arrivals and time_ms >= arrivals[age]:
            current = age
    return current


def production(players: set[int], tables: Tables, arrivals: dict[int, dict[Age, int]]) -> list[Production]:
    villagers: Counter[tuple[int, Age]] = Counter()
    houses: Counter[tuple[int, Age]] = Counter()
    for row in tables.get("production_orders", []):
        if row.get("category") == "villager" and row["player"] in players:
            player = row["player"]
            villagers[player, age_at(row["t_ms"], arrivals[player])] += row["amount"]
    for row in tables.get("build_order", []):
        if row["kind"] == "build" and row["what"] == "House" and row["player"] in players:
            player = row["player"]
            houses[player, age_at(row["t_ms"], arrivals[player])] += 1

    def count(value: int | None) -> Metric:
        return metric(value, note=ORDERS_NOTE)

    result = []
    for player in sorted(players):
        by_age = None
        if arrivals[player]:
            reached = {AGES[0]} | set(arrivals[player])
            by_age = [
                AgeProduction(
                    age=age,
                    villager_orders=count(villagers[player, age]
                                          if age in reached and "production_orders" in tables else None),
                    house_orders=count(houses[player, age] if age in reached and "build_order" in tables else None),
                )
                for age in AGES
            ]
        result.append(Production(
            player=player,
            villager_orders=count(sum(villagers[player, age] for age in AGES)
                                  if "production_orders" in tables else None),
            house_orders=count(sum(houses[player, age] for age in AGES) if "build_order" in tables else None),
            by_age=by_age,
        ))
    return result


def idle_issues(players: set[int], rows: list[Row]) -> list[str]:
    missing = players != {r["player"] for r in rows}
    issues = []
    if missing or any(r.get(key) is None for r in rows for key in ("multi_target_orders", "unknown_tc_orders")):
        issues.append("faltan datos para comprobar las órdenes de TC de todos los participantes")
    for key, reason in (("multi_target_orders", "hay órdenes dirigidas a varios TC"),
                        ("unknown_tc_orders", "hay órdenes de TC de duración desconocida")):
        if any(row.get(key) not in (None, 0) for row in rows):
            issues.append(reason)
    if missing or any(row.get("n_tcs") is None for row in rows):
        issues.append("falta el número de TC de algún participante")
    elif len({row["n_tcs"] for row in rows}) > 1:
        issues.append("los participantes tienen distinto número de TC")
    return issues


def idle_by_age(players: set[int], tables: Tables, arrivals: dict[int, dict[Age, int]]) -> list[IdleTC]:
    rows = [r for r in tables.get("idle_tc", []) if r["player"] in players and r["batch_exponent"] == 1.0]
    if not rows:
        return []
    indexed = {(r["player"], r["age"]): r for r in rows}
    issues = idle_issues(players, rows)
    result = []
    for player in sorted(players):
        reached = {AGES[0]} | set(arrivals[player])
        for age in AGES:
            row = indexed.get((player, age), {}) if age in reached else {}
            idle = metric(row.get("idle_s"), row.get("evidence", "estimated"), unit="TC-s")
            result.append(IdleTC(player=player, age=age, idle_s=idle, n_tcs=metric(row.get("n_tcs"), "reconstructed"),
                                 comparable=not issues, issues=issues))
    return result


def build_order(players: set[int], tables: Tables) -> tuple[list[BuildEvent], bool]:
    events = []
    counts: Counter[int] = Counter()
    for row in tables.get("build_order", []):
        player = row["player"]
        if player not in players:
            continue
        counts[player] += 1
        if counts[player] <= 80:
            what = metric(row.get("what"), row["evidence"])
            events.append(BuildEvent(player=player, t_s=seconds(row["t_ms"], row["evidence"]),
                                     kind=row["kind"], what=what, evidence=what.evidence))
    return events, any(count > 80 for count in counts.values())


def adapt(replay: Row, state: State, tables: Tables) -> MatchAnalysis:
    """Proyecta únicamente campos públicos y textos de procedencia conocida."""
    meta = replay["meta"]
    validated = meta.get("header_validated") is True
    complete = state == "complete"
    reason = REASONS[state]
    if state == "end_unverified" and meta.get("postgame_status") == "unreadable":
        reason = "No se pudo leer el postgame."
    warnings = [] if complete else ["El final no está confirmado. La duración puede ser parcial."]
    notes = [] if validated else [NO_CATALOG]
    warnings.extend(notes)

    game_version = meta.get("game_version_header")
    # El motor toma esta etiqueta de siete bytes sin validar su sufijo.
    if not isinstance(game_version, str) or not re.fullmatch(r"VER [0-9.]{3}", game_version):
        game_version = None
    mode = meta.get("mode")
    header = Header(
        mode=metric(mode if mode in ("ranked_1v1", "ranked_team") else None, "reconstructed"),
        map=metric(meta.get("map_name") if validated and meta.get("map_status") == "ok" else None),
        duration_s=seconds(meta.get("duration_ms"), "observed" if complete else "reconstructed"),
        game_build=metric(meta.get("game_build") if validated else None),
        save_version=metric(meta.get("save_version")), game_version=metric(game_version),
        header_validated=validated,
    )
    players = [
        Player(number=p["number"], alias=f"Jugador {p['number']}",
               civ=metric(p.get("civ") if validated else None),
               rating=postgame_rating(p.get("rating_postgame")))
        for p in sorted(replay["players"], key=lambda p: p["number"])
    ]
    numbers = {p.number for p in players}
    arrivals: dict[int, dict[Age, int]] = {number: {} for number in numbers}
    ages = []
    for row in tables.get("age_ups", []) if complete else []:
        player, raw_age, arrival = row["player"], row["age"], row["arrival_ms"]
        if player not in numbers or raw_age not in AGES[1:] or arrival is None:
            continue
        age = cast(Age, raw_age)
        arrivals[player][age] = arrival
        ages.append(AgeUp(player=player, age=age, order_s=seconds(row.get("order_ms") if validated else None),
                          arrival_s=seconds(arrival),
                          effective_start_s=seconds(row.get("effective_start_ms") if validated else None,
                                                    "reconstructed")))

    show_catalog_tables = complete and validated
    events, truncated = build_order(numbers, tables) if show_catalog_tables else ([], False)
    return MatchAnalysis(
        completeness=Completeness(state=state, label=LABELS[state], reasons=[reason]),
        header=header,
        compatibility=Compatibility(catalog="validated" if validated else "unvalidated", notes=notes,
                                    suppressed=[] if validated else [
                                        Suppressed(field=field, reason=NO_CATALOG) for field in SUPPRESSED]),
        players=players,
        age_ups=ages,
        age_ups_status="available" if ages else "none_detected",
        age_ups_note=None if ages else NO_AGES,
        production=production(numbers, tables, arrivals) if show_catalog_tables else [],
        idle_tc=idle_by_age(numbers, tables, arrivals) if show_catalog_tables else [],
        build_order=events,
        build_order_truncated=truncated,
        warnings=warnings,
    )
