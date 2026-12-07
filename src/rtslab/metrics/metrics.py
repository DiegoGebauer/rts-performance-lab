"""Métricas del PoC. Cada fila declara su 'evidence':
 observed      = comando/mensaje presente en el archivo (orden emitida, NO acción completada)
 reconstructed = combinación determinista de observados
 estimated     = depende de supuestos (duraciones nominales, sin cancelaciones, sin recursos/pop)
"""
from collections import defaultdict
from ..knowledge import refdata as R
from ..events.parse import age_arrivals

QUEUE = {"DE_QUEUE", "QUEUE", "MULTIQUEUE"}
ECON = QUEUE | {"BUILD", "RESEARCH", "GATHER_POINT", "DE_MULTI_GATHERPOINT", "BUY", "SELL", "TOWN_BELL", "BACK_TO_WORK"}
MIN_IDLE_S = 2.0      # huecos de cola menores se ignoran (ruido de reencolado)
GAP_S = 30.0          # umbral "sin órdenes"
BATCH_EXPONENTS = (1.0, 0.8)  # sin descuento por lote / n^0.8 (supuesto; rango bajo-alto)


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


def idle_tc(prod, res, ages, duration_ms, speed):
    """Tiempo SIN COLA estimado por TC (no es tiempo sin órdenes ni inactividad medida).
    TC = edificio que recibió órdenes de aldeano. Ventana de cada TC: desde 0 (si su 1.ª orden es <10 s) o desde
    su 1.ª orden, hasta el FINAL de la partida (duration_ms); el tramo tras la última cola cuenta como 'tail'.
    Supuestos no verificados: sin cancelaciones, sin rechazos por recursos/población, sin bonos de civ, y que
    `amount` de una orden con varios object_ids se aplica a cada TC (multi_target_orders lo contabiliza)."""
    tcs = defaultdict(set)
    for o in prod:
        if o["category"] == "villager":
            tcs[o["player"]].update(o["building_ids"])
    bounds = defaultdict(dict); eff_start = {}
    for r in ages:
        bounds[r["player"]][r["age"]] = r["arrival_ms"]
        if r["order_ms"] is not None:  # (jugador, instante de la orden) -> inicio efectivo reconstruido
            eff_start[(r["player"], r["order_ms"])] = r["effective_start_ms"]
    rows, gaps = [], []
    for pl, ids in sorted(tcs.items()):
        unknown = sum(1 for o in res if o["player"] == pl and set(o["building_ids"]) & ids and R.TC_SECONDS.get(o["tech"]) is None)             + sum(1 for o in prod if o["player"] == pl and set(o["building_ids"]) & ids and R.TC_SECONDS.get(o["unit"]) is None)
        multi = sum(1 for o in prod + res if o["player"] == pl and len(set(o["building_ids"]) & ids) > 1)
        phantom = {}
        for exp in BATCH_EXPONENTS:
            inner, tail = defaultdict(float), defaultdict(float)
            phantom[exp] = 0.0
            for tc in sorted(ids):
                seq = [(o["t_ms"], o["seq"], R.TC_SECONDS.get(o["unit"]), o["amount"] ** exp, None) for o in prod
                       if o["player"] == pl and tc in o["building_ids"]]
                seq += [(o["t_ms"], o["seq"], R.TC_SECONDS.get(o["tech"]), 1, eff_start.get((pl, o["t_ms"])) if o["is_age_up"] else None) for o in res
                        if o["player"] == pl and tc in o["building_ids"]]
                seq = [s for s in sorted(seq, key=lambda s: (s[0], s[1])) if s[2] is not None]
                busy = None

                def add(a, b, kind):
                    for age, ms in _split(a, b, bounds[pl]):
                        (inner if kind == "inner" else tail)[age] += ms / 1000
                        if exp == BATCH_EXPONENTS[0]:
                            gaps.append(dict(player=pl, tc_id=tc, kind=kind, age=age, start_ms=int(max(a, 0)), end_ms=int(b),
                                             seconds=round(ms / 1000, 1), evidence="estimated"))
                for t, _, d, n, eff in seq:
                    if busy is None:
                        busy = 0 if t < 10_000 else t
                    if t - busy >= MIN_IDLE_S * 1000:
                        add(busy, t, "inner")
                    if eff is not None and eff >= t - 1000:  # tolerancia 1 s (redondeo de reloj)
                        eff = max(eff, t)
                        # Resincronización con un hecho observado: la cola es FIFO, así que si la edad empezó en `eff`
                        # la cola previa ya estaba vacía en `eff`. Si el modelo creía más cola, esa parte era fantasma.
                        if busy > eff:
                            phantom[exp] += (busy - eff) / 1000
                        busy = eff + d * 1000 / speed
                    else:
                        busy = max(busy, t) + d * n * 1000 / speed
                if busy is not None and duration_ms - busy >= MIN_IDLE_S * 1000:
                    add(busy, duration_ms, "tail")
            for a in ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age"):
                rows.append(dict(player=pl, age=a, batch_exponent=exp, idle_s=round(inner[a] + tail[a], 1),
                                 idle_inner_s=round(inner[a], 1), idle_tail_s=round(tail[a], 1), n_tcs=len(ids),
                                 multi_target_orders=multi, unknown_tc_orders=unknown, queue_resync_phantom_s=round(phantom[exp], 1), speed=speed, evidence="estimated"))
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
    cal = speed_check(ages)
    idle, idle_gaps = idle_tc(prod, res, ages, dur, cal["speed"])
    players = [p["number"] for p in r["players"]]
    return dict(production_orders=prod, research_orders=res, build_order=build_order(prod, res, build),
                age_ups=ages, idle_tc=idle, idle_tc_gaps=idle_gaps,
                order_gaps=order_gaps(r["events"], dur, players)), cal
