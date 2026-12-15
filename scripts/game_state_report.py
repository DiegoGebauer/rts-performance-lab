"""Inspecciona la reconstrucción experimental de una grabación terminada."""

import argparse
from bisect import bisect_right
from collections import Counter
from html import escape
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(1, str(Path(__file__).resolve().parent))

from rtslab.analysis import game_state, game_state_v2, game_state_v3, game_state_v4
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, queue_commands, sync_samples
from rtslab.knowledge import catalog as knowledge, refdata

if __package__:
    from .spatial_report import _parse_clock, output_path, write_new
else:
    from spatial_report import _parse_clock, output_path, write_new

GROUPS = {"villager": "Aldeanos", "military": "Militares"}
EVIDENCE = {"observed": "Observado", "reconstructed": "Reconstruido", "corroborated": "Corroborado",
            "estimated": "Estimado", "unknown": "Desconocido"}
TRANSITIONS = dict(ordered="Orden", estimated_complete="Fin estimado", completion_upper_bound="Primer uso funcional",
                   corroborated_complete="Fin corroborado", delete_ordered="Borrado", cancelled="Cancelación",
                   implied_by_successor="Requisito implícito por sucesor")
WARNINGS = dict(initial_objects_unavailable="Registro inicial ausente",
                initial_objects_unverified_save="Lectura de objetos iniciales sin verificar para este guardado",
                queue_commands_unavailable="Lectura ampliada de comandos ausente",
                queue_action_count_mismatch="El recuento de acciones no permite alinear los campos ampliados",
                queue_layout_mismatch="Algunos comandos tienen un formato no reconocido",
                production_modifiers_verified_on_other_build="Modificadores medidos en otro build")
NOTICE = ("Reconstrucción retrospectiva de producción acumulada. Las cotas inferiores no están garantizadas. "
          "El error de la estimación crece a partir de 10–20 minutos.")


