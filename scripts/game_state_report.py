"""Inspecciona la reconstrucción experimental de una grabación terminada."""

import argparse
from bisect import bisect_right
from collections import Counter
from html import escape
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
# `python -I` no añade la carpeta del script, donde están los módulos hermanos.
sys.path.insert(1, str(Path(__file__).resolve().parent))

from rtslab.analysis import game_state
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, sync_samples
from rtslab.knowledge import catalog as knowledge, refdata

if __package__:
    from .spatial_report import _parse_clock, output_path, write_new
else:
    from spatial_report import _parse_clock, output_path, write_new

LABELS = dict(ordered="Ordenado", estimated_complete="Finalización estimada",
              corroborated_complete="Finalización corroborada", delete_ordered="Borrado ordenado",
              implied_by_successor="Requisito implícito por sucesor", villager="Aldeanos", military="Militares",
              building="Edificio", technology="Tecnología", population_alive="Población viva",
              population_capacity="Capacidad de población", population_blocked="Bloqueo por población",
              resources="Existencias", food="Comida", wood="Madera", stone="Piedra", gold="Oro",
              no_verified_losses="Faltan bajas verificadas",
              no_verified_population_capacity="Falta capacidad verificada",
              no_verified_population_or_capacity="Faltan población viva y capacidad verificadas",
              no_verified_resource_stocks="Faltan existencias y recolección verificadas",
              catalog_unavailable="Catálogo ausente", initial_objects_unavailable="Objetos iniciales ausentes",
              incomplete_queue_estimates="Colas con estimaciones incompletas",
              unit_type_unavailable="Falta el ID de tipo de una orden de producción",
              invalid_order_amount="Cantidad de la orden inválida",
              nominal_duration_unavailable="Falta la duración nominal",
              missing_type_id="Falta el ID de tipo",
              prior_queue_duration_unresolved="Duración de un pedido anterior desconocida",
              no_instance_link="Sin enlace a una instancia",
              no_linked_command="Sin comando observado sobre la instancia enlazada",
              trained_unit_type_unresolved="Tipo de unidad entrenada indeterminado",
              no_sync_samples="Sin muestras SYNC", sync_read_error="Error al leer SYNC", sync_not_requested="SYNC sin solicitar",
              lower_bound_exceeds_ordered="La cota supera las órdenes registradas",
              initial_objects_unverified_save=("Aviso: la lectura de objetos iniciales solo está verificada en el "
                                               "guardado 67.2; revisa enlaces de edificios y cotas inferiores."))
NOTICE = ("Experimental. Tiempos nominales sin bonificaciones, cancelaciones ni rechazos: las unidades en parejas "
          "o gratuitas superan lo ordenado. La cota inferior cuenta unidades creadas (no vivas) y usa los comandos "
          "de toda la partida. Validado solo con 10 partidas SAGE de otro build; SYNC y el escenario de cola de "
          "las investigaciones no superaron la validación.")


