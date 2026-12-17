"""Compara observaciones independientes con los huecos publicados por Idle TC."""

import csv
import math
import random
import re
from collections import defaultdict
from statistics import fmean, mean, median, quantiles
from typing import Iterator

from rtslab.analysis.age_estimate import AGE_NAMES
from rtslab.knowledge.refdata import TC_SECONDS
from rtslab.metrics.metrics import IDLE_TC_VERSION
from rtslab.validation.manual import mmss

HEADER = ("step", "clock", "tc", "event", "value", "tag", "note")
TAGS = ("single", "batch", "multi_tc", "age_up", "cancel", "civ_bonus", "housed", "rejected")
COUNT_EVENTS = {"queue", "ignored", "cancel"}
TC_EVENTS = COUNT_EVENTS | {"empty", "busy"}
STALL_EVENTS = {"stall_start", "stall_end"}
AGE_EVENTS = {"age_start", "age_arrival"}
EVENTS = TC_EVENTS | STALL_EVENTS | AGE_EVENTS | {"anchor", "window_start", "window_end"}
CLOCK = re.compile(r"(?:(?P<h>[0-9]+):)?(?P<m>[0-9]{1,2}):(?P<s>[0-5][0-9])(?:\.(?P<d>[0-9]))?")
SYNTHETIC = "synthetic_tool_check"
CONTROLLED = "controlled_session"
SYNTHETIC_BANNER = "Comprobación del funcionamiento de la herramienta con datos sintéticos. No mide la precisión del estimador"
# Tres segundos cubren el ruido de lectura (±1–2 s) más la pausa.
# La cobertura y los mínimos evitan juzgar una etiqueta con escasas observaciones o una sola sesión.
VERDICT_LIMITS = dict(median_abs_s=3, coverage=0.9, matched=5, sessions=2)


def _clock_ms(clock):
    match = CLOCK.fullmatch(clock)
    if not match or (match["h"] is not None and (len(match["m"]) != 2 or int(match["m"]) > 59)):
        raise ValueError("reloj inválido. Usa m:ss, mm:ss o h:mm:ss, con décimas opcionales.")
    return ((int(match["h"] or 0) * 60 + int(match["m"])) * 60 + int(match["s"])) * 1000 + int(match["d"] or 0) * 100


def _event_note(note):
    return note.split(" — ", 1)[0]


def parse_observations(text: str) -> dict:
    """Lee el contenido de un CSV y conserva los números de línea física."""
    meta = dict(source="manual_controlled", role="development")
    metadata_lines = {}
    csv_lines = []
    line_numbers = []
    for line_no, line in enumerate(text.removeprefix("\ufeff").splitlines(keepends=True), 1):
        if line.startswith("#"):
            key, separator, value = line[1:].partition(":")
            if separator:
                metadata_lines[key.strip()] = line_no
                meta[key.strip()] = value.strip()
        elif line.strip():
            csv_lines.append(line)
            line_numbers.append(line_no)

    reader = csv.reader(csv_lines, strict=True)
    line_no = line_numbers[0] if line_numbers else 1
    try:
        if tuple(next(reader, [])) != HEADER:
            raise ValueError(f"se esperaba la cabecera {','.join(HEADER)}.")
        rows = []
        skipped = 0
        while reader.line_num < len(csv_lines):
            line_no = line_numbers[reader.line_num]
            fields = next(reader)
            if len(fields) != len(HEADER):
                raise ValueError("se esperaban siete campos CSV.")
            row = dict(zip(HEADER, (field.strip() for field in fields)))
            if not row["clock"]:
                skipped += 1
                continue
            rows.append(_parse_row(row, line_no))
    except csv.Error:
        raise ValueError(f"Línea {line_no}. CSV mal formado.") from None
    except ValueError as error:
        raise ValueError(f"Línea {line_no}. {error}") from None

    if not meta.get("session"):
        raise ValueError(f"Línea {metadata_lines.get('session', 1)}. Falta el metadato session.")
    for key, options in (("source", {"manual_controlled", "synthetic"}),
                         ("role", {"development", "confirmation"})):
        if meta[key] not in options:
            raise ValueError(f"Línea {metadata_lines[key]}. El metadato {key} es inválido.")
    if meta.get("player") and not re.fullmatch(r"[0-9]+", meta["player"]):
        raise ValueError(f"Línea {metadata_lines['player']}. El metadato player debe ser un número de jugador.")
    return dict(meta=meta, rows=rows, skipped_rows=skipped)