def _clock(t_ms):
    minutes, seconds = divmod(int(t_ms) // 1000, 60)
    return f"{minutes}:{seconds:02d}"


def _shown(row):
    value = row["value"]
    return f'{value if value is not None else "—"} [{EVIDENCE[row["evidence"]]}]'


def _inspect(state, t_ms):
    engine = {1: game_state, 2: game_state_v2, 3: game_state_v3, 4: game_state_v4}[state["algorithm"]["version"]]
    return engine.state_at(state, t_ms)


def _coverage(state) -> game_state.Row:
    links = Counter(e["link"].get("rule") for e in state["entities"])
    condition = Counter(r["status"] for r in state.get("cancellations", []))
    return dict(
        links={k: links[k] for k in ("L1", "L2")}, sites=len(state["buildings"]),
        linked_sites=len({e["link"]["build_seq"] for e in state["entities"] if "build_seq" in e["link"]}),
        orders=len(state["orders"]),
        unknown_orders=sum(o["queue_estimate"]["value"] is None for o in state["orders"]),
        cancellations=sum(condition.values()), ambiguous=condition["ambiguous_slot"],
        no_pending=condition["no_pending_item"], mismatches=state.get("command_coverage", {}).get("layout_mismatch", {}),
        modifiers={m["effect"]["id"]: m["n"] for m in state.get("modifier_applications", [])})


def _count_rows(production):
    counts = {}
    for group, row in production["groups"].items():
        counts[group] = dict(lower=row["lower_bound"]["value"], upper=row.get("ordered_max", row["ordered"])["value"],
                             estimate=row["estimated"]["value"])
    if "reliability" in production:
        counts["units"] = dict(lower=production["lower_bound_units"]["value"])
        for key in ("upper", "estimate"):
            values = [counts[group][key] for group in GROUPS]
            counts["units"][key] = None if None in values else sum(values)
    return counts


def _interval(row):
    lower, upper, estimate = (row[k] for k in ("lower", "upper", "estimate"))
    start, end = (value if value is not None else "—" for value in (lower, upper))
    if lower is not None and upper is not None and lower > upper:
        return f"cota {start} · máximo {end} · intervalo en conflicto"
    if estimate is not None and ((lower is not None and estimate < lower) or (upper is not None and estimate > upper)):
        return f"[{start} – {end}] · estimación fuera del intervalo"
    return f"[{start} – {end}] · estimado {estimate if estimate is not None else '—'}"


def render_text(state, t_ms, reference=None, baseline=None, comparison=None):
    current = _inspect(state, t_ms)
    previous = {prior["algorithm"]["version"]: _inspect(prior, t_ms)["players"]
                for prior in (baseline, comparison) if prior is not None}
    coverage = _coverage(state)
    lines = [NOTICE, *(WARNINGS.get(w, w) for w in state["warnings"]),
             f'Instante {_clock(current["t_ms"])}  |  Algoritmo {state["algorithm"]["version"]}',
             f'Catálogo {_shown(state["catalog"])}  |  Máximo ID inicial {_shown(state["initial_max_id"])}',
             f'Enlaces L1 {coverage["links"]["L1"]}, L2 {coverage["links"]["L2"]} '
             f'({coverage["linked_sites"]}/{coverage["sites"]} órdenes BUILD)',
             f'Órdenes sin estimación {coverage["unknown_orders"]}/{coverage["orders"]}  |  '
             f'Cancelaciones {coverage["cancellations"]}, ambiguas {coverage["ambiguous"]}, '
             f'sin ítem pendiente {coverage["no_pending"]}']
    if coverage["mismatches"]:
        lines.append("Formatos no reconocidos  " + ", ".join(f"{k} {v}" for k, v in coverage["mismatches"].items()))
    if coverage["modifiers"]:
        lines.append("Modificadores  " + ", ".join(f"{k} × {v}" for k, v in coverage["modifiers"].items()))
    for player, view in current["players"].items():
        lines.append(f"Jugador {player}")
        prod = view["production"]
        if reliability := prod.get("reliability"):
            lines.append(f'  Horizonte {reliability["horizon"]} min · órdenes sin estimación {reliability["unknown_orders"]} '
                         f'· cancelaciones sin ítem {reliability["unmatched_cancellations"]}')
        for group, row in _count_rows(prod).items():
            parts = [_interval(row)]
            if group in GROUPS:
                parts.extend(f'v{version} {_shown(players[player]["production"]["groups"][group]["estimated"])}'
                             for version, players in previous.items() if player in players)
            if reference is not None and group in GROUPS:
                truth = reference.get(player, {}).get(group)
                estimate = row["estimate"]
                delta = estimate - bisect_right(truth, current["t_ms"]) if truth is not None and estimate is not None else "—"
                parts.append(f"estimado − referencia {delta}")
            lines.append(f'  {GROUPS.get(group, "Unidades totales")}  |  ' + "  |  ".join(parts))
        if "population_capacity" in view:
            lines.append(f'  Capacidad {_shown(view["population_capacity"])}')
    lines.append(f'SYNC {len(state["sync"]["samples"])} muestras  |  '
                 f'total_res {state["sync"].get("total_res_status", state["sync"]["status"])}')
    return "\n".join(lines)


def _names(state):
    kinds = {(o["kind"], o["id"]) for o in state["orders"]}
    kinds |= {("building", b["building_id"]) for b in state["buildings"]}
    kinds |= {("building", q.get("building_type")) for q in state["queues"]}
    kinds |= {("tech", t["id"]) for t in state["technologies"]}
    return {f"{kind}:{i}": refdata.tech(i) if kind == "tech" else refdata.obj(i)
            for kind, i in sorted((kind, i) for kind, i in kinds if i is not None)}


def render_html(state, t_ms, reference=None, baseline=None, comparison=None):
    cutoff = _inspect(state, t_ms)["t_ms"]
    version = state["algorithm"]["version"]
    payload = dict(
        version=version, production=[dict(r, counts=_count_rows(r)) for r in state["production"] if r["t_ms"] <= cutoff],
        comparisons={p["algorithm"]["version"]: [r for r in p["production"] if r["t_ms"] <= cutoff]
                     for p in (baseline, comparison) if p is not None},
        transitions=[r for r in state["transitions"] if r["t_ms"] <= cutoff],
        buildings=[b for b in state["buildings"] if b["ordered"]["t_ms"] <= cutoff], queues=state["queues"],
        orders=state["orders"], cancellations=state.get("cancellations", []), sync=state["sync"],
        reference=reference, players=state["players"], names=_names(state), groups=GROUPS, evidence=EVIDENCE,
        labels=TRANSITIONS, idle=game_state_v2.tc_idle(state) if version >= 2 else [],
        arrivals=state.get("age_arrivals", {}))
    data = escape(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    summary = escape(render_text(state, cutoff, reference, baseline, comparison))
    legend = "".join(f'<span><i class="{key}"></i>{label}</span>' for key, label in EVIDENCE.items())
    return f"""<!doctype html>
<html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estado de partida</title>
<style>
:root {{ color-scheme: light; background: #eff4f8; color: #182536; font: 16px/1.55 "Segoe UI", sans-serif;
  --rule:#b9c9d8; --observed:#095487; --reconstructed:#723494; --corroborated:#146555;
  --estimated:#8a4b0d; --unknown:#535f6d; }}
body {{max-width:1140px; margin:0 auto; padding:1.2rem clamp(1rem,4vw,3rem) 3rem;}}
header {{border-bottom:3px solid #203d58; padding-bottom:1rem;}}
h1,h2,h3 {{line-height:1.15; color:#203d58;}}
h1 {{font: bold clamp(2.25rem,6vw,4.2rem)/1.06 Georgia,serif; margin:.6rem 0;}}
h2 {{font-size:1.35rem; margin:0 0 .65rem;}} h3 {{font-size:1rem;}}
p {{max-width:72ch; margin:.6rem 0;}}
section {{border-top:1px solid var(--rule); padding:1.25rem 0;}}
.controls,.legend {{display:flex; flex-wrap:wrap; gap:.7rem 1.3rem; align-items:center; margin:1rem 0;}}
.controls label {{display:grid; gap:.2rem; font-weight:600;}}
.controls select,.controls input {{font:inherit; color:inherit; max-width:15rem;}}
:focus-visible {{outline:3px solid #095487; outline-offset:3px;}}
.legend span {{display:flex; align-items:center; gap:.45rem;}}
.legend i {{display:inline-block; width:1.5rem; border-top:3px solid currentColor;}}
.legend .reconstructed {{border-top-style:dashed; color:var(--reconstructed);}}
.legend .estimated {{border-top-style:dotted; color:var(--estimated);}}
.legend .corroborated {{border-top-style:double; color:var(--corroborated);}}
.legend .observed {{color:var(--observed);}} .legend .unknown {{border-top:1px dashed var(--unknown);}}
.charts {{display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr)); gap:.7rem 1.4rem;}}
figure {{margin:0; background:#fff; padding:.5rem .8rem .7rem; border-left:3px solid var(--rule);}}
figcaption {{font-weight:600;}} .series {{font-size:.8rem; display:flex; flex-wrap:wrap; gap:.2rem .8rem;}}
.scroll {{overflow:auto; max-height:34rem;}}
svg {{display:block; width:100%; height:auto; overflow:visible;}}
svg text {{font:12px "Segoe UI",sans-serif; fill:#182536;}}
.axis {{stroke:#8799aa; stroke-width:1;}}
.trace {{fill:none; stroke-width:2.2;}} .estimated {{color:var(--estimated);}} .unknown {{color:var(--unknown);}}
.observed {{color:var(--observed);}} .corroborated {{color:var(--corroborated);}}
.reconstructed {{color:var(--reconstructed);}}
svg .observed,svg .estimated,svg .corroborated,svg .reconstructed,svg .unknown {{stroke:currentColor;}}
svg .estimated {{stroke-dasharray:3 4;}} svg .corroborated {{stroke-dasharray:9 2 2 2;}}
svg .reconstructed {{stroke-dasharray:7 3;}} svg .unknown {{stroke-dasharray:1 5;}}
svg .baseline {{stroke-dasharray:12 6;}} svg .reference {{stroke:#243041; stroke-width:1;}}
svg .upper {{stroke-dasharray:6 2 1 2;}} svg .calibrated {{stroke-dasharray:1 2;}}
.empty {{stroke:#a6b9ca; stroke-width:1; stroke-dasharray:3 3;}}
pre {{white-space:pre-wrap; font:inherit; font-variant-numeric:tabular-nums;}}
table {{border-collapse:collapse; width:100%; background:white; font-size:.9rem;}}
th,td {{text-align:left; padding:.35rem .55rem; border-bottom:1px solid var(--rule);}}
th {{position:sticky; top:0; background:#dfeaf2;}}
</style>
<header><h1>Estado de partida</h1><p>{escape(NOTICE)}</p></header>
<form class="controls" onsubmit="return false">
<label>Reloj <input id="time" type="range" min="0" max="{int(cutoff)}" step="1" value="{int(cutoff)}">
<output for="time" id="clock">{_clock(cutoff)}</output></label>
<label>Jugador <select id="player"><option value="">Todos</option></select></label>
<label>Edificio <select id="building"><option value="">Todos</option></select></label>
<label>Unidad <select id="unit"><option value="">Todas</option></select></label>
</form>
<div class="legend" aria-label="Evidencia">{legend}</div>
<section><h2>Producción acumulada</h2><div id="intervals"></div><div id="production" class="charts"></div></section>
<section><h2>Colas por edificio</h2><p>La línea fina marca huecos nominales y el aspa marca una cancelación.
Las duraciones de producción suponen que la cola avanza sin bloqueo.</p>
<div class="scroll"><svg id="gantt" role="img" aria-label="Gantt de producción"></svg></div><div id="cancel"></div></section>
<section><h2>Construcción e investigación</h2>
<svg id="milestones" role="img" aria-label="Cronología de construcción e investigación"></svg>
<div class="scroll" id="timeline"></div></section>
<section><h2>Capacidad estimada y muestras SYNC</h2><div id="signals" class="charts"></div></section>
<section><h2>Idle TC experimental</h2><p><strong>No superó su validación</strong>: no lo uses como Idle TC.
TC-segundos por edad; se cuentan como ociosos los huecos nominales de al menos 2 s.
La tabla usa la ventana completa de cada TC.</p><div class="scroll" id="idle"></div></section>
<section><h2>Resumen y cobertura</h2><pre>{summary}</pre></section>
<template id="payload">{data}</template>
<script>{SCRIPT}</script>
</html>"""


SCRIPT = r"""
const get = id => document.getElementById(id);
const data = JSON.parse(get('payload').content.textContent);
const named = (kind, id) => data.names[kind + ':' + id] ?? (id == null ? '—' : '#' + id);
const clock = ms => Math.floor(ms / 60000) + ':' + String(Math.floor(ms / 1000) % 60).padStart(2, '0');
const glyph = {observed:'●', reconstructed:'◆', corroborated:'■', estimated:'△', unknown:'×'};
const shown = row => row?.value == null ? '—' : row.value;
const node = (tag, text, parent) => {
  const element = document.createElement(tag);
  if (text != null) element.textContent = String(text);
  parent?.append(element);
  return element;
};
const svg = (parent, tag, attributes, title) => {
  const element = document.createElementNS(get('gantt').namespaceURI, tag);
  for (const [k,v] of Object.entries(attributes)) element.setAttribute(k, v);
  if (title != null) {
    if (tag === 'text') element.textContent = title;
    else svg(element, 'title', {}).textContent = title;
  }
  parent.append(element);
  return element;
};
const line = (el, x1, y1, x2, y2, cls, title) => svg(el,'line',{x1,y1,x2,y2,class:cls},title);
const option = (id, value, label) => node('option', label, get(id)).value = value;
data.players.forEach(p => option('player', p, 'Jugador ' + p));
const buildingTypes = new Map(data.queues.map(q => [q.instance_id,q.building_type]));
for (const b of data.buildings) for (const id of b.instance_ids.value ?? []) buildingTypes.set(id,b.building_id);
for (const o of data.orders) for (const id of o.building_ids) if (!buildingTypes.has(id)) buildingTypes.set(id,o.building_type);
for (const [id,type] of [...buildingTypes].sort((a,b) => a[0]-b[0]))
  option('building', id, named('building', type) + ' #' + id);
for (const id of [...new Set(data.orders.filter(o => o.kind === 'unit' && o.id != null).map(o => o.id))].sort((a,b) => a-b))
  option('unit', id, named('unit',id));

function chart(host, title, series, time) {
  const figure = node('figure', null, host);
  node('figcaption', title, figure);
  const el = svg(figure,'svg',{viewBox:'0 0 520 155',role:'img','aria-label':title});
  const visible = series.map(s => ({...s, points:s.points.filter(([t]) => t <= time)}));
  const points = visible.flatMap(s => s.points.filter(([,v]) => v != null));
  if (!points.length) {
    svg(el,'text',{x:14,y:68},'Sin muestras en la selección');
    return;
  }
  let max = 1;
  for (const [,v] of points) max = Math.max(max,v);
  const x = t => 42 + 464 * t / Math.max(1,time);
  const y = v => 123 - v * 105 / max;
  for (const v of [0,max]) {
    line(el,42,y(v),506,y(v),'axis');
    svg(el,'text',{x:2,y:y(v)+4},String(Math.round(v*10)/10));
  }
  svg(el,'text',{x:42,y:145},'0:00');
  svg(el,'text',{x:506,y:145,'text-anchor':'end'},clock(time));
  const legend = node('div', null, figure);
  legend.className = 'series';
  for (const s of visible) {
    const label = node('span',(glyph[s.cls.split(' ')[0]] ?? '◇') + ' ' + s.label,legend);
    label.className = s.cls;
    let path = '', prev = null;
    for (const [t,v] of s.points) {
      if (v == null) {
        if (prev != null && s.step !== false) path += 'H' + x(t);
        prev = null;
        continue;
      }
      path += prev == null ? 'M' + x(t) + ',' + y(v) :
              s.step === false ? 'L' + x(t) + ',' + y(v) : 'H' + x(t) + 'V' + y(v);
      if (s.step === false || prev == null) svg(el,'circle',{cx:x(t),cy:y(v),r:1.65,class:s.cls,fill:'currentColor'});
      prev = v;
    }
    if (prev != null && s.step !== false) path += 'H' + x(time);
    svg(el,'path',{d:path,class:'trace ' + s.cls},s.label);
  }
}

function table(id, headers, rows) {
  const target = get(id);
  target.replaceChildren();
  if (!rows.length) { node('p','Sin datos en la selección.',target); return; }
  const t = node('table',null,target), head = node('tr',null,node('thead',null,t)), body = node('tbody',null,t);
  for (const name of headers) node('th',name,head);
  for (const values of rows) {
    const tr = node('tr',null,body);
    for (const v of values) node('td',v ?? '—',tr);
  }
}

function gantt(time, visible, building, unit) {
  const el = get('gantt');
  el.replaceChildren();
  const queues = data.queues.filter(q => visible(q.player ?? q.jobs[0]?.player) &&
    (!building || String(q.instance_id) === building) &&
    (!unit || q.jobs.some(j => j.kind === 'unit' && String(j.id) === unit && j.ordered_ms <= time)) &&
    (q.start_ms ?? q.jobs[0]?.ordered_ms ?? Infinity) <= time);
  const y = i => 32 + i * 29;
  const x = t => 224 + 774 * Math.min(t,time) / Math.max(1,time);
  el.setAttribute('viewBox','0 0 1010 ' + (queues.length ? y(queues.length) : 78));
  if (!queues.length) svg(el,'text',{x:8,y:38},'Sin colas en la selección');
  for (const [i,q] of queues.entries()) {
    const kind = q.building_type == null ? 'Edificio' : named('building',q.building_type);
    const center = y(i), label = kind + ' #' + q.instance_id;
    svg(el,'text',{x:8,y:center+4},label);
    line(el,224,center+11,998,center+11,'axis');
    for (const p of q.periods ?? []) {
      if (p.start_ms > time || !['empty_queue','unknown'].includes(p.kind)) continue;
      line(el,x(p.start_ms),center,x(p.end_ms),center,p.kind === 'unknown' ? 'unknown' : 'empty',
           p.kind === 'unknown' ? 'Cola desconocida' : 'Sin órdenes en cola según el modelo');
    }
    for (const job of q.jobs) {
      if (job.ordered_ms > time || (unit && (job.kind !== 'unit' || String(job.id) !== unit))) continue;
      const start = job.start_ms.value, info = named(job.kind,job.id) + ' · orden ' + clock(job.ordered_ms);
      if (start == null) {
        svg(el,'text',{x:x(job.ordered_ms),y:center+4,class:'unknown'},'×');
        continue;
      }
      if (start > time) continue;
      const end = job.end_ms ?? job.effective_finish_ms.value ?? time;
      const yJob = job.kind === 'tech' ? center - 5 : center;
      if (end >= start) line(el,x(start),yJob,x(end),yJob,'trace ' + job.evidence,info);
      if (job.effective_finish_ms.evidence === 'corroborated' && end <= time)
        svg(el,'rect',{x:x(end)-2,y:yJob-2,width:4,height:4,class:'corroborated',fill:'currentColor'},info);
      if (job.status === 'producer_deleted' && end <= time) svg(el,'text',{x:x(end),y:center+4,class:'reconstructed'},'×');
    }
    for (const c of data.cancellations) {
      if (c.building_instance_id !== q.instance_id || c.t_ms > time) continue;
      if (unit && (c.item.value?.kind !== 'unit' || String(c.item.value.id) !== unit)) continue;
      const xx = x(c.t_ms);
      line(el,xx-4,center-4,xx+4,center+4,'observed','Cancelación, hueco ' + c.slot);
      line(el,xx-4,center+4,xx+4,center-4,'observed');
    }
  }
}

function milestones(time, transitions, players) {
  const el = get('milestones');
  el.replaceChildren();
  const lanes = players.flatMap(p => [['building',p],['technology',p]]);
  const x = t => 224 + 774 * t / Math.max(1,time);
  el.setAttribute('viewBox','0 0 1010 ' + (40 + lanes.length * 29));
  for (const [index,[kind,p]] of lanes.entries()) {
    const y = 14 + index * 29;
    const label = 'J' + p + ' / ' + (kind === 'building' ? 'Construcción' : 'Investigación');
    svg(el,'text',{x:8,y:y+4},label);
    line(el,224,y,998,y,'axis');
    for (const row of transitions) {
      if (row.kind !== kind || row.player !== p) continue;
      const xx = x(row.t_ms), detail = named(kind === 'building' ? 'building' : 'tech',row.id);
      const evidence = row.evidence;
      const mark = row.state === 'cancelled' || row.state === 'delete_ordered' ? '×' : glyph[evidence];
      const yMark = row.state === 'ordered' ? y-3 : y+9;
      const point = svg(el,'text',{x:xx,y:yMark,'text-anchor':'middle',class:evidence},mark);
      svg(point,'title',{}).textContent = clock(row.t_ms) + ' / ' + detail + ' / ' + (data.labels[row.state] ?? row.state);
    }
  }
  const yLabel = 15 + lanes.length * 29;
  svg(el,'text',{x:224,y:yLabel},'0:00');
  svg(el,'text',{x:998,y:yLabel,'text-anchor':'end'},clock(time));
}

function update() {
  const time = Number(get('time').value), player = get('player').value;
  const building = get('building').value, unit = get('unit').value;
  const visible = p => !player || String(p) === player;
  get('clock').textContent = clock(time);
  const prod = get('production'), signals = get('signals');
  prod.replaceChildren();
  signals.replaceChildren();
  const intervals = [];
  const names = {...data.groups, units:'Unidades totales'};
  const horizon = time < 600000 ? '0-10' : time < 1200000 ? '10-20' : '20+';
  for (const p of data.players.filter(visible)) {
    const series = data.production.filter(r => r.player === p);
    const current = series.filter(r => r.t_ms <= time).at(-1);
    for (const [group,count] of Object.entries(current.counts)) {
      const {lower, upper, estimate} = count;
      const conflict = lower != null && upper != null && lower > upper;
      const outside = estimate != null && ((lower != null && estimate < lower) || (upper != null && estimate > upper));
      intervals.push([p,names[group], conflict ? `Cota ${lower} · máximo ${upper} (en conflicto)` :
        `[${lower ?? '—'} – ${upper ?? '—'}]`, conflict || outside ? 'Fuera del intervalo' : estimate,
        current.reliability ? horizon : '—', current.reliability?.unknown_orders,
        current.reliability?.unmatched_cancellations]);
      const definitions = [['lower','Cota no garantizada','reconstructed'],['upper','Máximo ordenado','estimated upper'],
                           ['estimate','Estimado v' + data.version,'estimated']];
      const rows = definitions.map(([key,label,cls]) => ({label,cls,points:series.map(r => [r.t_ms,r.counts[group][key]])}));
      for (const [version,previous] of Object.entries(data.comparisons)) {
        if (group in data.groups) rows.push({label:'Estimado v' + version,cls:'estimated baseline',
          points:previous.filter(r => r.player === p).map(r => [r.t_ms,r.groups[group].estimated.value])});
      }
      const truth = data.reference?.[p]?.[group];
      if (truth) rows.push({label:'Referencia',cls:'reference',points:[[0,0],...truth.map((t,i) => [t,i+1])]});
      chart(prod,'Jugador ' + p + ' / ' + names[group],rows,time);
    }
    for (const [key,label] of [['total_res','total_res (señal experimental)'],['obj_count','Conteo de objetos']]) {
      const points = data.sync.samples.filter(r => r.players[p]).map(r => [r.t_ms,r.players[p][key].value]);
      chart(signals,'Jugador ' + p + ' / ' + label,[{label:'SYNC',cls:'observed',points,step:false}],time);
    }
    chart(signals,'Jugador ' + p + ' / Capacidad',[{label:'Capacidad estimada',cls:'estimated',
       points:series.map(r => [r.t_ms,r.population_capacity?.value])}],time);
  }
  table('intervals',['Jugador','Recuento','Cota no garantizada – máximo ordenado','Estimación','Horizonte (min)',
                     'Órdenes sin estimación','Cancelaciones sin ítem'],intervals);
  gantt(time,visible,building,unit);
  table('cancel',['Reloj','Jugador','Edificio','Hueco','Ítem afectado','Estado'],
    data.cancellations.filter(c => c.t_ms <= time && visible(c.player) &&
      (!building || String(c.building_instance_id) === building) &&
      (!unit || (c.item.value?.kind === 'unit' && String(c.item.value.id) === unit))).map(c => [
       clock(c.t_ms), c.player, c.building_instance_id, c.slot,
       c.item.value ? glyph[c.item.evidence] + ' ' + named(c.item.value.kind,c.item.value.id) : '—',
       {matched:'Reconstruido',ambiguous_slot:'Hueco ambiguo',no_pending_item:'Sin ítem pendiente'}[c.status]
    ]));
  const researchBuildings = new Map(data.orders.filter(o => o.kind === 'tech').map(o => [o.seq,o.building_ids]));
  const sites = new Map(data.buildings.map(b => [b.seq,b]));
  const transitions = data.transitions.filter(r => r.t_ms <= time && visible(r.player) && (!building ||
    (r.kind === 'building' ? (r.instance_ids ?? sites.get(r.seq)?.instance_ids.value ?? []).some(i => String(i) === building)
     : (researchBuildings.get(r.seq) ?? []).some(i => String(i) === building))));
  milestones(time,transitions,data.players.filter(visible));
  table('timeline',['Reloj','Jugador','Construcción o investigación','Transición','Evidencia'],
    transitions.map(r => [
      clock(r.t_ms),r.player,named(r.kind === 'building' ? 'building' : 'tech',r.id),
      data.labels[r.state] ?? r.state,glyph[r.evidence] + ' ' + data.evidence[r.evidence]
    ]));
  // Sin mensajes de llegada de edad no hay forma de repartir el tiempo por edades.
  const reached = p => Object.keys(data.arrivals[p] ?? {}).length > 0;
  table('idle',['Jugador','Edad','Producción','Investigación','Cola vacía','Desconocido','Ocioso estimado'],
    data.idle.filter(r => visible(r.player) && (reached(r.player) || r.age === 'Dark Age')).map(r =>
      [r.player,reached(r.player) ? r.age : 'Toda la partida (sin llegadas de edad)',shown(r.production_s),shown(r.research_s),shown(r.empty_queue_s),shown(r.unknown_s),
       shown(r.idle_s)]));
}
for (const id of ['time','player','building','unit']) get(id).addEventListener('input',update);
update();
"""


def _civ_arg(value):
    number, mark, civ = value.partition("=")
    if not mark or not number.isdecimal() or int(number) <= 0 or not civ.strip():
        raise argparse.ArgumentTypeError("Usa un número de jugador y una civilización, por ejemplo 1=Franks.")
    return int(number), civ.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--until", type=_parse_clock)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--civ", type=_civ_arg, action="append", default=[])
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
        civs = dict(args.civ)
        if len(civs) != len(args.civ) or not civs.keys() <= {p["number"] for p in replay["players"]}:
            raise ValueError("Indica como máximo una civilización por jugador presente.")
        initial, sync = initial_objects.read(args.recording), sync_samples.read(args.recording)
        commands = queue_commands.read(args.recording)
        baseline = game_state.build(replay, catalog, initial, sync)
        comparison = game_state_v2.build(replay, catalog, initial, sync, commands=commands, civs=civs)
        state = game_state_v3.build(replay, catalog, initial, sync, commands=commands, civs=civs)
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
            report = dict(state, inspection=game_state_v3.state_at(state, cutoff), idle_tc=game_state_v2.tc_idle(state),
                          baseline=dict(algorithm=baseline["algorithm"], production=baseline["production"]),
                          comparison=dict(algorithm=comparison["algorithm"], production=comparison["production"]))
            if reference is not None:
                report["reference_unit_creation_ms"] = reference
            write_new(json_path, json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
        if html_path:
            write_new(html_path, render_html(state, cutoff, reference, baseline, comparison))
        print(render_text(state, cutoff, reference, baseline, comparison))
    except OSError:
        parser.exit(1, "No se pudo leer una entrada o crear la salida. Comprueba que la salida no exista.\n")
    except (ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
