import re
from collections import Counter
from typing import Any, cast

from mgz.fast import Action
from rtslab.duel import NO_DUEL, is_confirmed_duel
from rtslab.events.parse import HEADER_PARSER
from rtslab.knowledge.refdata import dataset_id
from rtslab.validation.manual import primary_idle_rows

from .schemas import (
    AgeProduction, AgeUp, BuildEvent, ChildAnalysis, Compatibility, Completeness, Header, IdleSensitivity,
    IdleTC, INVESTMENT_ORDER, Limitation, Metric, Participant, Player, Production, PROFILE_PATTERN, Reason, Result,
    State, StoredAnalysis, Suppressed, Technical, Unreadable, metric,
)
from .version import versions
from .views import AGES, EXTRA, NO_AGES, Age, Tables, age_at, project

Row = dict[str, Any]
ORDERS_NOTE = "órdenes emitidas, no unidades producidas"
IDLE_NOTE = ("Estimación, no medición: supone colas nominales sin cancelaciones, rechazos por recursos o población, "
             "ni bonos de civilización. Las comparaciones con otra versión del juego mostraron diferencias; "
             "su magnitud y sentido en este build no están validados.")
LIMITATIONS = (
    ("housed", "Nuestro motor actual no puede detectar los bloqueos de población (housed) de forma fiable a partir de la grabación."),
    ("resources", "Nuestro motor actual no puede reconstruir los recursos disponibles de forma fiable a partir de la grabación."),
    ("population", "Nuestro motor actual no puede reconstruir la población real de forma fiable a partir de la grabación."),
    ("army_alive", "Nuestro motor actual no puede determinar el ejército vivo de forma fiable a partir de la grabación."),
    ("damage", "Nuestro motor actual no puede medir el daño de forma fiable a partir de la grabación."),
    ("casualties", "Nuestro motor actual no puede contar las bajas de forma fiable a partir de la grabación."),
    ("orders", "Las órdenes emitidas no indican cuántas unidades se produjeron."),
    ("idle_tc", IDLE_NOTE),
)
NO_CATALOG = "La versión de guardado no está validada para usar el catálogo."
SUPPRESSED = ("civ", "map", "game_build", "age_ups.order_s", "age_ups.effective_start_s",
              "age_ups.queue_wait_s", "age_ups.implied_speed", "production", "idle_tc", "build_order",
              "economy.villager_series", "economy.house_series", "military", "technical.idle_sensitivity")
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
    return metric(value / 1000 if value is not None else None, evidence, unit="s",
                  note=None if value is not None else "Tiempo no disponible en el análisis.")


def postgame_rating(value: int | None) -> Metric:
    if value is None or value <= 0:
        return metric(None, note="El postgame no incluye rating.")
    return metric(value, note="Rating del postgame.")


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
        return metric(value, note=ORDERS_NOTE if value is not None else "Sin datos para este recuento.")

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


def idle_issues(players: set[int], rows: list[Row], *, age_rows: list[Row] | None = None) -> list[str]:
    missing = players != {r["player"] for r in rows}
    issues = []
    if missing or any(r.get(key) is None for r in rows for key in ("multi_target_orders", "unknown_tc_orders")):
        issues.append("faltan datos para comprobar las órdenes de TC de todos los participantes")
    for key, reason in (("multi_target_orders", "hay órdenes dirigidas a varios TC"),
                        ("unknown_tc_orders", "hay órdenes de TC de duración desconocida")):
        if any(row.get(key) not in (None, 0) for row in rows):
            issues.append(reason)
    count_rows = rows if age_rows is None else age_rows
    count_key = "n_tcs_identified"
    if any(count_key not in row and row.get("algorithm_version", 1) < 4 for row in count_rows):
        count_rows, count_key = rows, "n_tcs"
    if missing or any(row.get(count_key) is None for row in count_rows):
        issues.append("falta el número de TC de algún participante")
    elif len({row[count_key] for row in count_rows}) > 1:
        issues.append("los participantes tienen distinto número de TC")
    return issues