def _parse_row(row, line_no):
    event, tag, tc = row["event"], row["tag"], row["tc"]
    clock = _clock_ms(row["clock"])
    if event not in EVENTS:
        raise ValueError(f"evento desconocido «{event}».")
    if tag and tag not in TAGS:
        raise ValueError(f"etiqueta desconocida «{tag}».")
    if event == "empty" and not tag:
        raise ValueError("empty requiere una etiqueta.")
    if event in TC_EVENTS and not tc:
        raise ValueError(f"{event} requiere un TC.")
    value = None
    if event == "ignored" and not row["value"]:
        row = dict(row, value="1")  # una sola orden por defecto
    if event in COUNT_EVENTS:
        if not re.fullmatch(r"[0-9]+", row["value"]):
            raise ValueError(f"{event} requiere un número entero no negativo en value.")
        value = int(row["value"])
    if event in AGE_EVENTS and _event_note(row["note"]) not in AGE_NAMES[1:]:
        raise ValueError(f"{event} requiere el nombre de la edad en note.")
    if event in STALL_EVENTS and _event_note(row["note"]) not in {"housed", "resources", "other"}:
        raise ValueError(f"{event} requiere housed, resources u other en note.")
    return dict(row, t_ms=clock, value=value, line=line_no)


def _resolve_player(obs_meta, players, explicit):
    selected = explicit if explicit is not None else obs_meta.get("player")
    if selected is None or selected == "":
        civ = obs_meta.get("civ", "").casefold()
        matches = [p for p in players if civ and (p.get("civ") or "").casefold() == civ]
        if len(matches) == 1:
            return matches[0]
        raise ValueError("Indica --player para identificar un único jugador.")
    for p in players:
        if p["number"] == int(selected):
            return p
    raise ValueError("El jugador indicado no existe. Consulta players e indica --player.")


def villager_orders(production, player):
    return [o for o in production if o["player"] == player and o["category"] == "villager"]


def _default_tc_map(production, player):
    first = {}
    for order in sorted(villager_orders(production, player), key=lambda o: o["t_ms"]):
        for tc in order["building_ids"]:
            first.setdefault(tc, order["t_ms"])
    return {f"TC{i}": tc for i, tc in enumerate(sorted(first, key=lambda tc: (first[tc], tc)), 1)}


def _nearest(rows, clock, field, tolerance):
    closest = min(rows, key=lambda row: (abs(row[field] - clock), row[field]), default=None)
    if closest is not None and abs(closest[field] - clock) <= tolerance:
        return closest
    return None


def _orders_by_tc(production, research, ignored: Iterator[dict], tc_map, warnings):
    rejected = defaultdict(set)
    for row in ignored:
        tc = row["tc"]
        # `value` clics que no encolaron nada: las órdenes más cercanas al reloj anotado (±5 s).
        candidates = sorted((o for o in production if tc_map[tc] in o["building_ids"] and id(o) not in rejected[tc]
                             and abs(o["t_ms"] - row["t_ms"]) <= 5000),
                            key=lambda o: (abs(o["t_ms"] - row["t_ms"]), o["t_ms"]))
        chosen = candidates[:row["value"]]
        rejected[tc].update(id(o) for o in chosen)
        if len(chosen) < row["value"]:
            warnings.append(f'Línea {row["line"]}. Solo hay {len(chosen)} de {row["value"]} órdenes ignoradas de {tc} a ±5 s.')
    return {
        tc: sorted(o["t_ms"] for o in (*production, *research) if tc_id in o["building_ids"] and id(o) not in rejected[tc])
        for tc, tc_id in tc_map.items()
    }


