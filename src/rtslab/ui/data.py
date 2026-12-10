"""Transformaciones de PRESENTACIÓN (puras, sin Streamlit): ordenan, agrupan y suman tablas que ya calculó el motor.
No recalculan métricas: idle TC, edades y órdenes vienen de `res["tables"]`. Dato ausente -> None/NaN, nunca 0."""
import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import NamedTuple
import pandas as pd
from ..duel import is_confirmed_duel
from ..validation.manual import mmss, primary_idle_rows

AGES = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")
AGE_ES = {"Dark Age": "Oscura", "Feudal Age": "Feudal", "Castle Age": "Castillos", "Imperial Age": "Imperial"}
OWN, RIVAL = "#16afc0", "#d9505f"
OTHERS = ["#c98a0a", "#9887ef", "#2fa32f", "#e24d8b", "#8f8f16", "#338ced", "#e76624"]
KIND_ES = {"age": "Avance de edad", "build": "Construcción", "research": "Tecnología", "train": "Producción", "market": "Mercado", "other": "Otros"}
# shortcut: clasificación provisional por nombre hasta tener la base de conocimiento (issue "Base de conocimiento versionada").
MILITARY_TECHS = {"Man-at-Arms", "Long Swordsman", "Two-Handed Swordsman", "Champion", "Pikeman", "Halberdier", "Crossbowman",
                  "Arbalester", "Elite Skirmisher", "Light Cavalry", "Hussar", "Heavy Cavalry Archer", "Parthian Tactics", "Thumb Ring",
                  "Forging", "Iron Casting", "Blast Furnace", "Fletching", "Bodkin Arrow", "Bracer", "Scale Mail Armor", "Chain Mail Armor",
                  "Plate Mail Armor", "Padded Archer Armor", "Leather Archer Armor", "Ring Archer Armor", "Scale Barding Armor",
                  "Chain Barding Armor", "Plate Barding Armor", "Bloodlines", "Husbandry", "Squires", "Gambesons", "Arson", "Ballistics",
                  "Chemistry", "Siege Engineers", "Conscription", "Murder Holes", "Heated Shot", "Elite Cavalry Archer"}


def age_label(a: str) -> str:
    return AGE_ES.get(a, a)


def is_duel(res):
    return is_confirmed_duel(res["meta"].get("mode"), len(res["players"]))


def roles(res):
    """número de jugador -> etiqueta, color y civ. 'Rival' solo en duelo confirmado; en el resto, participantes neutros."""
    nums = sorted(p["number"] for p in res["players"])
    me = res["meta"].get("me")
    me = me if me in nums else None
    civ = {p["number"]: p.get("civ") or "?" for p in res["players"]}
    duel = is_duel(res); others = [n for n in nums if n != me]
    palette = OTHERS if me in nums else OTHERS + ["#9fb0bd"]; out = {}
    for n in nums:
        if n == me:
            out[n] = dict(label="Tú", color=OWN, is_me=True)
        elif duel and me is not None:
            out[n] = dict(label="Rival", color=RIVAL, is_me=False)
        elif duel:
            out[n] = dict(label=f"Jugador {n}", color=OWN if n == nums[0] else RIVAL, is_me=False)
        else:
            label = f"{civ[n]} (J{n})" if civ[n] != "?" else f"J{n}"
            out[n] = dict(label=label, color=palette[others.index(n) % len(palette)], is_me=False)
        out[n]["civ"] = civ[n]
    return out


def duo(res):
    """(a, b) para comparar: tú y tu rival (o los dos jugadores). None si no hay duelo confirmado: no se empareja a nadie."""
    if not is_duel(res):
        return None
    nums = sorted(p["number"] for p in res["players"]); me = res["meta"].get("me")
    if me in nums:
        return me, next(n for n in nums if n != me)
    return nums[0], nums[1]