def _clock(t_ms):
    minutes, seconds = divmod(int(t_ms) // 1000, 60)
    return f"{minutes:02d}:{seconds:02d}"


def _shown(row):
    reason = row.get("reason")
    detail = f" · {LABELS.get(reason, reason)}" if reason else ""
    return f'{row["value"] if row["value"] is not None else "—"} [{row["evidence"]}{detail}]'


def _names(state):
    kinds = {("unit", o["id"]) for o in state["orders"] if o["kind"] == "unit"}
    kinds |= {("tech", t["id"]) for t in state["technologies"]}
    kinds |= {("building", b["building_id"]) for b in state["buildings"]}
    return {f"{kind}:{i}": (refdata.tech(i) if kind == "tech" else refdata.obj(i)) or f"#{i}"
            for kind, i in kinds if i is not None}


def _counts(rows):
    return ", ".join(f"{LABELS[k]} {n} [{e}]" for (k, e), n in sorted(
        Counter((r["state"], r["evidence"]) for r in rows).items())) or "sin órdenes registradas"


def render_text(state, t_ms, reference=None):
    current = game_state.state_at(state, t_ms)
    lines = [NOTICE, *(LABELS.get(w, w) for w in state["warnings"]), f'Instante {_clock(current["t_ms"])} · algoritmo {state["algorithm"]["version"]}',
             f'Catálogo {_shown(state["catalog"])} · máximo ID inicial {_shown(state["initial_max_id"])}']
    for player, view in current["players"].items():
        lines.append(f"Jugador {player}")
        prod = view["production"]
        for group, row in prod["groups"].items():
            line = (f'  {LABELS[group]} · ordenado {_shown(row["ordered"])} · estimado {_shown(row["estimated"])}'
                    f' · cota inferior {_shown(row["lower_bound"])} · pedidos sin estimación {row["unknown_orders"]["value"]}')
            if reference is not None:
                truth = reference.get(player, {}).get(group)
                estimate = row["estimated"]["value"]
                delta = estimate - bisect_right(truth, current["t_ms"]) if truth is not None and estimate is not None else "—"
                line += f" · estimado − referencia {delta}"
            lines.append(line)
        lines.append(f'  Cota inferior de unidades {_shown(prod["lower_bound_units"])}')
        lines.append(f'  Edificios · {_counts(view["buildings"])}')
        lines.append(f'  Tecnologías · {_counts(view["technologies"])}')
        implied = sum("implication" in row for row in view["technologies"])
        lines.append(f'  Requisitos implícitos {implied} · investigaciones sin estimación '
                     f'{prod["unknown_research_orders"]["value"]}')
        if prod["unknown_unit_type_orders"]["value"]:
            lines.append(f'  Órdenes de unidad sin tipo {prod["unknown_unit_type_orders"]["value"]}')
    lines.append(f'Órdenes sin jugador atribuido {current["unassigned_orders"]["value"]}')
    for name, row in current["unknowns"].items():
        if name == "resources":
            lines.extend(f'  {LABELS[k]} {_shown(v)}' for k, v in row.items())
        else:
            lines.append(f'  {LABELS[name]} {_shown(row)}')
    sync = state["sync"]
    lines.append(f'SYNC · señal experimental · {len(sync["samples"])} muestras' if sync["samples"]
                 else f'SYNC · {_shown(sync)}')
    return "\n".join(lines)


def render_html(state, t_ms, reference=None):
    cutoff = game_state.state_at(state, t_ms)["t_ms"]
    current = render_text(state, cutoff, reference)
    payload = dict(
        production=[r for r in state["production"] if r["t_ms"] <= cutoff],
        transitions=[r for r in state["transitions"] if r["t_ms"] <= cutoff],
        buildings=[b for b in state["buildings"] if b["ordered"]["t_ms"] <= cutoff],
        queues=state["queues"], sync=state["sync"], reference=reference, labels=LABELS,
        players=state["players"], unknowns=state["unknowns"], catalog=state["catalog"], names=_names(state),
        initial_max_id=state["initial_max_id"],
        unassigned=[o["t_ms"] for o in state["orders"] if o["attributed_player"]["value"] is None])
    data = escape(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    return f"""<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Estado de partida de AoE2</title>
<style>
body {{ font: 16px system-ui, sans-serif; margin: 2rem auto; padding: 0 1rem; max-width: 80rem }}
table {{ width: 100%; border-collapse: collapse; font-size: .9rem; font-variant-numeric: tabular-nums }}
th, td {{ border-bottom: 1px solid #aaa; padding: .28rem .45rem; text-align: left }}
label {{ margin-right: 1rem }} input[type=range] {{ width: min(34rem, 55vw) }}
pre {{ white-space: pre-wrap }} section {{ margin: 1.5rem 0 }} .scroll {{ max-height: 25rem; overflow: auto }}
thead {{ position: sticky; top: 0; background: Canvas }}
</style>
<h1>Estado de partida de AoE2</h1><p>{escape(NOTICE)}</p>
{"".join(f"<p><strong>{escape(LABELS[w])}</strong></p>" for w in state["warnings"])}
<label>Instante <input id="time" type="range" min="0" max="{int(cutoff)}" value="{int(cutoff)}"></label>
<output id="clock" for="time"></output>
<label>Jugador <select id="player"><option value="">Todos</option></select></label>
<section aria-label="Resumen"><pre id="summary">{escape(current)}</pre></section>
<section><h2>Transiciones</h2><label>Tipo <select id="kind"><option value="">Todos</option>
<option value="building">Edificio</option><option value="technology">Tecnología</option></select></label>
<div class="scroll" id="timeline"></div></section>
<section><h2>Órdenes de construcción</h2><div class="scroll" id="buildings"></div></section>
<section><h2>Colas por edificio</h2><div class="scroll" id="queues"></div></section>
<section><h2>SYNC · señal experimental</h2><div class="scroll" id="sync"></div></section>
<template id="payload">{data}</template>
""" + _HTML_SCRIPT + "</html>\n"


_HTML_SCRIPT = r"""
<script>
const get = id => document.getElementById(id);
const data = JSON.parse(get('payload').content.textContent);
const label = key => data.labels[key] ?? key;
const named = (kind, id) => data.names[kind + ':' + id] ?? (id === null || id === undefined ? '—' : '#' + id);
const clock = ms => Math.floor(ms / 60000) + ':' + String(Math.floor(ms / 1000) % 60).padStart(2, '0');
const shown = row => (row.value ?? '—') + ' [' + row.evidence + (row.reason ? ' · ' + label(row.reason) : '') + ']';
const timestamp = row => row.value === null ? shown(row) : clock(row.value) + ' [' + row.evidence + ']';
for (const player of data.players) get('player').add(new Option('Jugador ' + player, player));

function table(id, headers, rows, empty) {
  if (!rows.length) { get(id).textContent = empty; return; }
  const table = document.createElement('table');
  const header = table.createTHead().insertRow();
  for (const text of headers) {
    const cell = document.createElement('th');
    cell.scope = 'col';
    cell.textContent = text;
    header.append(cell);
  }
  const body = table.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const value of row) tr.insertCell().textContent = value ?? '—';
  }
  get(id).replaceChildren(table);
}

function update() {
  const time = Number(get('time').value);
  const player = get('player').value;
  const kind = get('kind').value;
  const visible = p => !player || String(p) === player;
  get('clock').textContent = clock(time);
  const transitions = data.transitions.filter(r => r.t_ms <= time && visible(r.player));
  const latest = new Map();
  const implied = new Set();
  for (const row of transitions) {
    const key = [row.player, row.kind, row.seq ?? row.id].join('/');
    if (row.state === 'implied_by_successor') implied.add(key);
    else {
      const terminal = row.kind === 'building' ? 'delete_ordered' : 'corroborated_complete';
      if (latest.get(key)?.state !== terminal) latest.set(key, row);
    }
  }
  const production = new Map();
  for (const row of data.production) if (row.t_ms <= time && visible(row.player)) production.set(row.player, row);
  const summary = ['Catálogo ' + shown(data.catalog) + ' · máximo ID inicial ' + shown(data.initial_max_id)];
  for (const [p, prod] of production) {
    summary.push('Jugador ' + p);
    for (const [group, row] of Object.entries(prod.groups)) {
      const reference = data.reference?.[p]?.[group];
      const diff = data.reference ? ' · estimado − referencia ' +
        (reference && row.estimated.value !== null ? row.estimated.value - reference.filter(t => t <= time).length : '—') : '';
      summary.push('  ' + label(group) + ' · ordenado ' + shown(row.ordered) + ' · estimado ' +
        shown(row.estimated) + ' · cota inferior ' + shown(row.lower_bound) +
        ' · pedidos sin estimación ' + row.unknown_orders.value + diff);
    }
    summary.push('  Cota inferior de unidades ' + shown(prod.lower_bound_units));
    for (const type of ['building', 'technology']) {
      const counts = new Map();
      for (const row of latest.values()) if (row.player === p && row.kind === type) {
        const name = label(row.state) + ' [' + row.evidence + ']';
        counts.set(name, (counts.get(name) ?? 0) + 1);
      }
      const entries = [...counts].map(([name, n]) => n + ' ' + name);
      summary.push('  ' + label(type) + ' · ' + (entries.join(', ') || 'sin órdenes registradas'));
    }
    summary.push('  Requisitos implícitos ' + [...implied].filter(k => k.startsWith(p + '/')).length +
      ' · investigaciones sin estimación ' + prod.unknown_research_orders.value);
    if (prod.unknown_unit_type_orders.value)
      summary.push('  Órdenes de unidad sin tipo ' + prod.unknown_unit_type_orders.value);
  }
  summary.push('Órdenes sin jugador atribuido ' + data.unassigned.filter(t => t <= time).length);
  for (const [key, row] of Object.entries(data.unknowns)) {
    if (key === 'resources') {
      for (const [resource, stock] of Object.entries(row)) summary.push(label(resource) + ' ' + shown(stock));
    } else summary.push(label(key) + ' ' + shown(row));
  }
  get('summary').textContent = summary.join('\n');

  table('timeline', ['Instante', 'Jugador', 'Tipo', 'Qué', 'Secuencia BUILD', 'Transición', 'Evidencia'],
    transitions.filter(r => !kind || r.kind === kind).map(r => [
      clock(r.t_ms), r.player, label(r.kind), named(r.kind === 'building' ? 'building' : 'tech', r.id), r.seq,
      label(r.state) + (r.successor_id !== undefined ? ' (sucesor ' + named('tech', r.successor_id) + ')' : ''),
      r.evidence
    ]), 'Sin transiciones en la selección.');
  const builds = data.buildings.filter(b => b.ordered.t_ms <= time && visible(b.player)).map(b => [
    b.seq, b.player, clock(b.ordered.t_ms), named('building', b.building_id), b.point?.join(', '), b.builders,
    shown(b.nominal_time_s), shown(b.instance_ids), timestamp(b.estimated_finish_ms),
    b.corroborated_complete.value === null || b.corroborated_complete.value <= time ?
      timestamp(b.corroborated_complete) : '—'
  ]);
  table('buildings', ['Secuencia', 'Jugador', 'Orden', 'Tipo de edificio', 'Posición', 'Constructores del modelo',
    'Duración nominal (s)', 'Instancias enlazadas', 'Fin estimado', 'Primer uso funcional'],
    builds, 'Sin órdenes de construcción en la selección.');
  const queueRows = data.queues.flatMap(q => q.jobs.filter(r => r.ordered_ms <= time && visible(r.player))
    .map(r => [q.instance_id, r.player, r.kind, named(r.kind, r.id), r.seq, clock(r.ordered_ms),
      timestamp(r.start_ms), timestamp(r.finish_ms), timestamp(r.effective_finish_ms)]));
  table('queues', ['Edificio', 'Jugador', 'Tipo', 'Qué', 'Secuencia', 'Orden', 'Inicio', 'Fin nominal', 'Fin aplicado'],
    queueRows, 'Sin pedidos asignados en la selección.');
  const syncRows = data.sync.samples.filter(r => r.t_ms <= time).flatMap(r =>
    Object.entries(r.players).filter(([p]) => visible(p)).map(([p, v]) =>
      [clock(r.t_ms), p, shown(v.obj_count), shown(v.total_res)]));
  table('sync', ['Instante', 'Jugador', 'obj_count', 'total_res'], syncRows,
    data.sync.reason ? label(data.sync.reason) : 'Sin muestras en la selección.');
}
for (const id of ['time', 'player', 'kind']) get(id).addEventListener('input', update);
update();
</script>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--until", type=_parse_clock)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    try:
        json_path = output_path(args.json) if args.json else None
        html_path = output_path(args.html) if args.html else None
        if json_path is not None and json_path == html_path:
            raise ValueError("Usa rutas de salida distintas para JSON y HTML.")
        replay = parse_replay(args.recording)
        if not replay["meta"]["usable"]:
            parser.exit(1, "La grabación no es utilizable.\n")
        if not replay["meta"]["end_confirmed"]:
            parser.exit(1, "La grabación no confirma el final de la partida.\n")
        catalog = knowledge.load_folder(args.catalog)
        if replay["meta"]["game_build"] is not None and catalog.data["build"] != replay["meta"]["game_build"]:
            raise ValueError("El build del catálogo difiere del de la grabación.")
        state = game_state.build(replay, catalog, initial_objects.read(args.recording), sync_samples.read(args.recording))
        cutoff = state["duration_ms"] if args.until is None else min(args.until, state["duration_ms"])
        reference = None
        if args.reference:
            if __package__:
                from .validate_game_state_sage import read_reference
            else:
                from validate_game_state_sage import read_reference
            ref = read_reference(args.reference, state["initial_max_id"]["value"])
            reference = {str(p): groups for p, groups in ref.unit_times.items()}
        if json_path:
            report = dict(state, inspection=game_state.state_at(state, cutoff))
            if reference is not None:
                report["reference_unit_creation_ms"] = reference
            write_new(json_path, json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
        if html_path:
            write_new(html_path, render_html(state, cutoff, reference))
        print(render_text(state, cutoff, reference))
    except OSError:
        parser.exit(1, "No se pudo leer una entrada o crear la salida. Comprueba que la salida no exista.\n")
    except (ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
