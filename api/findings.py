"""Hallazgos descriptivos derivados del contrato almacenado."""

from collections import Counter

from .schemas import Evidence, Finding, IdleTC, PlayerMetric, StoredAnalysis, metric
from .views import AGE_ES, AMOUNTS_NOTE, ORDERS_NOTE, amount_value


def descriptive(key: str, title: str, detail: str, values: list[PlayerMetric], evidence: Evidence,
                limitation: str | None = None) -> Finding:
    return Finding(id=key, kind="descriptive", title=title, detail=detail, values=values,
                   players=sorted({v.player for v in values}), evidence=evidence, limitation=limitation)


def decimal_text(value: object) -> str:
    return str(value).replace(".", ",") if isinstance(value, float) else str(value)


def player_text(values: list[PlayerMetric]) -> str:
    entries = [
        f"Jugador {v.player} ({decimal_text(v.metric.value)}{' s' if v.metric.unit == 's' else ''})"
        for v in values
    ]
    return " y ".join(filter(None, (", ".join(entries[:-1]), entries[-1])))


def timed_detail(values: list[PlayerMetric], duel: bool, action: str) -> str:
    if not duel or len(values) != 2:
        return f"{player_text(values)}."
    a, b = sorted(values, key=lambda v: float(v.metric.value or 0))
    delta = round(float(b.metric.value or 0) - float(a.metric.value or 0), 3)
    if not delta:
        return f"Jugador {a.player} y Jugador {b.player} a la vez ({decimal_text(a.metric.value)} s)."
    return f"Jugador {a.player} {action} {format(delta, 'g').replace('.', ',')} s antes que Jugador {b.player}."


def findings(analysis: StoredAnalysis) -> list[Finding]:
    out = []
    duel = analysis.header.duel_confirmed
    for row in analysis.comparison:
        values = [value for value in row.values if value.metric.value is not None]
        if not values:
            continue
        if row.key.startswith("age_arrival_"):
            detail = timed_detail(values, duel, f"llegó a {row.label.removeprefix('Llegada a ')}")
            out.append(descriptive(row.key, row.label, detail, values, row.evidence))
        elif row.key == "first_military_order":
            detail = timed_detail(values, duel, "emitió su primera orden militar")
            out.append(descriptive(row.key, "Primera unidad militar pedida", detail, values, row.evidence,
                                   ORDERS_NOTE))
        elif row.key in ("villagers_by_10", "houses_ordered", "commands_per_min"):
            title = "Comandos por minuto" if row.key == "commands_per_min" else row.label
            note = {"villagers_by_10": AMOUNTS_NOTE,
                    "commands_per_min": "Cuenta todos los comandos registrados. No es eAPM."}.get(row.key)
            out.append(descriptive(row.key, title, f"{player_text(values)}.", values, row.evidence, note))

    peaks: dict[int, IdleTC] = {}
    for idle in analysis.idle_tc:
        current = peaks.get(idle.player)
        if isinstance(idle.idle_s.value, (int, float)) and (
                current is None or idle.idle_s.value > float(current.idle_s.value or 0)):
            peaks[idle.player] = idle
    if peaks:
        values = [PlayerMetric(player=player, metric=row.idle_s) for player, row in sorted(peaks.items())]
        detail = ", ".join(f"Jugador {p} ({AGE_ES[r.age]}, {decimal_text(r.idle_s.value)} TC-s)"
                           for p, r in sorted(peaks.items())) + "."
        note = next(iter(peaks.values())).note
        if not all(row.comparable for row in analysis.idle_tc):
            note += " Las estimaciones no son comparables entre participantes."
        out.append(descriptive("idle_tc_peak", "Edad con mayor Idle TC estimado", detail, values, "estimated", note))

    if analysis.military.units:
        values = []
        for player in sorted({r.player for r in analysis.military.units}):
            units = sorted((r for r in analysis.military.units if r.player == player),
                           key=lambda r: (-r.ordered_total, r.unit or ""))
            names = [f"{r.unit or 'Unidad desconocida'} ({amount_value(r.ordered_total, r.ordered_per_building)})"
                     for r in units[:3]]
            values.append(PlayerMetric(player=player, metric=metric(", ".join(names), "reconstructed")))
        out.append(descriptive("military_composition", "Unidades militares más pedidas", f"{player_text(values)}.",
                               values, "reconstructed", f"Se muestran hasta tres por lectura total. {AMOUNTS_NOTE}"))

    if analysis.military.techs:
        counts = Counter(r.player for r in analysis.military.techs if r.is_military)
        values = [PlayerMetric(player=n, metric=metric(counts[n], unit="órdenes"))
                  for n in sorted({r.player for r in analysis.military.techs})]
        out.append(descriptive("military_techs", "Órdenes de tecnologías militares", f"{player_text(values)}.",
                               values, "observed"))

    if analysis.economy.market:
        values = [PlayerMetric(player=p, metric=metric(f"Compras ({r.buys.value}) y ventas ({r.sells.value})"))
                  for p, r in sorted(analysis.economy.market.items()) if r.buys.value or r.sells.value]
        if values:
            out.append(descriptive("market_use", "Operaciones de mercado", f"{player_text(values)}.", values, "observed"))

    limitation = " ".join(item.text for item in analysis.limitations if item.code != "idle_tc")
    out.append(Finding(id="unavailable_scope", kind="limitation", title="Alcance de la grabación",
                       detail="", players=[], values=[], evidence="unknown", limitation=limitation))
    return out

