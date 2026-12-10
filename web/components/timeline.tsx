"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { ageKeys, ageNames, clock, eventKinds, kindKeys, secondDifference, secondsText, type Age, type EventKind } from "../lib/match-events";
import { presentMetric } from "../lib/evidence";
import { PlayerKey, useMatch, type Participant } from "./match";
import { Detail, EventFilters, EventGlyph, EventIcon } from "./events";
import { Empty, EvidenceMark, Method } from "./metric";

const roman = ["I", "II", "III", "IV"];
const arrivalText = "Llegada a ";
const trackHeight = 136;
const left = 76;
const right = 74;

function AgeMark({ age, x, y }: { age: Age; x: number; y: number }) {
  return <g transform={`translate(${x} ${y})`}>
    <path d="M0-16 16-8V8L0 16-16 8V-8Z" className="age-mark" />
    <text className="age-roman" textAnchor="middle" y="4">{roman[ageKeys.indexOf(age)]}</text>
  </g>;
}

type Mark = {
  player: Participant; time: number; age: Age; kind: EventKind; title: string;
  evidence: Parameters<typeof EvidenceMark>[0]["evidence"]; arrival?: boolean; house?: boolean; delta?: string;
};

export function Timeline({ interactive = false }: { interactive?: boolean }) {
  const { match, players } = useMatch();
  const [age, setAge] = useState<Age | "">("");
  const [kind, setKind] = useState<EventKind | "">("");
  const [farms, setFarms] = useState(false);
  const host = useRef<HTMLDivElement>(null);
  const targets = useRef(new Map<number, SVGGElement>());
  const [width, setWidth] = useState(0);
  const [focus, setFocus] = useState(0);
  const [focusedMark, setFocusedMark] = useState<number | null>(null);
  const [hoveredMark, setHoveredMark] = useState<number | null>(null);
  const shown = hoveredMark ?? focusedMark;

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const marks = useMemo(() => {
    const duel = match.header.duel_confirmed && players.length === 2;
    const arrivals = match.age_ups.flatMap((row) => {
      const time = row.arrival_s.value;
      const player = players.find((p) => p.number === row.player);
      return player && typeof time === "number" && time >= 0 && presentMetric(row.arrival_s).available ? [{ row, player, time }] : [];
    });
    const items: Mark[] = arrivals.map(({ row, player, time }) => {
      const other = duel ? arrivals.find((item) => item.row.age === row.age && item.player.number !== player.number) : undefined;
      const delta = other ? secondDifference(time, other.time) : null;
      return { player, time, age: row.age, kind: "age", evidence: row.arrival_s.evidence, arrival: true,
        title: arrivalText + ageNames[row.age], delta: delta === null ? undefined : delta === 0 ? "A la vez" : `${secondsText(delta)} s ${time < other!.time ? "antes" : "después"}` };
    });
    if (match.timeline.length || arrivals.length) {
      for (const player of players) items.push({ player, time: 0, age: "Dark Age", kind: "age",
        evidence: "reconstructed", arrival: true, title: "Inicio en Oscura" });
    }
    for (const event of match.timeline) {
      const player = players.find((p) => p.number === event.player);
      if (!player || event.kind === "age" && event.what?.startsWith(arrivalText)) continue;
      if (!farms && event.kind === "build" && /farm|wall|granja|muro/i.test(event.what ?? "")) continue;
      items.push({ player, time: event.t_s, age: event.age, kind: event.kind,
        title: event.what ?? "Orden sin identificar", evidence: event.evidence, house: event.kind === "build" && event.what === "House" });
    }
    return items.filter((m) => (!age || age === m.age) && (!kind || kind === m.kind))
      .sort((a, b) => a.time - b.time || players.indexOf(a.player) - players.indexOf(b.player));
  }, [age, farms, kind, match, players]);

  const time = match.header.duration_s.value;
  const last = Math.max(1, typeof time === "number" && presentMetric(match.header.duration_s).available ? time : 0,
    match.timeline.at(-1)?.t_s ?? 0, ...match.age_ups.map((r) => typeof r.arrival_s.value === "number" && presentMetric(r.arrival_s).available ? r.arrival_s.value : 0));
  const x = (seconds: number) => left + seconds / last * Math.max(1, width - left - right);
  const step = [60, 120, 300, 600, 900, 1800, 3600].find((s) => last / s <= Math.max(2, width / 115))
    ?? Math.ceil(last / Math.max(2, width / 115) / 3600) * 3600;
  const ticks = Array.from({ length: Math.floor(last / step) + 1 }, (_, i) => i * step);
  const center = trackHeight + 32;
  const height = trackHeight * players.length + 64;

  function changeFilters(change: () => void) {
    change();
    setFocus(0);
    setFocusedMark(null);
    setHoveredMark(null);
  }

  function move(event: KeyboardEvent<SVGGElement>, index: number) {
    const lane = marks[index].player.number;
    const indexes = marks.flatMap((m, i) => m.player.number === lane ? [i] : []);
    const position = indexes.indexOf(index);
    const next = ({
      ArrowLeft: indexes[position - 1], ArrowRight: indexes[position + 1],
      Home: indexes[0], End: indexes.at(-1),
      ArrowUp: nearestInLane(-1), ArrowDown: nearestInLane(1),
    })[event.key];
    if (next === undefined) return;
    event.preventDefault();
    targets.current.get(next)?.focus();

    function nearestInLane(direction: number) {
      const player = players[players.findIndex((p) => p.number === lane) + direction];
      if (!player) return;
      let nearest: number | undefined;
      let distance = Infinity;
      marks.forEach((m, i) => {
        if (m.player.number !== player.number) return;
        const candidate = Math.abs(m.time - marks[index].time);
        if (candidate < distance) { distance = candidate; nearest = i; }
      });
      return nearest;
    }
  }

  const description = (m: Mark) => `${m.player.label} · ${clock(m.time)} · ${m.title}${m.delta ? ` · ${m.delta}` : ""}`;
  return <section className="timeline-panel">
    <div className="timeline-heading">
      <div><h2>La partida en el tiempo</h2>
        <p className="caption">Qué muestra · Llegadas a cada edad y órdenes registradas en un eje compartido.</p></div>
      {interactive && <EventFilters age={age} kind={kind} kinds={kindKeys}
        onAge={(value) => changeFilters(() => setAge(value))} onKind={(value) => changeFilters(() => setKind(value))}>
        <label><input type="checkbox" checked={farms} onChange={(e) => changeFilters(() => setFarms(e.target.checked))} /> Mostrar granjas y muros</label>
      </EventFilters>}
    </div>
    <div className="timeline-key" aria-label="Tipos de evento">
      {kindKeys.map((key) => <span key={key}><EventIcon kind={key} />{eventKinds[key].label}</span>)}
      <span><svg width="18" height="18" viewBox="-9 -9 18 18" aria-hidden="true"><EventGlyph kind="build" house /></svg>Casa</span>
    </div>
    {match.age_ups_status === "none_detected" && <Empty reason={match.age_ups_note ?? "No se detectaron llegadas a otras edades."} />}
    <div ref={host} className="timeline-canvas" style={{ minHeight: marks.length ? height : undefined }}>
      {!marks.length ? <Empty reason={age || kind ? "No hay eventos que coincidan con los filtros." : "No se registraron hitos ni órdenes para el timeline."} />
        : width > 0 && <svg className="timeline-svg" width={width} height={height} role="group" aria-label="Timeline en minutos. Usa las flechas para recorrer las marcas.">
          {players.map((p, lane) => {
            const base = lane === 0 ? 7 : lane * trackHeight + 50;
            const mirrored = lane > 0;
            const y = (offset: number) => base + (mirrored ? trackHeight - offset : offset);
            const playerMarks = marks.map((m, index) => ({ m, index })).filter(({ m }) => m.player.number === p.number);
            const agePositions: number[] = [];
            return <g key={p.number} aria-label={p.label}>
              <rect y={base} width={width} height={trackHeight} className="timeline-lane" />
              <rect y={base} width="4" height={trackHeight} fill={p.color} />
              <text x={16} y={y(21)} className="lane-label">{p.label}</text>
              {ticks.map((t) => <path key={t} d={`M${x(t)} ${base}v${trackHeight}`} className="timeline-gridline" />)}
              <path d={`M${left} ${y(113)}H${width - right}`} stroke={p.color} strokeOpacity=".65" />
              {playerMarks.map(({ m, index }) => {
                const cx = x(m.time);
                const band = kindKeys.indexOf(m.kind);
                const cy = y(m.arrival ? 44 : 91 + band * 6);
                let tier = 0;
                if (m.arrival) {
                  while (agePositions[tier] !== undefined && cx - agePositions[tier] < 86) tier++;
                  agePositions[tier] = cx;
                }
                const dy = y(tier % 2 === 0 ? 74 : 19);
                return <g key={index} className="timeline-target" data-evidence={m.evidence}
                  ref={(el) => { if (el) targets.current.set(index, el); else targets.current.delete(index); }}
                  tabIndex={focus === index ? 0 : -1} aria-label={description(m)}
                  onKeyDown={(event) => move(event, index)} onFocus={() => { setFocus(index); setFocusedMark(index); }}
                  onBlur={() => setFocusedMark(null)} onPointerEnter={() => setHoveredMark(index)} onPointerLeave={() => setHoveredMark(null)}>
                  {m.arrival ? <>
                    <path d={`M${cx} ${cy}V${y(121)}`} className="age-guide" />
                    <circle cx={cx} cy={cy} r="21" className="focus-ring" />
                    <AgeMark age={m.age} x={cx} y={cy} />
                    <text x={cx} y={dy} className="age-caption" textAnchor="middle">
                      {ageNames[m.age]} {clock(m.time)}
                      {m.delta && <tspan x={cx} dy={tier % 2 === 0 && !mirrored || tier % 2 !== 0 && mirrored ? 14 : -14} className="age-delta">{m.delta}</tspan>}
                    </text>
                  </> : <>
                    <circle cx={cx} cy={cy} r="8" className="focus-ring" />
                    <EventGlyph kind={m.kind} house={m.house} x={cx} y={cy} />
                  </>}
                </g>;
              })}
            </g>;
          })}
          <path d={`M${left} ${center}H${width - right}`} className="timeline-axis" />
          {ticks.map((t) => <g key={t} transform={`translate(${x(t)} ${center})`}>
            <path d="M0-3V4" className="timeline-axis" /><text y="16" textAnchor="middle" className="axis-label">{t / 60}</text>
          </g>)}
          <text x={width - right + 17} y={center + 16} className="axis-label">min</text>
        </svg>}
      {shown !== null && marks[shown] && width > 0 && <div role="tooltip" className="timeline-tooltip"
        style={{ left: Math.max(4, Math.min(x(marks[shown].time), width - 282)) }}>
        {description(marks[shown])}<br /><EvidenceMark evidence={marks[shown].evidence} />
        {marks[shown].evidence === "reconstructed" && " Reconstruido"}
        {marks[shown].evidence === "observed" && " Observado"}
      </div>}
    </div>
    <Detail label="Eventos en texto" initiallyOpen={interactive}>
      {marks.length ? <div className="event-columns timeline-events">
        {players.map((player) => {
          const events = marks.filter((mark) => mark.player.number === player.number);
          return <section className="event-column" key={player.number} style={{ borderTopColor: player.color }}>
            <h3><PlayerKey player={player} /></h3>
            {events.length ? <ol>{events.map((mark, i) =>
              <li key={i} data-evidence={mark.evidence}>
                <time>{clock(mark.time)}</time><EventIcon kind={mark.kind} />
                <div>{mark.title}{mark.delta && ` · ${mark.delta}`} <EvidenceMark evidence={mark.evidence} />
                  <small>{ageNames[mark.age]} · {eventKinds[mark.kind].label}</small></div>
              </li>)}</ol> : <Empty reason="Sin eventos para este participante con los filtros actuales." />}
          </section>;
        })}
      </div> : <Empty reason="No hay eventos para mostrar." />}
    </Detail>
    <Method><p>El eje usa minutos de partida. Las marcas I–IV indican llegadas a edad y las demás marcas representan órdenes o acciones. El inicio en Oscura es reconstruido. Si una orden incluye cantidades interpretadas, su trazo cambia.</p></Method>
  </section>;
}
