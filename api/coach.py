"""Informe al leer una partida. Las reglas operan sobre comandos guardados y datos de cabecera."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import inf

from rtslab.knowledge.catalog import Catalog
from rtslab.knowledge.refdata import NON_MILITARY, obj, tech as tech_name

from .coach_rules import CLASSES, COUNTERS, COUNTER_METHOD, COUNTER_UNITS, ECON_CONTEXT, ECON_TECHS
from .schemas import BuildEvent, Coach, CoachIcon, CoachItem, Identity, Metric, StoredAnalysis
from .views import AGE_ES, AGES, TRAIN_QUANTITY, Age

ACCUMULATED = re.compile(r" \(acum\. \d+\)$")
UNVERIFIED_RULES = "Se omitieron reglas de desbloqueo o requisitos sin verificar en el catálogo de la civilización y la build."


def number(data: Metric) -> float | None:
    return float(data.value) if data.evidence != "unknown" and isinstance(data.value, (float, int)) else None


def clock(seconds: float) -> str:
    minutes, remainder = divmod(int(seconds), 60)
    return f"{minutes:02}:{remainder:02}"


def resign_time(analysis: StoredAnalysis, player: int) -> float | None:
    return next((row.t_s for row in analysis.timeline if row.player == player and row.what == "Rendición"
                 and row.kind == "other" and row.evidence == "observed"), None)


def item(type_, title, detail, evidence, calculation, players, section, t_s=None, icon=None):
    return CoachItem(type=type_, title=title, detail=detail, evidence=evidence, calculation=calculation,
                     players=list(players), section=section, t_s=t_s,
                     icon=CoachIcon(category=icon[0], name=icon[1]) if icon else None)


def unit(row: BuildEvent) -> str:
    return TRAIN_QUANTITY.sub("", ACCUMULATED.sub("", row.what or ""), count=1)


def unverified(report: Coach):
    if UNVERIFIED_RULES not in report.notes:
        report.notes.append(UNVERIFIED_RULES)


def unlock_age(civ: str | None, kind: str, ident: int, catalog: Catalog, report: Coach) -> Age | None:
    status = catalog.tree_status(civ, kind, ident)
    if status == "not_available":
        return None
    if status in ("available", "requires_research"):
        age = catalog.age(civ, kind, ident)
        if age in AGES:
            return age
    unverified(report)
    return None


def military(row: BuildEvent) -> bool:
    if row.kind == "build":
        return CLASSES.get(row.what or "") == "Torres"
    return row.kind == "train" and bool(name := unit(row)) and name not in NON_MILITARY


@dataclass
class Orders:
    player: int
    name: str
    civ: str | None
    arrivals: dict[Age, float] = field(default_factory=dict)
    clicks: dict[Age, float] = field(default_factory=dict)
    rows: list[BuildEvent] = field(default_factory=list)
    troops: list[BuildEvent] = field(default_factory=list)
    techs: dict[str, BuildEvent] = field(default_factory=dict)

    def classify(self, row: BuildEvent) -> str | None:
        # Se clasifica la línea de producción, nunca la mejora: el botón base no prueba que estuviera activa.
        name = row.what if row.kind == "build" else unit(row)
        return CLASSES.get(name or "")

    def age_at(self, t_s: float) -> Age:
        """Edad más alta con llegada observada antes de t_s."""
        reached: list[Age] = [age for age, arrival in self.arrivals.items() if arrival <= t_s]
        return max(reached, key=AGES.index) if reached else AGES[0]

    def upgrade_note(self, line: str, until: float) -> str:
        upgrades = [tech for tech in ("Man-at-Arms", "Long Swordsman") if line == "Línea de milicia"
                    and tech in self.techs and self.techs[tech].t_s <= until]
        if not upgrades:
            return ""
        orders = ", ".join(f"{tech} en el {clock(self.techs[tech].t_s)}" for tech in upgrades)
        return (f" Mejoras ordenadas: {orders}. Nuestro motor actual no puede confirmar de forma fiable "
                "si estaban activas a partir de la grabación.")

    def dominant(self, rows: list[BuildEvent], *, opening: bool = False) -> tuple[str | None, str | None]:
        groups: Counter[str] = Counter()
        unclassified: Counter[str] = Counter()
        for row in rows:
            if line := self.classify(row):
                groups[line] += 1
            else:
                unclassified[unit(row)] += 1
        if opening and groups.get("Torres", 0) < 2:
            groups.pop("Torres", None)
        ranked: list[tuple[int, str | None, str | None]] = [(count, line, None) for line, count in groups.items()]
        ranked.extend((count, None, name) for name, count in unclassified.items())
        ranked.sort(key=lambda group: group[0], reverse=True)
        if not ranked or (len(ranked) > 1 and ranked[0][0] == ranked[1][0]):
            return None, None
        return ranked[0][1], ranked[0][2]

    def partition(self, start: float, end: float = inf) -> list[BuildEvent]:
        return [row for row in self.troops if start <= row.t_s < end]

    def age_end(self, age: Age, duration: float = inf) -> float:
        return next((self.arrivals[next_age] for next_age in AGES[AGES.index(age) + 1:]
                     if next_age in self.arrivals), duration)

    def opening(self) -> tuple[str, tuple[str, str] | None]:
        feudal_click = self.clicks.get("Feudal Age")
        if feudal_click is not None and sum(row.kind == "train" and unit(row) == "Militia"
                                            for row in self.partition(0, feudal_click)) >= 3:
            return "Drush", ("units", "Militia")
        feudal, castle_click = self.arrivals.get("Feudal Age"), self.clicks.get("Castle Age")
        if feudal is None:
            return "sin lectura clara", None
        if (castle_click is not None and 0 <= castle_click - feudal < 180
                and not self.partition(feudal, castle_click)):
            return "Fast Castle", None
        rows = self.partition(feudal, feudal + 240)
        dominant, _ = self.dominant(rows, opening=True)
        if dominant in ("Scouts", "Arqueros", "Línea de milicia", "Lanceros", "Escaramuzadores", "Torres"):
            first = next(row for row in rows if self.classify(row) == dominant)
            return dominant, ("buildings", first.what or "") if first.kind == "build" else ("units", unit(first))
        return "sin lectura clara", None


def order_data(a: StoredAnalysis, rows: list[BuildEvent]) -> dict[int, Orders]:
    by_player = defaultdict(list)
    for row in sorted(rows, key=lambda row: row.t_s):
        by_player[row.player].append(row)
    data = {}
    for p in a.players:
        civ = p.civ.value if p.civ.evidence != "unknown" and isinstance(p.civ.value, str) else None
        orders = data[p.number] = Orders(p.number, p.name or p.alias, civ, rows=by_player[p.number])
        for row in orders.rows:
            if row.what and row.kind == "research":
                orders.techs.setdefault(row.what, row)
            if military(row):
                orders.troops.append(row)
        for age in (age for age in a.age_ups if age.player == p.number):
            arrival, click = number(age.arrival_s), number(age.order_s)
            if arrival is not None:
                orders.arrivals[age.age] = arrival
            if click is not None:
                orders.clicks[age.age] = click
        # Puede haber un clic al final de la partida sin una llegada registrada.
        for row in orders.rows:
            if row.kind == "age" and row.what in AGES:
                orders.clicks.setdefault(row.what, row.t_s)
    return data


def summary_facts(a: StoredAnalysis, data: dict[int, Orders]) -> list[CoachItem]:
    players = list(data)
    winner = data.get(a.result.winner) if a.result.winner is not None else None
    if winner:
        loser = data.get(a.result.resigned[0]) if a.result.resigned else None
        when = resign_time(a, loser.player) if loser else None
        civ = f" ({winner.civ})" if winner.civ else ""
        ending = f" {loser.name} se rindió" if loser else ""
        time = f" en el {clock(when)}" if when is not None else ""
        finish = f"{ending}{time}." if ending else ""
        outcome = item("fact", f"Ganó {winner.name}", f"Ganó {winner.name}{civ}.{finish}",
                       "reconstructed", "Ganador inferido de una única rendición en un duelo confirmado.",
                       players, "timeline", when)
    else:
        outcome = item("fact", "Ganador no determinado", a.result.note or "Falta evidencia para inferir el ganador.",
                       "unknown", "Se consulta el resultado inferido por el motor.", players, "tecnica")
    context = [f"{p.name} ({p.civ})" for p in data.values() if p.civ]
    if a.header.map.evidence != "unknown" and a.header.map.value:
        context.append(str(a.header.map.value))
    duration = number(a.header.duration_s)
    if duration is not None:
        context.append(f"{clock(duration)} de duración" if a.completeness.state == "complete"
                       else f"{clock(duration)} de grabación")
    facts = [outcome]
    if context:
        facts.append(item("fact", "Datos de la partida", " · ".join(context),
                          "observed" if a.completeness.state == "complete" else "reconstructed",
                          "Civilizaciones y mapa de la cabecera, duración del análisis.", players, "resumen"))
    return facts


def comparisons(a: Orders, b: Orders, openings: dict[int, str], report: Coach, me: int | None):
    # Una ventaja temporal es descriptiva. Para practicar se exige la misma apertura legible.
    comparable = openings[a.player] == openings[b.player] and openings[a.player] != "sin lectura clara"

    def compare(title, times, threshold, method, section, icon=None):
        first, second = times
        if abs(first - second) < threshold:
            return None
        early, late = (a, b) if first < second else (b, a)
        detail = f"{a.name} en el {clock(first)} y {b.name} en el {clock(second)}. Diferencia de {clock(abs(first - second))}."
        entry = item("difference", title, detail, "reconstructed", method, (early.player, late.player),
                     section, min(times), icon)
        if me == early.player:
            report.strengths.append(entry)
        elif me == late.player or me is None:
            report.improvements.append(entry)
        return entry, late

    for age in AGES[1:]:
        if age == "Feudal Age" and "Fast Castle" in openings.values():
            continue
        if age not in a.arrivals or age not in b.arrivals:
            continue
        found = compare(f"Llegada a {AGE_ES[age]}", (a.arrivals[age], b.arrivals[age]), 30,
                        "Diferencia de al menos 30 s entre dos llegadas observadas.", "timeline")
        if found:
            entry, late = found
            report.moments.append(entry)
            if comparable and me == late.player and age in a.clicks and age in b.clicks:
                other = b if late is a else a
                if late.clicks[age] > other.clicks[age]:
                    report.practice.append(item("recommendation", f"Ensaya el clic a {AGE_ES[age]}",
                        f"Repite la apertura {openings[late.player]} y ensaya el clic a {AGE_ES[age]} hacia el {clock(other.clicks[age])}. "
                        "Comprueba en la próxima grabación el minuto de la orden y el de llegada.", "reconstructed",
                        "Dos llegadas separadas por al menos 30 s, clic posterior y misma apertura inferida.",
                        (late.player,), "build-order", other.clicks[age]))

    # Ordenar una mejora antes que el rival no es por sí mismo un acierto: depende del plan y de la economía.
    timings = []
    for tech in ECON_TECHS:
        if tech not in a.techs or tech not in b.techs:
            continue
        ra, rb = a.techs[tech], b.techs[tech]
        if abs(ra.t_s - rb.t_s) >= 60:
            timings.append((abs(ra.t_s - rb.t_s), item("difference", f"Orden de {tech}",
                f"{a.name} en el {clock(ra.t_s)} y {b.name} en el {clock(rb.t_s)}. Diferencia de "
                f"{clock(abs(ra.t_s - rb.t_s))}. Su valor depende del plan y de la economía de cada uno.",
                "reconstructed", "Diferencia de al menos 60 s entre las primeras órdenes de investigación. "
                "Es descriptiva: no se califica como acierto ni como error.", (a.player, b.player),
                "build-order", min(ra.t_s, rb.t_s), ("techs", tech))))
    report.summary.extend(entry for _, entry in sorted(timings, key=lambda pair: pair[0], reverse=True)[:2])


def time_in_age(p: Orders, age: Age, duration: float) -> float | None:
    start = 0.0 if age == AGES[0] else p.arrivals.get(age)
    return None if start is None else p.age_end(age, duration) - start


def omission_age(p: Orders, tech: str, ident: int, duration: float, catalog: Catalog, report: Coach) -> Age | None:
    """Edad de desbloqueo si pasó al menos 10 min en ella, con su requisito previo ya ordenado."""
    if not p.rows or tech in p.techs:
        return None
    age = unlock_age(p.civ, "tech", ident, catalog, report)
    if age is None or age == AGES[0]:
        return None
    stay = time_in_age(p, age, duration)
    if stay is None or stay < 600:
        return None
    prerequisite = catalog.requires(p.civ, "tech", ident)
    if prerequisite and prerequisite["kind"] == "building":
        return age
    if prerequisite and prerequisite["kind"] == "tech":
        return age if tech_name(prerequisite["id"]) in p.techs else None
    unverified(report)
    return None


def tech_contrasts(p: Orders, rival: Orders, duration: float, catalog: Catalog, report: Coach, me: int | None):
    """Una mejora ordenada frente a su ausencia en el rival: descriptiva, nunca un acierto automático."""
    for tech, ident in ECON_TECHS.items():
        order = p.techs.get(tech)
        if order and (age := omission_age(rival, tech, ident, duration, catalog, report)):
            subject = "Ordenaste" if me == p.player else f"{p.name} ordenó"
            report.summary.append(item("difference", f"Orden de {tech}",
                f"{subject} {tech} en el {clock(order.t_s)}; {rival.name} no la ordenó. Su valor depende del plan "
                "y de la economía de cada uno.", "reconstructed",
                f"Primera orden de {tech} frente a su ausencia en el build order del otro participante, que pasó "
                f"al menos 10 min en {AGE_ES[age]}. Es descriptiva: no se califica como acierto.",
                (p.player, rival.player), "build-order", order.t_s, ("techs", tech)))


def omissions(p: Orders, duration: float, catalog: Catalog, report: Coach, me: int | None):
    """Una mejora no ordenada es un hecho y una posible oportunidad, no un error demostrado."""
    for tech, ident in ECON_TECHS.items():
        age = omission_age(p, tech, ident, duration, catalog, report)
        if age is None:
            continue
        stay = int((time_in_age(p, age, duration) or 0) // 60)
        source = f"disponible para {p.civ} en la build {catalog.data['build']}"
        context = ECON_CONTEXT.get(tech, "esa economía")
        report.improvements.append(item("fact", f"Sin orden de {tech}",
            f"{p.name} pasó {stay} min en {AGE_ES[age]} sin ordenar {tech} ({source}). Puede ser una oportunidad "
            f"de mejora si {context} limitaba su plan. Nuestro motor actual no puede reconstruir la recolección "
            "ni los recursos disponibles de forma fiable a partir de la grabación.",
            "reconstructed", f"Se busca la orden en todo el build order de la partida completa. {tech} se desbloquea "
            f"en {AGE_ES[age]}; se mide el tiempo entre llegadas observadas o hasta el final de la partida.",
            (p.player,), "build-order", p.arrivals.get(age), ("techs", tech)))
        if me == p.player:
            report.practice.append(item("recommendation", f"Revisa {tech} en tu plan de {AGE_ES[age]}",
                f"Al revisar la grabación, comprueba si en {AGE_ES[age]} {context} limitó tu plan. "
                f"Si fue así, incluye {tech} durante {AGE_ES[age]} y verifica en la próxima partida que aparece en "
                "el build order.", "reconstructed",
                f"Se deriva de la ausencia de la orden de {tech} tras {stay} min en {AGE_ES[age]}; es contextual, "
                "no un error demostrado.", (p.player,), "build-order", p.arrivals.get(age), ("techs", tech)))


def town_centers(a: Orders, b: Orders, report: Coach):
    if any("Castle Age" not in p.arrivals for p in (a, b)):
        return
    rows = [[row.t_s for row in p.rows if row.kind == "build" and row.what == "Town Center"
             and row.age == "Castle Age"] for p in (a, b)]
    if not any(rows):
        return
    def describe(p, times):
        moments = ", ".join(map(clock, times))
        return f"{p.name}: {len(times)} en {moments}" if times else f"{p.name}: sin órdenes registradas"
    entry = item("difference", "Centros urbanos adicionales en Castillos",
                 f"{describe(a, rows[0])}. {describe(b, rows[1])}. Las órdenes no indican si se completaron los edificios.",
                 "reconstructed", "Se cuentan los comandos Town Center entre las llegadas observadas a Castillos e Imperial.",
                 (a.player, b.player), "build-order", min(t for times in rows for t in times), ("buildings", "Town Center"))
    # La diferencia no califica el boom como mejor o peor.
    report.summary.append(entry)


def responses(rival: Orders, mine: Orders | None, catalog: Catalog | None, report: Coach, *, track_changes: bool):
    previous = None
    changes: list[CoachItem] = []
    replies: list[tuple[CoachItem, CoachItem]] = []
    hypotheses: list[tuple[float, CoachItem]] = []
    # Los monjes cuentan para las contras aunque se excluyan del resumen de órdenes militares.
    tactical_orders = [row for row in rival.rows if military(row)
                       or (row.kind == "train" and rival.classify(row) == "Monjes")]
    for age in AGES:
        start = 0.0 if age == AGES[0] else rival.arrivals.get(age)
        if start is None:
            continue
        end = rival.age_end(age)
        rows = [row for row in tactical_orders if start <= row.t_s < end]
        line, unclassified = rival.dominant(rows)
        if unclassified:
            t_s = next(row.t_s for row in rows if row.kind == "train" and unit(row) == unclassified)
            report.summary.append(item("fact", f"Órdenes de {unclassified}",
                f"En {AGE_ES[age]} predominaron las órdenes de {unclassified} de {rival.name}, "
                "sin clasificar en la tabla genérica.", "reconstructed",
                "Se cuenta cada fila de órdenes una vez, por clase genérica o por nombre si la unidad carece de clase.",
                (rival.player,), "militar", t_s, ("units", unclassified)))
        if not line:
            previous = None
            continue
        first = next(row for row in rows if rival.classify(row) == line)
        if track_changes and previous and line != previous:
            changes.append(item("difference", "Cambio de clase dominante",
                f"En {AGE_ES[age]} predominaron las órdenes de {line} de {rival.name}. "
                f"En el tramo anterior predominaron las de {previous}.", "reconstructed", COUNTER_METHOD,
                (rival.player,), "militar", first.t_s))
        previous = line
        if not mine or catalog is None:
            continue
        alternatives: list[tuple[CoachItem, CoachItem]] = []
        own_rows = mine.partition(start, end)
        # La edad alcanzada y el árbol delimitan las alternativas. La orden del botón no prueba la mejora.
        reached = AGES.index(mine.age_at(first.t_s))
        for label in COUNTERS.get(line, ()):
            units, needs, buttons = [], [], set()
            for ident in COUNTER_UNITS[label]:
                age_needed = unlock_age(mine.civ, "unit", ident, catalog, report)
                if age_needed is None or AGES.index(age_needed) > reached:
                    continue
                root = catalog.line_root(mine.civ, ident)
                if root is None:
                    unverified(report)
                    continue
                requirement = catalog.requires(mine.civ, "unit", ident)
                tech = (catalog.upgrade_tech(ident) if root != ident else
                        requirement["id"] if requirement["kind"] == "tech" else None)
                if tech is None and (root != ident or catalog.tree_status(mine.civ, "unit", ident) == "requires_research"):
                    unverified(report)
                    continue
                if tech is not None:
                    tech_age = unlock_age(mine.civ, "tech", tech, catalog, report)
                    if tech_age is None or AGES.index(tech_age) > reached:
                        continue
                    needs.append(tech_name(tech))
                units.append(obj(ident))
                buttons.add(obj(root))
            if not units:
                continue
            available = f"disponible para {mine.civ} en la build {catalog.data['build']}"
            requirement = f"; requiere investigar {' o '.join(needs)}" if needs else ""
            reply = next((row for row in own_rows if unit(row) in buttons), None)
            timing = (f"Primera orden de esa línea de {mine.name} en el {clock(reply.t_s)}." if reply
                      else f"Sin una orden de esa línea registrada de {mine.name} en ese tramo.")
            entry = item("hypothesis", f"{label} frente a órdenes de {line}",
                         f"{line} predominó entre las órdenes de {rival.name} en {AGE_ES[age]}."
                         f"{rival.upgrade_note(line, end)} Alternativa por explorar: {', '.join(units)} "
                         f"({available}{requirement}). {timing}",
                         "estimated", COUNTER_METHOD, (mine.player, rival.player), "militar",
                         reply.t_s if reply else None, ("units", unit(reply) if reply else units[0]))
            delay = reply.t_s - first.t_s if reply else inf
            if delay > 0:
                hypotheses.append((delay, entry))
            title = "Primera orden compatible" if reply else "Sin orden compatible en el tramo"
            detail = (f"Primera orden de {label} frente a {line}." if reply
                      else f"Sin orden de {label.lower()} frente a {line} en {AGE_ES[age]}.")
            moment = entry.model_copy(update={"title": title, "detail": detail,
                                              "t_s": reply.t_s if reply else first.t_s})
            alternatives.append((entry, moment))
        if alternatives:
            replies.append(min(alternatives, key=lambda pair: pair[0].t_s if pair[0].t_s is not None else inf))
    report.hypotheses.extend(entry for _, entry in sorted(hypotheses, key=lambda pair: pair[0], reverse=True)[:3])
    moments = [moment.model_copy(update={"detail": f"{moment.detail} Ver hipótesis."})
               if entry in report.hypotheses else moment for entry, moment in replies]
    return changes, moments


def review_moments(a: StoredAnalysis, data: dict[int, Orders], me: int | None, candidates: list[CoachItem]):
    first_orders = []
    for p in data.values():
        first = next((row for row in p.troops if row.kind == "build" or
                      (unit(row) and not unit(row).startswith("unit_"))), None)
        # Si otro momento ya marca ese instante (por ejemplo, la primera orden compatible), no se repite.
        if first and not any(candidate.t_s == first.t_s for candidate in candidates):
            name = unit(first) if first.kind == "train" else first.what
            label = p.classify(first) or name
            detail = f"{p.name} emitió su primera orden militar registrada" + (f" ({label})." if label else ".")
            category = "units" if first.kind == "train" else "buildings"
            first_orders.append(item("fact", "Primera orden militar", detail, "observed", "Primera fila militar del build order.",
                                     (p.player,), "build-order", first.t_s, (category, name) if name else None))
    candidates.extend(sorted(first_orders, key=lambda entry: entry.t_s or 0.0))
    idle = [(n, row) for row in a.idle_tc if (me is None or row.player == me) and (n := number(row.idle_s)) is not None
            and n > 0 and row.player in data and (row.age == AGES[0] or row.age in data[row.player].arrivals)]
    if idle:
        _, row = max(idle, key=lambda pair: pair[0])
        p = data[row.player]
        start = 0.0 if row.age == AGES[0] else p.arrivals[row.age]
        candidates.append(item("fact", "Idle TC estimado en " + AGE_ES[row.age],
            f"{AGE_ES[row.age]} fue el tramo con mayor estimación de Idle TC de {p.name}. Estimación, para revisar.",
            "estimated", "Mayor total estimado por edad entre los tramos disponibles. La marca indica el inicio de la edad.",
            (p.player,), "economia", start))
    for player in a.result.resigned:
        time = resign_time(a, player)
        if player in data and time is not None:
            candidates.append(item("fact", "Rendición", f"{data[player].name} se rindió.", "observed",
                                   "Comando RESIGN del timeline.", (player,), "timeline", time))
    return sorted(candidates[:5], key=lambda entry: entry.t_s or 0.0)


def make_coach(a: StoredAnalysis, rows: list[BuildEvent], identity: Identity, catalog: Catalog | None = None) -> Coach:
    data = order_data(a, rows)
    facts = summary_facts(a, data)
    problems = []
    if not a.header.header_validated:
        problems.append("la versión de guardado no está validada")
    if a.completeness.state != "complete":
        problems.append("el final no está confirmado")
    if not a.header.duel_confirmed or len(data) != 2:
        problems.append("la partida no es un duelo confirmado")
    if problems:
        return Coach(state="insufficient", summary=facts, notes=[f"Sin recomendaciones porque {', '.join(problems)}."])
    me = identity.me if identity.me in data else None
    report = Coach(state="ready" if me is not None else "limited", summary=facts)
    if me is None:
        report.notes.append("Informe de ambos participantes hasta que se confirme la identidad.")
    if not catalog or catalog.schema < 3 or catalog.data["build"] != a.header.game_build.value:
        catalog = None
        unverified(report)
    if Counter(row.player for row in rows) != a.build_order_totals or not rows:
        report.notes.append("El análisis carece de órdenes guardadas suficientes para una lectura de apertura.")
        return report
    openings = {}
    for player, p in data.items():
        label, icon = p.opening() if p.rows else ("sin lectura clara", None)
        openings[player] = label
        note = p.upgrade_note(label, p.arrivals.get("Feudal Age", 0.0) + 240)
        report.summary.append(item("hypothesis", f"Apertura de {p.name}", f"{p.name}: {label}.{note}", "estimated",
            "Drush: al menos tres órdenes de Militia antes del clic a Feudal. Fast Castle: clic a Castillos antes de "
            "3:00 desde la llegada a Feudal, sin órdenes militares entre ambos. En otro caso, clase dominante por "
            "cantidad de órdenes en los primeros 4:00 de Feudal (al menos dos órdenes para Torres).",
            (player,), "build-order", p.arrivals.get("Feudal Age"), icon))
    left, right = data.values()
    duration = number(a.header.duration_s)
    if duration is not None and catalog is not None:
        for p, other in ((left, right), (right, left)):
            if me == p.player or me is None:
                tech_contrasts(p, other, duration, catalog, report, me)
                omissions(p, duration, catalog, report, me)
    comparisons(left, right, openings, report, me)
    if left.rows and right.rows:
        town_centers(left, right, report)
    changes, replies = [], []
    for p in data.values():
        mine = data[me] if me is not None and me != p.player else None
        changed, compatible = responses(p, mine, catalog, report, track_changes=me != p.player)
        changes.extend(changed)
        replies.extend(compatible)
    report.moments = review_moments(a, data, me, report.moments + changes + replies)
    report.strengths = report.strengths[:3]
    report.improvements = sorted(report.improvements, key=lambda entry: {"verified_error": 0, "fact": 1}.get(entry.type, 2))[:3]
    report.practice = report.practice[:2]
    return report