def match_label(res):
    """Etiqueta del selector, también para resultados antiguos o ilegibles."""
    m = res.get("meta") or {}
    players = res.get("players") or []
    civs = {p["number"]: p.get("civ") for p in players}
    me = m.get("me")
    duel = is_confirmed_duel(m.get("mode"), len(players))
    parts = []
    if duel:
        own_first = sorted(civs, key=lambda n: (n != me, n))
        known_civs = [civs[n] for n in own_first if civs[n] and civs[n] != "?"]
        if known_civs:
            parts.append(" vs ".join(known_civs))
    elif players:
        parts.append(f"{len(players)} {'jugador' if len(players) == 1 else 'jugadores'}")
        if civs.get(me) not in (None, "", "?"):
            parts.append(f"Tú: {civs[me]}")
    if m.get("map_name"):
        parts.append(m["map_name"])
    duration = m.get("duration_ms", res.get("duration_ms"))
    if duration is not None:
        parts.append(mmss(duration))
    if duel and me in civs:
        result = {"win": "Victoria (inf.)", "loss": "Derrota (inf.)"}.get(m.get("my_result") or "")
        if result:
            parts.append(result)
    if res.get("played_at"):
        try:
            date = datetime.fromisoformat(res["played_at"])
        except ValueError:
            pass
        else:
            month = "ene feb mar abr may jun jul ago sep oct nov dic".split()[date.month - 1]
            parts.append(f"{date.day:02d} {month} {date:%H:%M}")
    if res.get("status") == "resultado_ilegible":
        parts.append("Resultado ilegible · partida no utilizable")
    elif res.get("status") == "no_usable":
        parts.append("Partida no utilizable")
    elif res.get("status") == "incompleta":
        parts.append("Grabación incompleta")
    elif res.get("status") == "final_no_verificado":
        parts.append("Final no verificado")
    return " · ".join(parts) or "Partida sin detalles"


def status_note(res) -> str:
    """Explica el estado de cierre y conserva íntegros motivos y errores del parser."""
    completeness = res.get("completeness")
    errors = (res.get("meta") or {}).get("errors") or []
    if not completeness:
        return "Esta partida no es utilizable: no se calculan métricas. Detalle: " + ("; ".join(errors) or "sin detalle")
    prefixes = {
        "ok": "Partida completa",
        "incompleta": "Grabación incompleta",
        "final_no_verificado": "Final no verificado",
        "no_usable": "Partida no utilizable",
    }
    prefix = prefixes.get(res.get("status"), "Análisis no válido")
    details = list(completeness.get("reasons") or [])
    details.extend(errors)
    return prefix + (": " + "; ".join(str(detail) for detail in details) if details else ".")


def distinct_labels(labels):
    """Streamlit identifica las opciones por su etiqueta visible."""
    totals = Counter(labels.values())
    seen = Counter()
    unique = {}
    for mid, label in labels.items():
        seen[label] += 1
        unique[mid] = f"{label} · {seen[label]} de {totals[label]}" if totals[label] > 1 else label
    return unique


def color_scale(R):
    return [v["label"] for v in R.values()], [v["color"] for v in R.values()]


def tbl(res, name):
    rows = (res.get("tables") or {}).get(name) or []
    return pd.DataFrame(primary_idle_rows(rows) if name == "idle_tc" else rows)


def arrivals(res):
    """{jugador: {edad: ms}}, solo las edades con llegada observada."""
    out = {}
    for r in (res.get("tables") or {}).get("age_ups", []):
        out.setdefault(r["player"], {})[r["age"]] = r["arrival_ms"]
    return out


def age_at(t_ms, arr):
    """Edad vigente en t_ms según las llegadas del propio jugador."""
    cur = AGES[0]
    for a in AGES[1:]:
        if a in arr and t_ms >= arr[a]:
            cur = a
    return cur


def age_rows(res):
    """Tabla de edades ordenada (Oscura -> Imperial) por jugador, con el valor crudo y la marca de inconsistencia."""
    R = roles(res); rows = []
    for r in (res.get("tables") or {}).get("age_ups", []):
        w = r.get("queue_wait_s")
        rows.append(dict(player=r["player"], Jugador=R[r["player"]]["label"], edad=r["age"], Edad=age_label(r["age"]),
                         orden_ms=r.get("order_ms"), inicio_efectivo_ms=r.get("effective_start_ms"), llegada_ms=r["arrival_ms"],
                         espera_cola_s=w, inconsistente=(w is not None and w < 0),
                         velocidad_implicita=r.get("implied_speed")))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["_o"] = df.edad.map({a: i for i, a in enumerate(AGES)})
    return df.sort_values(["_o", "player"]).drop(columns="_o").reset_index(drop=True)