def _observed_window(rows):
    if not rows:
        return None
    start = next((r["t_ms"] for r in rows if r["event"] == "window_start"), rows[0]["t_ms"])
    end = next((r["t_ms"] for r in reversed(rows) if r["event"] == "window_end"), rows[-1]["t_ms"])
    if end < start:
        raise ValueError("La ventana de observación termina antes de empezar.")
    return start, end


def _stall_intervals(rows, warnings):
    open_stalls = {}
    intervals = defaultdict(list)
    for row in rows:
        if row["event"] not in STALL_EVENTS:
            continue
        tc, cause = row["tc"], _event_note(row["note"])
        key = tc, cause
        if row["event"] == "stall_start":
            if key in open_stalls:
                warnings.append(f'Línea {row["line"]}. Inicio de bloqueo repetido.')
            open_stalls.setdefault(key, row)
        elif key in open_stalls:
            intervals[tc].append((open_stalls.pop(key)["t_ms"], row["t_ms"], cause))
        else:
            warnings.append(f'Línea {row["line"]}. Fin de bloqueo sin inicio.')
    warnings.extend(f'Línea {row["line"]}. Inicio de bloqueo sin fin.' for row in open_stalls.values())
    return intervals


def _overlap(a, b, start, end):
    return max(0, min(b, end) - max(a, start))


def _stall_overlap(intervals, prev, start):
    covered_until = prev
    duration = 0
    causes = set()
    for a, b, cause in sorted(intervals):
        if _overlap(a, b, prev, start):
            duration += _overlap(a, b, covered_until, start)
            covered_until = max(covered_until, b)
            causes.add(cause)
    return duration / 1000, ", ".join(sorted(causes)) or None


def _compare_segment(empty, rows, orders, gaps, ages, stalls, duration, window_start, tolerance):
    tc, start = empty["tc"], empty["t_ms"]
    next_order = next((t for t in orders if t > start), duration)
    next_observed = next((r["t_ms"] for r in rows if (r["t_ms"], r["line"]) > (start, empty["line"])
                          and (r["event"] == "busy" or r["event"] == "queue" and r["value"] > 0)), duration)
    end = max(start, min(next_order, next_observed, duration))
    prev = next((t for t in reversed(orders) if t < start), window_start)
    observed_s = (end - start) / 1000
    engine_s = sum(_overlap(g["start_ms"], g["end_ms"], start, end) for g in gaps) / 1000
    gap = _nearest(gaps, start, "start_ms", tolerance)
    start_error = (gap["start_ms"] - start) / 1000 if gap is not None else None
    age = gap["age"] if gap is not None else next((a["age"] for a in reversed(ages) if a["arrival_ms"] <= start), "unknown")
    stall_s, cause = _stall_overlap(stalls, prev, start)
    cancel_units = sum(r["value"] for r in rows if r["event"] == "cancel" and prev <= r["t_ms"] <= start)
    ignored_units = sum(r["value"] for r in rows if r["event"] == "ignored" and start <= r["t_ms"] <= end)
    return dict(step=empty["step"], tag=empty["tag"], tc=tc, age=age, note=empty["note"],
                start_ms=start, end_ms=end, engine_gap_start_ms=gap["start_ms"] if gap is not None else None,
                observed_idle_s=observed_s, engine_idle_s=engine_s, idle_error_s=engine_s - observed_s,
                status="matched" if gap is not None else "no_engine_gap", start_error_s=start_error,
                stall_s=stall_s, stall_cause=cause, error_after_stall_s=None if start_error is None else start_error + stall_s,
                cancel_units=cancel_units, cancel_expected_error_s=cancel_units * TC_SECONDS["Villager"],
                ignored_units=ignored_units)