def idle_by_age(players: set[int], tables: Tables, arrivals: dict[int, dict[Age, int]]) -> list[IdleTC]:
    from rtslab.analysis.age_estimate import IDLE_BOUND_EXCEEDED_ISSUE, IDLE_ESTIMATED_BOUNDARY_ISSUE

    rows = [r for r in primary_idle_rows(tables.get("idle_tc", []))
            if r["player"] in players and r["batch_exponent"] == 1.0]
    if not rows:
        return []
    indexed = {(r["player"], r["age"]): r for r in rows}
    estimated = {(r["player"], r["age"]) for r in tables.get("age_estimates", [])
                 if r["status"] == "bounded"}
    reached = {(player, age) for player in players for age in (AGES[0], *arrivals[player])} | estimated
    algorithm_version = rows[0].get("algorithm_version", 1)
    issues_by_age = {
        age: idle_issues(players, rows, age_rows=None if algorithm_version < 4 else [
            row for (player, row_age), row in indexed.items() if row_age == age and (player, age) in reached
        ])
        for age in AGES
    }
    stale = algorithm_version < versions().idle_tc_version
    result = []
    for player in sorted(players):
        for age in AGES:
            row = indexed.get((player, age), {}) if (player, age) in reached else {}
            row_issues = list(issues_by_age[age])
            if row.get("boundary") == "estimated":
                row_issues.append(IDLE_ESTIMATED_BOUNDARY_ISSUE)
            if row.get("bound_exceeded"):
                row_issues.append(IDLE_BOUND_EXCEEDED_ISSUE)
            idle = metric(row.get("idle_s"), "estimated", unit="TC-s",
                          note=None if row.get("idle_s") is not None else "Sin estimación para esta edad.")
            result.append(IdleTC(player=player, age=age, idle_s=idle,
                                 n_tcs=metric(row.get("n_tcs"), "reconstructed"),
                                 n_tcs_identified=metric(row.get("n_tcs_identified"), "reconstructed"),
                                 tc_equivalent=metric(row.get("tc_equivalent"), "reconstructed"),
                                 comparable=not row_issues, issues=row_issues, note=IDLE_NOTE,
                                 algorithm_version=algorithm_version, stale=stale))
    return result


def result_summary(meta: Row, players: set[int], duel: bool, complete: bool,
                   resign_commands: list[int] | None) -> Result:
    resigned = sorted(players.intersection(meta.get("resigned") or []))
    winner = meta.get("winner")
    if (complete and duel and len(players) == 2 and len(resigned) == 1 and winner in players - set(resigned)
            and (resign_commands is None or resign_commands == resigned)):
        return Result(state="determined", winner=winner, resigned=resigned, source="RESIGN (inferido)",
                      reliability="medium", evidence="reconstructed", note="Resultado inferido de una rendición.")
    if not complete:
        note = "El final de la partida no está confirmado."
        source = "no determinado"
    elif not duel:
        note = "El resultado solo se infiere en un duelo confirmado."
        source = NO_DUEL
    else:
        note = "Se requiere una única rendición de un participante y un ganador inferido por el motor."
        source = (f"RESIGN anómalo {resigned} (no se infiere ganador)" if resigned else "sin RESIGN: desconocido")
    return Result(state="unknown", winner=None, resigned=resigned, source=source, reliability="none",
                  evidence="unknown", note=note)