def order_amounts(rows, *, amount_key="amount"):
    """(total, por edificio): dos lecturas sin verificar de las mismas órdenes."""
    total = by_building = 0
    for row in rows:
        amount = row[amount_key]
        total += amount
        by_building += amount * max(1, len(set(row.get("building_ids") or [])))
    return total, by_building


def amount_text(total, by_building):
    return str(total) if total == by_building else f"{total} o {by_building}"


def villagers_at_ten(res, players):
    rows = [r for r in production(res, "villager") if r["t_ms"] <= 600_000]
    return {n: amount_text(*order_amounts(r for r in rows if r["player"] == n)) for n in players}


def cum_orders(rows, res, amount: str | None = "amount"):
    """Serie escalonada de órdenes acumuladas por jugador (con punto inicial y final de la partida)."""
    R = roles(res); dur = (res["meta"].get("duration_ms") or 0) / 60000; out = []
    by_player = defaultdict(list)
    for row in rows:
        by_player[row["player"]].append(row)
    for n, v in R.items():
        total = by_building = 0
        points = [(0.0, 0, 0)]
        for row in sorted(by_player[n], key=lambda r: r["t_ms"]):
            a, b = order_amounts([row], amount_key=amount) if amount is not None else (1, 1)
            total += a
            by_building += b
            points.append((row["t_ms"] / 60000, total, by_building))
        points.append((dur, total, by_building))
        for minute, total, by_building in points:
            point = dict(Jugador=v["label"], minuto=minute, acumulado=total)
            if amount is not None:
                point["acumulado_por_edificio"] = by_building
            out.append(point)
    return pd.DataFrame(out)


def production(res, kind):
    """Órdenes de producción emitidas: kind = 'villager' | 'military'."""
    cats = {"villager": {"villager"}, "military": {"military_or_other"}}[kind]
    return [r for r in (res.get("tables") or {}).get("production_orders", []) if r.get("category") in cats]


def military_techs(res):
    rs = [r for r in (res.get("tables") or {}).get("research_orders", []) if not r.get("is_age_up")]
    return [r for r in rs if r["tech"] in MILITARY_TECHS], [r for r in rs if r["tech"] not in MILITARY_TECHS]


def unit_distribution(res):
    R = roles(res)
    groups = defaultdict(list)
    for row in production(res, "military"):
        if row["player"] in R:
            groups[row["player"], row["unit"]].append(row)
    rows = []
    for (player, unit), group in groups.items():
        total, by_building = order_amounts(group)
        rows.append(dict(player=player, Jugador=R[player]["label"], Unidad=unit if unit is not None else "(desconocida)",
                         Pedidas=total, Pedidas_por_edificio=by_building))
    return pd.DataFrame(rows)


def market_orders(res):
    """Compras y ventas por participante, o None si el resultado carece del registro."""
    if "timeline_extra" not in res:
        return None
    operations = {"BUY": "Compras", "SELL": "Ventas"}
    counts = {n: dict(Jugador=v["label"], Compras=0, Ventas=0) for n, v in roles(res).items()}
    for event in res["timeline_extra"] or []:
        if event["player"] in counts and event["action"] in operations:
            counts[event["player"]][operations[event["action"]]] += 1
    return pd.DataFrame(counts.values())


def houses(res):
    return [r for r in (res.get("tables") or {}).get("build_order", []) if r["kind"] == "build" and r["what"] == "House"]


_VIL = re.compile(r"Villager x(\d+) \(acum\. (\d+)\)")


def build_rows(res):
    """build_order del motor con tipo en español y edad vigente del jugador; timestamps originales intactos."""
    bo = tbl(res, "build_order")
    if bo.empty:
        return bo
    arr = arrivals(res); R = roles(res); ages = set(AGES)
    kind = bo.apply(lambda r: "age" if r.kind == "research" and r.what in ages else r.kind, axis=1)
    prod = {(r["player"], r["seq"], r["t_ms"]): r for r in (res.get("tables") or {}).get("production_orders", []) if "seq" in r}
    orders = [prod.get((r["player"], r.get("seq"), r["t_ms"])) if r["kind"] == "train" else None
              for r in bo.to_dict("records")]
    return pd.DataFrame(dict(player=bo.player, Jugador=bo.player.map(lambda n: R[n]["label"]), t_ms=bo.t_ms, Tiempo=bo.t_ms.map(mmss),
                             tipo=kind, Tipo=kind.map(KIND_ES), Orden=bo.what, evidencia=bo.evidence, produccion=orders,
                             edad=[age_at(t, arr.get(p, {})) for t, p in zip(bo.t_ms, bo.player)]))