def _age_and_clock_checks(rows, ages, production, warnings):
    checks = []
    samples = []
    by_name = {row["age"]: row for row in ages}
    for row in rows:
        event, observed = row["event"], row["t_ms"]
        if event in AGE_EVENTS:
            name = _event_note(row["note"])
            age = by_name.get(name, {})
            is_start = event == "age_start"
            reference = age.get("effective_start_ms" if is_start else "arrival_ms")
            error = (reference - observed) / 1000 if reference is not None else None
            checks.append(dict(step=row["step"], age=name, event=event, observed_ms=observed,
                               recording_ms=reference, evidence="reconstructed" if is_start else "observed",
                               **{"age_start_error_s" if is_start else "arrival_error_s": error}))
            if not is_start and error is not None:
                samples.append(dict(step=row["step"], event=event, offset_s=error))
        elif event == "anchor":
            order = _nearest(production, observed, "t_ms", 10_000)
            if order is None:
                warnings.append(f'Línea {row["line"]}. Ancla sin orden de producción a ±10 s.')
            else:
                samples.append(dict(step=row["step"], event=event, offset_s=(order["t_ms"] - observed) / 1000))
    offsets = [sample["offset_s"] for sample in samples]
    offset = median(offsets) if offsets else None
    if offset is None:
        warnings.append("Sin ancla de reloj.")
    elif abs(offset) > 2 or max(offsets) - min(offsets) > 2:
        warnings.append("Las muestras del reloj difieren más de 2 s entre sí o el desfase mediano supera 2 s.")
    return checks, dict(clock_offset_s=offset, samples=samples)


def evaluate(obs, analysis, *, player=None, tc_map=None, match_window_s=120) -> dict:
    """Evalúa la tabla de huecos sin cambiar las órdenes ni recalcular Idle TC."""
    if not math.isfinite(match_window_s) or match_window_s < 0:
        raise ValueError("--match-window debe ser un número finito y no negativo.")
    meta = obs["meta"]
    selected = _resolve_player(meta, analysis["players"], player)
    player = selected["number"]
    rows = sorted(obs["rows"], key=lambda r: (r["t_ms"], r["line"]))
    tc_map = _default_tc_map(analysis["production_orders"], player) if tc_map is None else dict(tc_map)
    for row in rows:
        if row["tc"] and row["tc"] not in tc_map:
            known = ", ".join(tc_map) or "ninguno"
            raise ValueError(f'Línea {row["line"]}. TC desconocido «{row["tc"]}». TC conocidos ({known}).')
    window = _observed_window(rows)
    warnings = []
    production = [o for o in analysis["production_orders"] if o["player"] == player]
    research = [o for o in analysis["research_orders"] if o["player"] == player]
    orders = _orders_by_tc(production, research, (r for r in rows if r["event"] == "ignored"), tc_map, warnings)
    duration = analysis["meta"]["duration_ms"]
    if any(r["t_ms"] > duration for r in rows):
        warnings.append("Hay relojes anotados posteriores al final de la grabación.")
    ages = sorted((a for a in analysis["age_ups"] if a["player"] == player), key=lambda a: a["arrival_ms"])
    age_checks, clock = _age_and_clock_checks(rows, ages, production, warnings)
    stalls = _stall_intervals(rows, warnings)
    tc_rows = defaultdict(list)
    for row in rows:
        tc_rows[row["tc"]].append(row)
    player_gaps = [g for g in analysis["idle_tc_gaps"] if g["player"] == player]
    tc_gaps = defaultdict(list)
    for gap in player_gaps:
        tc_gaps[gap["tc_id"]].append(gap)
    segments = []
    for empty in rows:
        if empty["event"] == "empty":
            tc = str(empty["tc"])
            segments.append(_compare_segment(
                empty, tc_rows[tc], orders[tc], tc_gaps[tc_map[tc]], ages,
                stalls[""] + stalls[tc], duration, window[0] if window else 0, match_window_s * 1000,
            ))
    labels = {tc_id: tc for tc, tc_id in tc_map.items()}
    if window is None:
        unobserved = []
    else:
        unobserved = [
            dict(tc=labels.get(gap["tc_id"]), tc_id=gap["tc_id"], start_ms=gap["start_ms"],
                 end_ms=gap["end_ms"], seconds=gap["seconds"])
            for gap in player_gaps if _overlap(*window, gap["start_ms"], gap["end_ms"])
            and not any(tc_map[s["tc"]] == gap["tc_id"]
                        and _overlap(s["start_ms"], s["end_ms"], gap["start_ms"], gap["end_ms"]) for s in segments)
        ]
    civ = meta.get("civ") or selected.get("civ")
    build = meta.get("build") or analysis["meta"].get("game_build")
    role = meta["role"]
    summary_rows = [dict(segment, civ=civ, build=build, role=role) for segment in segments]
    return dict(schema_version=1, kind=SYNTHETIC if meta["source"] == "synthetic" else CONTROLLED,
                session=meta["session"], role=role, civ=civ, build=build, idle_tc_version=IDLE_TC_VERSION,
                player=player, tc_map=tc_map, segments=segments, unobserved_engine_gaps=unobserved,
                queue_observations=[dict(step=r["step"], tc=r["tc"], t_ms=r["t_ms"], value=r["value"])
                                    for r in rows if r["event"] == "queue"],
                age_checks=age_checks, clock=clock, warnings=warnings, skipped_rows=obs["skipped_rows"],
                window=dict(start_ms=window[0], end_ms=window[1]) if window is not None else None,
                evidence=dict(observed_idle_s="reconstructed", engine_idle_s="estimated",
                              unobserved_engine_gaps="estimated", queue_observations="observed"),
                summary=summarize(summary_rows))


