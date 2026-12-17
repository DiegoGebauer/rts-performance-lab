"""Métricas del PoC. Cada fila declara su 'evidence':
 observed      = comando/mensaje presente en el archivo (orden emitida, NO acción completada)
 reconstructed = combinación determinista de observados
 estimated     = depende de supuestos (duraciones nominales, sin cancelaciones, sin recursos/pop)
"""
from collections import defaultdict
from ..analysis.age_estimate import (
    AGE_NAMES, IDLE_BOUND_TOLERANCE_S, estimate_arrivals, idle_age_bound, usable,
)
from ..knowledge import refdata as R
from ..events.parse import age_arrivals

QUEUE = {"DE_QUEUE", "QUEUE", "MULTIQUEUE"}
ECON = QUEUE | {"BUILD", "RESEARCH", "GATHER_POINT", "DE_MULTI_GATHERPOINT", "BUY", "SELL", "TOWN_BELL", "BACK_TO_WORK"}
MIN_IDLE_S = 2.0      # huecos de cola menores se ignoran (ruido de reencolado)
GAP_S = 30.0          # umbral "sin órdenes"
BATCH_EXPONENTS = (1.0, 0.8)  # sin descuento por lote / n^0.8 (supuesto; rango bajo-alto)
IDLE_TC_VERSION = 4
IDLE_TC_RULES = ("earliest_finish", "per_building")
IDLE_TC_AMOUNT_EVIDENCE = "sage_build_175278"


def _ids(p):
    return list(p.get("object_ids") or [])


def orders(r):
    prod, res, build = [], [], []
    for e in r["events"]:
        p, a = e["p"], e["action"]
        base = dict(seq=e["seq"], t_ms=e["t_ms"], player=e["player"], evidence="observed")
        if a in QUEUE:
            uid = p.get("unit_id"); name = R.obj(uid)
            prod.append(dict(base, action=a, unit_id=uid, unit=name, amount=p.get("amount", 1),
                             building_ids=_ids(p),
                             category="villager" if uid in R.villager_ids() else
                             ("non_military" if name in R.NON_MILITARY else "military_or_other")))
        elif a == "RESEARCH":
            tid = p.get("technology_id"); name = R.tech(tid)
            res.append(dict(base, action=a, tech_id=tid, tech=name, building_ids=_ids(p),
                            is_age_up=name in R.AGE_TECHS))
        elif a == "BUILD":
            build.append(dict(base, action=a, building_id=p.get("building_id"),
                              building=R.obj(p.get("building_id")), x=p.get("x"), y=p.get("y")))
    return prod, res, build


def build_order(prod, res, build):
    """Lista cronológica de órdenes emitidas; los aldeanos se agrupan en un contador acumulado."""
    rows, vcount = [], defaultdict(int)
    for kind, items in (("build", build), ("research", res), ("train", prod)):
        for o in items:
            if kind == "train" and o["category"] == "villager":
                vcount[o["player"]] += o["amount"]
                what = f"Villager x{o['amount']} (acum. {vcount[o['player']]})"
            elif kind == "train":
                what = f"{o['unit']} x{o['amount']}"
            elif kind == "research":
                what = o["tech"]
            else:
                what = o["building"]
            rows.append(dict(t_ms=o["t_ms"], player=o["player"], kind=kind, what=what, seq=o["seq"],
                             evidence="observed"))
    rows.sort(key=lambda x: (x["player"] or 0, x["t_ms"], x["seq"]))
    return rows


def age_ups(res, chat, duration_ms):
    """Separa cuatro instantes: orden (observed), inicio efectivo (reconstructed = llegada - duración nominal;
    difiere de la orden si el TC tenía cola), llegada (observed, mensaje del juego). 'Fin de investigación' y
    'llegada' se tratan como el mismo evento: el juego no registra otro."""
    arr = age_arrivals(chat); rows = []
    for (pl, age), t_arr in sorted(arr.items()):
        clicks = [o["t_ms"] for o in res if o["player"] == pl and o["tech"] == age and o["t_ms"] <= t_arr]
        click = clicks[-1] if clicks else None
        nominal = R.TC_SECONDS[age]; eff = t_arr - nominal * 1000
        dt = (t_arr - click) if click is not None else None
        rows.append(dict(player=pl, age=age, order_ms=click, click_ms=click, effective_start_ms=eff, arrival_ms=t_arr,
                         queue_wait_s=((eff - click) / 1000 if click is not None else None),
                         click_to_arrival_s=dt and dt / 1000, nominal_s=nominal,
                         implied_speed=(nominal * 1000 / dt if dt else None),
                         evidence="orden y llegada: observed; inicio efectivo: reconstructed (supone duración nominal sin bonos)"))
    return rows