def _group(df, key, label, gap_s=60):
    """Une las filas que cumplen `key` cuando el hueco entre una y la siguiente es <= gap_s (otras filas no cortan el grupo);
    `label(filas)` da el texto de la fila resumen, que conserva el tiempo de la primera. No pierde datos: df original sigue disponible."""
    if df.empty:
        return df
    rows = []
    for _, d in df.sort_values(["player", "t_ms"], kind="stable").groupby("player", sort=False):
        run = []
        for _, r in d.iterrows():
            if not key(r):
                rows.append(r.to_dict()); continue
            if run and r.t_ms - run[-1].t_ms > gap_s * 1000:
                rows.append({**run[0].to_dict(), "Orden": label(run), "produccion": None}); run = []
            run.append(r)
        if run:
            rows.append({**run[0].to_dict(), "Orden": label(run), "produccion": None})
    return pd.DataFrame(rows).sort_values("t_ms", kind="stable").reset_index(drop=True)


def _is_vil(r):
    return r.tipo == "train" and bool(_VIL.fullmatch(str(r.Orden)))


def _is_house(r):
    return r.tipo == "build" and r.Orden == "House"


def group_villagers(df, gap_s=60):
    def label(run):
        matches = [_VIL.findall(row.Orden)[0] for row in run]
        last = int(matches[-1][1])
        orders = [row.get("produccion") or {"amount": int(qty)} for row, (qty, _) in zip(run, matches)]
        qty = amount_text(*order_amounts(orders))
        return f"Aldeanos pedidos ×{qty} (acumulado {last}; {len(run)} {'orden' if len(run) == 1 else 'órdenes'}, hasta {mmss(run[-1].t_ms)})"
    return _group(df, _is_vil, label, gap_s)


def group_houses(df, gap_s=60):
    return _group(df, _is_house, lambda run: f"Casas ×{len(run)} (hasta {mmss(run[-1].t_ms)})", gap_s)


def order_label(text, order):
    """Muestra ambas lecturas también en las órdenes de producción individuales."""
    if order is None:
        return text
    total, by_building = order_amounts([order])
    if total == by_building:
        return text
    return re.sub(r" x\d+(?= \(acum\. \d+\)$|$)", f" x{amount_text(total, by_building)}", text, count=1)


def icon_key(tipo, text, edad=None):
    """(categoría, nombre) del icono que corresponde a un evento de build order/timeline, o None. Solo nombres; no resuelve archivos."""
    s = str(text)
    if tipo == "build":
        return ("buildings", "House" if s.startswith("Casas") else s)
    if tipo == "train":
        if s.startswith("Aldeanos") or s.startswith("Villager"):
            return ("units", "Villager")
        return ("units", re.sub(r"\s+x\d+(?: o \d+)?$", "", s))
    if tipo == "research":
        return ("techs", s)
    if tipo == "age":
        return ("techs", edad) if edad else ("techs", s)
    if tipo == "market":
        return ("buildings", "Market")
    return None


def timeline_events(res):
    """Eventos para el timeline: build_order sin aldeanos + avances de edad (orden y llegada) + mercado/borrado/rendición."""
    R = roles(res); arr = arrivals(res); rows = []
    b = build_rows(res)
    if not b.empty:
        for _, r in b.iterrows():
            if r.tipo == "train" and _VIL.fullmatch(str(r.Orden)):
                continue
            rows.append(dict(player=r.player, t_ms=r.t_ms, tipo=r.tipo, evento=order_label(r.Orden, r.produccion), edad=r.edad))
    for r in (res.get("tables") or {}).get("age_ups", []):
        rows.append(dict(player=r["player"], t_ms=r["arrival_ms"], tipo="age", evento=f"Llegada a {age_label(r['age'])}", edad=r["age"]))
    for e in res.get("timeline_extra") or []:
        k = "market" if e["action"] in ("BUY", "SELL") else "other"
        rows.append(dict(player=e["player"], t_ms=e["t_ms"], tipo=k, evento={"BUY": "Compra en el mercado", "SELL": "Venta en el mercado", "RESIGN": "Rendición", "DELETE": "Borrado", "TOWN_BELL": "Campana"}.get(e["action"], e["action"]),
                         edad=age_at(e["t_ms"], arr.get(e["player"], {}))))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["Jugador"] = df.player.map(lambda n: R[n]["label"] if n in R else str(n)); df["Tipo"] = df.tipo.map(KIND_ES); df["Tiempo"] = df.t_ms.map(mmss)
    df["es_casa"] = (df.tipo == "build") & (df.evento == "House")
    return df.sort_values("t_ms", kind="stable").reset_index(drop=True)