def _bootstrap_bias(errors):
    rng = random.Random(20261217)
    means = [fmean(rng.choices(errors, k=len(errors))) for _ in range(2000)]
    percentiles = quantiles(means, n=40, method="inclusive")
    return [percentiles[0], percentiles[-1]]


def _statistics(rows):
    errors = [r["start_error_s"] for r in rows if r["start_error_s"] is not None]
    absolute = sorted(abs(error) for error in errors)
    idle_errors = [r["idle_error_s"] for r in rows]
    n, matched = len(rows), len(errors)
    return dict(n=n, matched=matched, coverage=matched / n if n else None,
                mae=mean(absolute) if matched else None, bias=mean(errors) if matched else None,
                median=median(errors) if matched else None,
                p90=absolute[math.ceil(0.9 * matched) - 1] if matched else None,
                max_abs=absolute[-1] if matched else None,
                idle_error_s=dict(sum=sum(idle_errors), mean=mean(idle_errors) if n else None),
                ci95_bias=_bootstrap_bias(errors) if n >= 8 and matched else None)


def _groups(rows, key):
    result = defaultdict(list)
    for row in rows:
        value = row.get(key)
        result[str(value) if value is not None and value != "" else "unknown"].append(row)
    return result


def summarize(segments, *, group_by=("tag", "age", "civ", "role")) -> dict:
    summary: dict = {"total": _statistics(segments)}
    for key in group_by:
        summary[f"by_{key}"] = {label: _statistics(rows) for label, rows in _groups(segments, key).items()}
    return summary