def event_summary(events: list[Row], players: set[int]) -> Row:
    minutes: Counter[tuple[int, int]] = Counter()
    actions: Counter[tuple[int, str]] = Counter()
    extra = []
    for event in events:
        player, action, time = event["player"], event["action"], event["t_ms"]
        if player not in players or action not in Action.__members__:
            continue
        minutes[player, time // 60_000] += 1
        actions[player, action] += 1
        if action in EXTRA:
            resource = event.get("p", {}).get("resource_id") if action in ("BUY", "SELL") else None
            extra.append(dict(player=player, action=action, t_ms=time, resource=resource))
    return dict(
        activity=[dict(player=p, minute=m, n=n) for (p, m), n in sorted(minutes.items())],
        action_counts=[dict(player=p, action=a, n=n) for (p, a), n in sorted(actions.items())],
        timeline_extra=extra,
    )


def technical(tables: Tables, arrivals: dict[int, dict[Age, int]]) -> Technical:
    version = versions()
    sensitivity = []
    for row in primary_idle_rows(tables.get("idle_tc", [])):
        player, age = row["player"], row["age"]
        if (row["batch_exponent"] != .8 or player not in arrivals
                or age not in {AGES[0], *arrivals[player]} or row.get("idle_s") is None):
            continue
        sensitivity.append(IdleSensitivity(
            player=player, age=age, batch_exponent=.8, idle_s=row["idle_s"], idle_inner_s=row.get("idle_inner_s"),
            idle_tail_s=row.get("idle_tail_s"), n_tcs=row.get("n_tcs"),
            n_tcs_identified=row.get("n_tcs_identified"), speed=row.get("speed"),
            multi_target_orders=row.get("multi_target_orders"), unknown_tc_orders=row.get("unknown_tc_orders"),
            queue_resync_phantom_s=row.get("queue_resync_phantom_s"), evidence="estimated",
            algorithm_version=row.get("algorithm_version", 1),
        ))
    return Technical(parser=version.parser, header_parser=HEADER_PARSER, refdata=dataset_id(),
                     result_schema=version.result_schema, engine=version.engine, idle_sensitivity=sensitivity)


def adapt(replay: Row, state: State, tables: Tables, *, investment_orders: list[Row] | None = None) -> ChildAnalysis:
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
    duel = is_confirmed_duel(mode, len(replay["players"]))
    header = Header(
        mode=metric(mode if mode in ("ranked_1v1", "ranked_team") else None, "reconstructed"),
        map=metric(meta.get("map_name") if validated and meta.get("map_status") == "ok" else None),
        duration_s=seconds(meta.get("duration_ms"), "observed" if complete else "reconstructed"),
        game_build=metric(meta.get("game_build") if validated else None),
        save_version=metric(meta.get("save_version")), game_version=metric(game_version),
        header_validated=validated, duel_confirmed=duel,
        owner=meta.get("owner") if validated else None,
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
                                                    "reconstructed"),
                          queue_wait_s=metric(row.get("queue_wait_s") if validated else None,
                                              "reconstructed", unit="s",
                                              note="La espera supone una duración nominal del avance." if validated
                                              and row.get("queue_wait_s") is not None else "Espera de cola no disponible."),
                          implied_speed=metric(row.get("implied_speed") if validated else None, "reconstructed",
                                               note=None if validated and row.get("implied_speed") is not None
                                               else "Velocidad implícita no disponible.")))

    show_catalog_tables = complete and validated
    public_tables = tables if show_catalog_tables else {}
    has_events = complete and "events" in replay
    summary = event_summary(replay["events"], numbers) if has_events else {}
    projected, build = project(dict(meta=meta, tables=public_tables, **summary), arrivals)
    resigns = [row["player"] for row in summary["timeline_extra"] if row["action"] == "RESIGN"] if has_events else None
    analysis = StoredAnalysis(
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
        idle_tc=idle_by_age(numbers, public_tables, arrivals) if show_catalog_tables else [],
        warnings=warnings,
        result=result_summary(meta, numbers, duel, complete, resigns),
        technical=technical(public_tables, arrivals),
        limitations=[Limitation(code=code, text=text) for code, text in LIMITATIONS],
        **projected,
    )
    participants = []
    for player in replay["players"]:
        profile_id = player.get("profile_id")
        valid_id = type(profile_id) is int and profile_id > 0 and re.fullmatch(PROFILE_PATTERN, str(profile_id))
        participants.append(Participant(number=player["number"], profile_id=str(profile_id) if valid_id else None,
                                        name=player.get("name") or None))
    return ChildAnalysis(analysis=analysis, build_order=[BuildEvent.model_validate(row) for row in build],
                         participants=participants, investment_orders=[
                             INVESTMENT_ORDER.validate_python(row, strict=True) for row in investment_orders or []
                         ])