def activity(res):
    """Comandos registrados por minuto de partida y jugador, o None si el resultado es anterior al esquema 2."""
    a = res.get("activity")
    if not a:
        return None
    R = roles(res); df = pd.DataFrame(a); dur = int((res["meta"].get("duration_ms") or 0) // 60000)
    rows = []
    for n, v in R.items():
        d = df[df.player == n].set_index("minute").n if not df.empty else pd.Series(dtype=int)
        rows += [dict(Jugador=v["label"], minuto=m, comandos=int(d.get(m, 0))) for m in range(dur)]  # solo minutos completos
    return pd.DataFrame(rows, columns=["Jugador", "minuto", "comandos"])


def commands_per_min(res):
    d = {c["player"]: 0 for c in res.get("action_counts") or []}
    for c in res.get("action_counts") or []:
        d[c["player"]] += c["n"]
    mins = (res["meta"].get("duration_ms") or 0) / 60000
    return {n: round(v / mins, 1) for n, v in d.items()} if mins else {}


def idle_by_age(res, player, exponent=1.0):
    """Idle TC estimado por edad; las edades no alcanzadas quedan en None (no 0)."""
    df = tbl(res, "idle_tc")
    if df.empty:
        return pd.DataFrame()
    reached = {AGES[0]} | set(arrivals(res).get(player, {}))
    d = df[(df.player == player) & (df.batch_exponent == exponent)].set_index("age")
    return pd.DataFrame([dict(edad=a, Edad=age_label(a), idle_s=(d.idle_s.get(a) if a in reached and a in d.index else None),
                              alcanzada=a in reached,
                              n_tcs=(d["n_tcs"].get(a) if "n_tcs" in d and a in reached else None),
                              interno_s=(d.idle_inner_s.get(a) if a in reached and a in d.index else None),
                              final_s=(d.idle_tail_s.get(a) if a in reached and a in d.index else None)) for a in AGES])


def idle_comparison_issues(res, players):
    """Motivos por los que no se pueden comparar las filas de Idle TC de estos jugadores."""
    players = set(players)
    rows = [r for r in primary_idle_rows((res.get("tables") or {}).get("idle_tc", []))
            if r["player"] in players]
    issues = []
    if players != {r["player"] for r in rows} or any(
        r.get(key) is None for r in rows for key in ("multi_target_orders", "unknown_tc_orders")
    ):
        issues.append("faltan datos para comprobar las órdenes de TC de todos los participantes")
    for key, reason in (("multi_target_orders", "hay órdenes dirigidas a varios TC"),
                        ("unknown_tc_orders", "hay órdenes de TC de duración desconocida")):
        if any(r.get(key) not in (None, 0) for r in rows):
            issues.append(reason)
    if players != {r["player"] for r in rows} or any(pd.isna(r.get("n_tcs")) for r in rows):
        issues.append("falta el número de TC de algún participante")
    elif len({r["n_tcs"] for r in rows}) > 1:
        issues.append("los participantes tienen distinto número de TC")
    return issues


def idle_comparable(res, players):
    """Indica si las órdenes y el número de TC permiten la vista lado a lado."""
    players = set(players)
    return bool(players) and not idle_comparison_issues(res, players)


def idle_unit(n_tcs):
    if n_tcs is None or pd.isna(n_tcs):
        return "TC-segundos, cantidad de TC desconocida"
    return f"TC-segundos, suma de {int(n_tcs)} TC"


class MetricRow(NamedTuple):
    label: str
    evidence: str
    icon: tuple[str, str] | None
    values: tuple[str, ...]


def _timed_values(times, missing, *, compare_times):
    values = [missing if t is None else mmss(t) for t in times]
    if compare_times:
        first, second = times
        if first is not None and second is not None and first != second:
            delta = round(abs(first - second) / 1000)
            if delta:
                earlier = 0 if first < second else 1
                values[earlier] += f" · {delta} s antes"
    return tuple(values)


def participant_rows(res, players, *, compare_times=False):
    """Cifras descriptivas para los participantes mostrados, en el orden recibido."""
    rows = []
    arr = arrivals(res)
    for age in AGES[1:]:
        times = [arr.get(n, {}).get(age) for n in players]
        if any(t is not None for t in times):
            values = _timed_values(times, "no alcanzada", compare_times=compare_times)
            rows.append(MetricRow(f"Llegada a {age_label(age)}", "observed", ("techs", age), values))

    military = production(res, "military")
    orders = [[r for r in military if r["player"] == n] for n in players]
    if any(orders):
        first = [min((r["t_ms"] for r in group), default=None) for group in orders]
        values = _timed_values(first, "sin órdenes", compare_times=compare_times)
        rows.append(MetricRow("Primera orden militar", "observed", None, values))

    if (res["meta"].get("duration_ms") or 0) >= 600_000 and production(res, "villager"):
        villagers = villagers_at_ten(res, players)
        rows.append(MetricRow("Aldeanos pedidos hasta el minuto 10", "reconstructed", ("units", "Villager"),
                              tuple(villagers[n] for n in players)))
    if any(orders):
        rows.append(MetricRow("Unidades militares pedidas", "reconstructed", None,
                              tuple(amount_text(*order_amounts(group)) if group else "sin órdenes" for group in orders)))

    homes = houses(res)
    counts = [sum(r["player"] == n for r in homes) for n in players]
    if any(counts):
        rows.append(MetricRow("Casas ordenadas", "observed", ("buildings", "House"), tuple(map(str, counts))))
    cpm = commands_per_min(res)
    if any(n in cpm for n in players):
        rows.append(MetricRow("Comandos/min (no es eAPM)", "observed", ("ui", "commands"),
                              tuple(str(cpm[n]) if n in cpm else "desconocido" for n in players)))
    return rows


def face_to_face(res):
    """Filas de Frente a frente, solo en un duelo confirmado."""
    players = duo(res)
    return participant_rows(res, players, compare_times=True) if players else []


def history_frame(data_dir):
    """Una fila por partida analizada (solo lectura de resultados guardados)."""
    from ..storage import results as S
    rows = []
    for h in S.history(data_dir):
        r = S.load(data_dir, h["match_id"]) if h["status"] != "resultado_ilegible" else None
        if not r or r["status"] != "ok":
            continue
        R = roles(r); arr = arrivals(r); m = r["meta"]
        if not R:
            continue
        # sin duelo confirmado la partida sigue en el historial, pero sin rival; "tú" solo si se conoce
        a, b = duo(r) or (m.get("me") if m.get("me") in R else None, None)
        idle = idle_by_age(r, a) if a is not None else pd.DataFrame()
        res_txt = {"win": "Victoria", "loss": "Derrota"}.get(m.get("my_result"), "desconocido")
        feudal = lambda n: arr.get(n, {}).get("Feudal Age", float("nan")) / 1000
        rows.append(dict(match_id=r["match_id"], Fecha=(r.get("played_at") or "")[:16].replace("T", " "), Duración=mmss(m["duration_ms"]),
                         duelo_confirmado=is_duel(r),
                         duracion_ms=m["duration_ms"], Mapa=m.get("map_name") or "—", Jugadores=len(R),
                         **{"Tu civ": R[a]["civ"] if a is not None else "—", "Civ rival": R[b]["civ"] if b is not None else "—"},
                         Resultado=res_txt, tu_identificado=m.get("me") is not None, feudal_tu_s=feudal(a), feudal_rival_s=feudal(b),
                         idle_tc_est_s=(idle.idle_s.sum() if not idle.empty and idle.idle_s.notna().any() else float("nan"))))
    return pd.DataFrame(rows)