def aggregate(reports) -> dict:
    if not reports:
        raise ValueError("Indica al menos un informe de sesión.")
    for report in reports:
        if (not isinstance(report, dict) or report.get("schema_version") != 1
                or report.get("kind") not in (CONTROLLED, SYNTHETIC)):
            raise ValueError("Se requiere un informe de sesión del esquema 1.")
    controlled = [r for r in reports if r["kind"] == CONTROLLED]
    included = controlled or reports
    excluded = len(reports) - len(included)
    rows = [dict(s, **{key: r[key] for key in ("civ", "build", "role", "session")})
            for r in included for s in r["segments"]]
    summary = summarize(rows, group_by=("tag", "civ", "build", "age", "role"))
    verdicts = {}
    for tag, items in _groups(rows, "tag").items():
        stats = summary["by_tag"][tag]
        sessions = len({r["session"] for r in items})
        errors = [abs(r["start_error_s"]) for r in items if r["start_error_s"] is not None]
        median_abs = median(errors) if errors else None
        if stats["matched"] < VERDICT_LIMITS["matched"] or sessions < VERDICT_LIMITS["sessions"]:
            verdict = "insufficient"
        elif (median_abs is not None and median_abs <= VERDICT_LIMITS["median_abs_s"]
              and stats["coverage"] >= VERDICT_LIMITS["coverage"]):
            verdict = "consistent"
        else:
            verdict = "discrepant"
        verdicts[tag] = dict(verdict=verdict, label="diagnóstico", sessions=sessions, median_abs_s=median_abs)
    return dict(schema_version=1, kind=CONTROLLED if controlled else SYNTHETIC,
                summary=summary, verdicts=verdicts, sessions=len({r["session"] for r in included}),
                excluded_synthetic=excluded,
                warnings=[f"Se excluyeron {excluded} informes sintéticos del agregado de sesiones controladas."] if excluded else [])


def _display(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value).replace("|", r"\|").replace("\n", " ")


def _clock_label(ms):
    tenths = ms % 1000 // 100
    return f"{mmss(ms)}.{tenths}" if tenths else mmss(ms)


def _table(headers, rows):
    def line(values):
        return "| " + " | ".join(_display(value) for value in values) + " |"

    return [line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)]


def _heading(lines, title, content):
    lines.extend(["", f"## {title}", "", *content])


def _summary_table(summary):
    groups = [("Total", summary["total"])]
    names = dict(tag="Etiqueta", age="Edad", civ="Civilización", build="Build", role="Rol")
    for key, name in names.items():
        groups.extend((f"{name} · {label}", stats) for label, stats in summary.get(f"by_{key}", {}).items())
    return _table(
        ("Grupo", "n", "Emparejados", "Cobertura", "MAE (s)", "Sesgo (s)", "Mediana (s)", "P90 abs. (s)",
         "Máx. abs. (s)", "Σ error idle (s)", "Media error idle (s)", "IC95 del sesgo (s)"),
        ((label, s["n"], s["matched"], s["coverage"], s["mae"], s["bias"], s["median"], s["p90"],
          s["max_abs"], s["idle_error_s"]["sum"], s["idle_error_s"]["mean"],
          " a ".join(_display(x) for x in s["ci95_bias"]) if s["ci95_bias"] is not None else None)
         for label, s in groups),
    )


def _warnings(lines, warnings):
    _heading(lines, "Avisos", [f"- {warning}" for warning in warnings] or ["Sin avisos."])