def speed_check(ages):
    """El reloj del replay se toma como segundos nominales (factor 1.0); se comprueba con la mediana de
    nominal/(llegada-orden) de los avances SIN espera aparente (>=0.99). Solo informa; no corrige nada."""
    f = sorted(r["implied_speed"] for r in ages if r["implied_speed"])
    free = [x for x in f if x >= 0.99]
    med = free[len(free) // 2] if free else None
    return dict(speed=1.0, speed_note=f"factor fijo 1.0; mediana implícita sin espera = {med and round(med, 4)} (n={len(free)}/{len(f)})")


def _split(a, b, bounds):
    """Reparte [a,b) entre edades según las llegadas del jugador (bounds: {edad: t_ms})."""
    cuts = [("Dark Age", 0)] + [(g, bounds[g]) for g in ("Feudal Age", "Castle Age", "Imperial Age") if g in bounds]
    out = []
    for i, (name, start) in enumerate(cuts):
        end = cuts[i + 1][1] if i + 1 < len(cuts) else float("inf")
        lo, hi = max(a, start), min(b, end)
        if hi > lo:
            out.append((name, hi - lo))
    return out


def idle_tc(prod, res, ages, duration_ms, speed, *, estimates=(), civs=None):
    """Estima el tiempo sin cola desde la primera orden de cada TC (desde 0 si es anterior a 10 s)
    hasta el final de la partida, incluido el tramo tras la última cola.

    `n_tcs` conserva el total de TC con órdenes de aldeanos de toda la partida.
    Por edad solo se cuentan TC desde su primera orden modelada, incluida una investigación
    sobre un TC conocido por órdenes de aldeanos. Un TC con órdenes de duración exclusivamente
    desconocida (`unknown_tc_orders`) queda fuera del modelo y del conteo por edad.

    SAGE respalda `amount=1` como total en el build 175278. Su equivalencia en el 188329 y usar el
    total para `amount>1` son hipótesis. Se estima el reparto por la cola que termina antes.
    `per_building` conserva la regla anterior para sensibilidad. El modelo omite cancelaciones,
    rechazos por recursos o población, housed y bonificaciones de producción de civilización.
    """
    tcs = defaultdict(set)
    for o in prod:
        if o["category"] == "villager":
            tcs[o["player"]].update(o["building_ids"])
    bounds = defaultdict(dict); eff_start = {}
    for r in ages:
        bounds[r["player"]][r["age"]] = r["arrival_ms"]
        if r["order_ms"] is not None:  # (jugador, instante de la orden) -> inicio efectivo reconstruido
            eff_start[(r["player"], r["order_ms"])] = r["effective_start_ms"]
    for player, arrivals in usable(estimates).items():
        bounds[player].update({age: time for age, time in arrivals.items() if age not in bounds[player]})
    estimated_hi = {(estimate.player, estimate.age): estimate.hi_ms for estimate in estimates
                    if estimate.status == "bounded"}
    # Sin llegada observada, la investigación se toma como iniciada en el último clic (el mismo que se
    # empareja con una llegada): la cola modelada por delante se descarta igual que en ese caso.
    eff_start.update({(estimate.player, estimate.click_last_ms): estimate.click_last_ms
                      for estimate in estimates if estimate.status == "bounded"})
    unmatched_clicks = {estimate.player for estimate in estimates}
    age_clicks = defaultdict(list)
    for order in res:
        if order["is_age_up"]:
            age_clicks[order["player"], order["tech"]].append(order["t_ms"] / 1000)
    rows, gaps = [], []
    for pl, ids in sorted(tcs.items()):
        reached = [(age, bounds[pl][age]) for age in AGE_NAMES[1:] if age in bounds[pl]]
        starts = [(AGE_NAMES[0], 0), *reached]
        orders = []
        unknown = multi = ambiguous = 0
        for is_production, source in ((True, prod), (False, res)):
            for o in source:
                if o["player"] != pl:
                    continue
                targets = [tc for tc in dict.fromkeys(o["building_ids"]) if tc in ids]
                if not targets:
                    continue
                multi += int(len(targets) > 1)
                amount = o["amount"] if is_production else 1
                distribute = is_production and len(targets) > 1
                ambiguous += int(distribute and amount > 1)
                d = R.TC_SECONDS.get(o["unit"] if is_production else o["tech"])
                if d is None:
                    unknown += 1
                    continue
                t = o["t_ms"]
                eff = eff_start.get((pl, t)) if not is_production and o["is_age_up"] else None
                orders.append((t, o["seq"], d, amount, eff, targets, distribute))
        orders.sort(key=lambda o: (o[0], o[1]))

        first_orders = {}
        for t, _, _, _, _, targets, _ in orders:
            for tc in targets:
                first_orders.setdefault(tc, 0 if t < 10_000 else t)

        physical = {}
        for (age, start), (next_age, end) in zip(starts, [*reached, (None, duration_ms)]):
            following = AGE_NAMES[AGE_NAMES.index(age) + 1:][:1]
            # Solo una edad alcanzada garantiza que su investigación ocupó el TC; una cancelada o
            # cortada por el final de la partida no se puede descontar.
            clicks = age_clicks.get((pl, following[0]), ()) if following and following[0] in bounds[pl] else ()
            end_hi = estimated_hi.get((pl, next_age), end)
            identified = [first for first in first_orders.values() if first < end]
            active_ms = sum(max(0, end - max(start, first)) for first in identified)
            equivalent = round(active_ms / (end - start), 2) if end > start else None
            bound = idle_age_bound(age, (first / 1000 for first in identified), start / 1000,
                                   end_hi / 1000, clicks, (civs or {}).get(pl))
            boundary = "estimated" if (pl, age) in estimated_hi or (pl, next_age) in estimated_hi else "observed"
            physical[age] = boundary, bound, len(identified), active_ms / 1000, equivalent

        for rule in IDLE_TC_RULES:
            for exp in BATCH_EXPONENTS:
                provenance = dict(algorithm_version=IDLE_TC_VERSION, multi_tc_rule=rule, evidence="estimated")
                busy, tc_gaps, tc_phantom = first_orders.copy(), defaultdict(list), defaultdict(list)
                for t, _, d, amount, eff, targets, distribute in orders:
                    if distribute and rule == "earliest_finish":
                        # El descuento del lote se aplica a las unidades que recibe cada TC en esta orden.
                        allocated = defaultdict(int)
                        for _ in range(amount):
                            tc = min(targets, key=lambda tc: max(busy[tc], t) + d * allocated.get(tc, 0) ** exp * 1000 / speed)
                            allocated[tc] += 1
                        batches = allocated.items()
                    else:
                        batches = ((tc, amount) for tc in targets)

                    for tc, n in batches:
                        if t - busy[tc] >= MIN_IDLE_S * 1000:
                            tc_gaps[tc].append((busy[tc], t, "inner"))
                        if eff is not None and eff >= t - 1000:  # tolerancia de redondeo del reloj
                            start = max(eff, t)
                            # Al empezar la edad la cola previa ya estaba vacía por FIFO.
                            if busy[tc] > start:
                                tc_phantom[tc].append((busy[tc] - start) / 1000)
                            busy[tc] = start + d * 1000 / speed
                        else:
                            busy[tc] = max(busy[tc], t) + d * n ** exp * 1000 / speed

                inner, tail = defaultdict(float), defaultdict(float)
                phantom_s = 0.0
                for tc in sorted(busy):
                    # Conserva el orden de suma de la versión 1 para mantener su redondeo.
                    for seconds in tc_phantom[tc]:
                        phantom_s += seconds
                    if duration_ms - busy[tc] >= MIN_IDLE_S * 1000:
                        tc_gaps[tc].append((busy[tc], duration_ms, "tail"))
                    for start, end, kind in tc_gaps[tc]:
                        for age, ms in _split(start, end, bounds[pl]):
                            (inner if kind == "inner" else tail)[age] += ms / 1000
                            if rule == IDLE_TC_RULES[0] and exp == BATCH_EXPONENTS[0]:
                                gaps.append(dict(player=pl, tc_id=tc, kind=kind, age=age, start_ms=int(max(start, 0)),
                                                 end_ms=int(end), seconds=round(ms / 1000, 1), **provenance))
                # Conserva las filas vacías de v2 cuando no hay avances pendientes de estimar.
                for age in physical if pl in unmatched_clicks else AGE_NAMES:
                    boundary, bound, identified, active_s, equivalent = physical.get(
                        age, ("observed", None, None, None, None))
                    total = inner[age] + tail[age]
                    reported_total = round(total, 1)
                    # El valor publicado también debe quedar dentro de la tolerancia de la cota.
                    exceeded = bound is not None and max(total, reported_total) > bound + IDLE_BOUND_TOLERANCE_S
                    rows.append(dict(player=pl, age=age, batch_exponent=exp,
                                     idle_s=None if exceeded else reported_total,
                                     idle_inner_s=None if exceeded else round(inner[age], 1),
                                     idle_tail_s=None if exceeded else round(tail[age], 1),
                                     boundary=boundary, idle_bound_s=bound, n_tcs=len(ids),
                                     n_tcs_identified=identified, tc_active_s=active_s, tc_equivalent=equivalent,
                                     multi_target_orders=multi, ambiguous_multi_orders=ambiguous, unknown_tc_orders=unknown,
                                     queue_resync_phantom_s=round(phantom_s, 1), speed=speed, **provenance))
                    if exceeded:
                        rows[-1]["bound_exceeded"] = True
    return rows, gaps


def order_gaps(events, duration_ms, players):
    out = []
    for pl in players:
        for kind, pred in (("any_command", lambda a: True), ("economic_order", lambda a: a in ECON)):
            ts = [0] + [e["t_ms"] for e in events if e["player"] == pl and pred(e["action"])] + [duration_ms]
            gs = [(a, b) for a, b in zip(ts, ts[1:]) if (b - a) / 1000 >= GAP_S]
            for a, b in sorted(gs, key=lambda x: x[0] - x[1])[:5]:
                out.append(dict(player=pl, kind=kind, start_ms=a, end_ms=b, seconds=(b - a) / 1000,
                                n_gaps=len(gs), total_gap_s=round(sum(y - x for x, y in gs) / 1000, 1),
                                evidence="reconstructed (NO es inactividad real: ausencia de órdenes)"))
    return out


def compute(r):
    prod, res, build = orders(r)
    dur = r["meta"]["duration_ms"]
    ages = age_ups(res, r["chat"], dur)
    clicks = defaultdict(list)
    for order in res:
        if order["is_age_up"] and order["player"] is not None:
            clicks[order["player"], order["tech"]].append(order["t_ms"])
    observed = {(row["player"], row["age"]): row["arrival_ms"] for row in ages}
    civs = {p["number"]: p.get("civ") for p in r["players"]}
    estimates = estimate_arrivals(clicks, observed, civs, dur)
    cal = speed_check(ages)
    cal.update(idle_tc_version=IDLE_TC_VERSION, multi_tc_rule=IDLE_TC_RULES[0],
               amount_rule_evidence=IDLE_TC_AMOUNT_EVIDENCE)
    idle, idle_gaps = idle_tc(prod, res, ages, dur, cal["speed"], estimates=estimates, civs=civs)
    players = [p["number"] for p in r["players"]]
    return dict(production_orders=prod, research_orders=res, build_order=build_order(prod, res, build),
                age_ups=ages, idle_tc=idle, idle_tc_gaps=idle_gaps,
                age_estimates=[dict(player=e.player, age=e.age, status=e.status,
                                    lo_ms=e.lo_ms, hi_ms=e.hi_ms, n_clicks=e.n_clicks) for e in estimates],
                order_gaps=order_gaps(r["events"], dur, players)), cal