def render_markdown(report):
    banner = (SYNTHETIC_BANNER if report["kind"] == SYNTHETIC else
              f'Rol {report["role"]}. Evidencia de diagnóstico: una sola ronda no valida el estimador')
    lines = [f"> {banner}", "", f'# Idle TC · Sesión {_display(report["session"])}', "",
             f'Civilización {_display(report["civ"])} · Build {_display(report["build"])} · '
             f'Idle TC v{report["idle_tc_version"]} · Jugador {report["player"]}',
             f'Filas omitidas por reloj vacío: {report["skipped_rows"]}.']
    window = report["window"]
    if window is not None:
        lines.append(f'Ventana anotada de {_clock_label(window["start_ms"])} a {_clock_label(window["end_ms"])}.')
    _heading(lines, "Resumen", _summary_table(report["summary"]))
    lines.extend(["", "El error es estimador menos observado. Un error de inicio positivo indica que el "
                  "estimador sitúa el vaciado más tarde y subestima la inactividad al comienzo del segmento. "
                  "La cobertura incluye todos los segmentos. Las estadísticas de inicio usan los emparejados."])
    segments = report["segments"]
    _heading(lines, "Segmentos", _table(
        ("Paso", "TC", "Etiqueta", "Edad", "Vacío", "Fin", "Idle observado (s)", "Idle estimado (s)",
         "Error inicio (s)", "Error idle (s)", "Estado"),
        ((s["step"], s["tc"], s["tag"], s["age"], _clock_label(s["start_ms"]), _clock_label(s["end_ms"]),
          s["observed_idle_s"], s["engine_idle_s"], s["start_error_s"], s["idle_error_s"], s["status"])
         for s in segments)) if segments else ["Sin segmentos anotados."])

    explained = [s for s in segments if s["stall_s"] or s["cancel_units"] or s["ignored_units"]]
    _heading(lines, "Cancelaciones, bloqueos y rechazos", _table(
        ("Paso", "TC", "Causa del bloqueo", "Bloqueo (s)", "Error tras bloqueo (s)", "Unidades canceladas",
         "Referencia de cancelación (s)", "Unidades rechazadas"),
        ((s["step"], s["tc"], s["stall_cause"], s["stall_s"], s["error_after_stall_s"], s["cancel_units"],
          s["cancel_expected_error_s"], s["ignored_units"]) for s in explained))
        if explained else ["Sin causas asociadas a los segmentos."])
    lines.extend(["", "La referencia de cancelación usa el tiempo nominal por aldeano e ignora el descuento por "
                  "lote y las cancelaciones de edad. Los bloqueos como housed se contabilizan como explicación del error."])
    queues = report["queue_observations"]
    if queues:
        _heading(lines, "Colas anotadas tras una orden", _table(
            ("Paso", "TC", "Reloj", "Iconos"),
            ((q["step"], q["tc"], _clock_label(q["t_ms"]), q["value"]) for q in queues)))
    checks = report["age_checks"]
    _heading(lines, "Edades", _table(
        ("Paso", "Edad", "Evento", "Anotado", "Referencia", "Error (s)"),
        ((a["step"], a["age"], a["event"], _clock_label(a["observed_ms"]),
          mmss(None) if a["recording_ms"] is None else _clock_label(a["recording_ms"]),
          a.get("age_start_error_s", a.get("arrival_error_s"))) for a in checks))
        if checks else ["Sin edades anotadas."])
    lines.extend(["", "El inicio efectivo de la edad es reconstruido. La llegada proviene del mensaje de juego."])
    clock = report["clock"]
    _heading(lines, "Reloj", [
        f'Desfase mediano de grabación menos anotación: {_display(clock["clock_offset_s"])} s. '
        f'Muestras: {len(clock["samples"])}. Se conservan los relojes originales.',
    ])
    if clock["samples"]:
        lines.extend(["", *_table(("Paso", "Evento", "Desfase (s)"),
                                  ((s["step"], s["event"], s["offset_s"]) for s in clock["samples"]))])
    gaps = report["unobserved_engine_gaps"]
    _heading(lines, "Huecos estimados en la ventana sin vacío anotado", _table(
        ("TC", "Inicio", "Fin", "Segundos"),
        ((g["tc"] or g["tc_id"], _clock_label(g["start_ms"]), _clock_label(g["end_ms"]), g["seconds"])
         for g in gaps)) if gaps else ["Sin huecos en esta categoría."])
    if gaps:
        lines.extend(["", "Pueden ser falsos positivos del estimador o vacíos que quedaron sin anotar."])
    _warnings(lines, report["warnings"])
    return "\n".join(lines) + "\n"


def render_aggregate_markdown(report):
    banner = SYNTHETIC_BANNER if report["kind"] == SYNTHETIC else "Evidencia de diagnóstico provisional."
    if report["excluded_synthetic"]:
        banner += " " + report["warnings"][0]
    lines = [f"> {banner}", "", "# Idle TC · Resumen de sesiones", "", f'Sesiones incluidas: {report["sessions"]}.']
    _heading(lines, "Resumen", _summary_table(report["summary"]))
    _heading(lines, "Veredicto provisional por etiqueta", _table(
        ("Etiqueta", "Diagnóstico", "Sesiones", "Mediana del error absoluto de inicio (s)"),
        ((tag, v["verdict"], v["sessions"], v["median_abs_s"]) for tag, v in report["verdicts"].items()),
    ))
    return "\n".join(lines) + "\n"
