"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type FocusEvent, type MouseEvent } from "react";
import { createPortal } from "react-dom";
import type { components } from "../../lib/api-types";
import { en, eventNameMessage, evidenceMessage, formatTime, highlightedReviewWindow } from "../../lib/messages/en";
import { ageRoman, chipNames, chipWidth, groupTimelineEvents, summarizeOrders, timelineRows, timelineTicks, timeScale,
  type ReviewWindow, type TrackEvent, type TrackPlayer, type TrackRow } from "../../lib/review-timeline";
import { LocalIcon } from "../local-icon";
import { EvidenceTag, PlayerKey } from "./index";
import { KeyMomentsList, type LaneEvent } from "./lanes";

type Match = components["schemas"]["MatchAnalysis"];
type Layer = TrackRow["layer"];
const layers: Record<Layer, string> = { ages: "Ages", military: "Military", technologies: "Technologies" };
const initials = (name: string) => name.split(/[\s-]+/).slice(0, 2).map((word) => word[0]).join("");
const ageNumber = (name: string) => ageRoman[name as keyof typeof ageRoman];
const action: Record<TrackEvent["kind"], string> = {
  click: "Advance order", arrival: "Observed arrival", unit: "Unit order", tech: "Research order", end: "Game end",
};
const nameOf = (event: TrackEvent) => eventNameMessage(event.name);
const describe = (event: TrackEvent, player: string) => [
  formatTime(event.seconds), player, `${action[event.kind]} · ${nameOf(event)}`,
  event.quantity ? `Quantity ${event.quantity}` : event.kind === "unit" ? "Quantity unavailable" : null,
  evidenceMessage(event.evidence), event.detail,
].filter(Boolean).join(" · ");

// Margen entre el instante de la primera orden y el borde izquierdo de su ficha (igual que en el CSS).
const chipAnchor = 11;
const describeGroup = (events: TrackEvent[], player: string, row: string) => {
  const tech = events[0].kind === "tech";
  const items = summarizeOrders(events).map((item) => {
    const name = eventNameMessage(item.name);
    return tech ? name : `${name} ×${item.quantity ?? "?"} ordered`;
  });
  return [`${player} · ${events.length} orders`, events[0].kind === "unit" || tech ? items.join(", ") : row,
    `${formatTime(events[0].seconds)}–${formatTime(events.at(-1)!.seconds)}`,
    evidenceMessage(events[0].kind === "unit" ? "reconstructed" : events[0].evidence)].join(" · ");
};

type Group = { player: TrackPlayer; events: TrackEvent[] };
type Tooltip = { text: string; x: number; y: number };
type Props = {
  match: Match; players: readonly TrackPlayer[]; duration: number;
  windows: ReviewWindow[]; selection: ReviewWindow | null;
  selectWindow: (window: ReviewWindow) => void; seek: (seconds: number) => void;
  subscribe: (listener: (seconds: number) => void) => () => void;
};

export function ReviewTimeline({ match, players, duration, windows, selection, selectWindow, seek, subscribe }: Props) {
  const scroll = useRef<HTMLDivElement>(null);
  const rulerLabel = useRef<HTMLDivElement>(null);
  const cursor = useRef<HTMLDivElement>(null);
  const groupList = useRef<HTMLDivElement>(null);
  const groupTrigger = useRef<HTMLButtonElement>(null);
  const centered = useRef<ReviewWindow | null>(null);
  const pendingAnchor = useRef<{ seconds: number; offset: number }>(null);
  const [viewport, setViewport] = useState(600);
  const [zoom, setZoom] = useState(1);
  const [hidden, setHidden] = useState<Layer[]>([]);
  const [tooltip, setTooltip] = useState<Tooltip | null>(null);
  const [group, setGroup] = useState<Group | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<TrackEvent | null>(null);

  const tracks = useMemo(() => players.map((player) => ({
    player, rows: timelineRows(match, player.id),
  })), [match, players]);
  const textual = useMemo(() => tracks.map(({ player, rows }) => {
    const events: LaneEvent[] = rows[0].events.map((event) => ({
      seconds: event.seconds, label: `${event.name} ${event.kind}`,
      kind: event.kind === "arrival" ? "arrival" : "click", evidence: event.evidence, detail: event.detail,
    }));
    for (const row of rows) for (const unit of row.totals ?? []) {
      if (unit.unit) events.push({ seconds: unit.first_order_s, label: unit.unit, kind: "order", evidence: unit.evidence });
    }
    if (duration > 0 && match.completeness.state === "complete") {
      const resignation = match.timeline.find((event) => event.player === player.id && event.what === "Rendición");
      events.push({ seconds: resignation?.t_s ?? duration, label: resignation ? en.resigned : en.gameEnd,
        kind: "end", evidence: resignation?.evidence ?? match.header.duration_s.evidence });
    }
    return { player, events };
  }), [duration, match, tracks]);

  const end = Math.max(1, duration, ...windows.map((window) => window.end),
    ...tracks.flatMap(({ rows }) => rows.flatMap(({ events }) => events.map((event) => event.seconds))));
  const width = viewport * zoom;
  const scale = useMemo(() => timeScale(end, width), [end, width]);

  useLayoutEffect(() => {
    const view = scroll.current;
    const label = rulerLabel.current;
    if (!view || !label) return;
    const measure = () => setViewport(Math.max(1, view.clientWidth - label.offsetWidth));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(view);
    observer.observe(label);
    return () => observer.disconnect();
  }, []);

  useLayoutEffect(() => {
    const anchor = pendingAnchor.current;
    if (!anchor || !scroll.current) return;
    scroll.current.scrollLeft = zoom === 1 ? 0 : scale.position(anchor.seconds) - anchor.offset;
    pendingAnchor.current = null;
  }, [scale, zoom]);

  useLayoutEffect(() => {
    if (selection === centered.current) return;
    centered.current = selection;
    if (selection && scroll.current) {
      scroll.current.scrollLeft = zoom === 1 ? 0 : scale.position((selection.start + selection.end) / 2) - viewport / 2;
    }
  }, [scale, selection, viewport, zoom]);

  useEffect(() => subscribe((seconds) => {
    const node = cursor.current;
    if (!node) return;
    node.style.left = `${scale.position(seconds)}px`;
    // Al final de la partida el mapa aún no apunta a ningún momento.
    node.hidden = seconds >= end - 1;
    node.dataset.time = String(seconds);
  }), [end, scale, subscribe]);

  useEffect(() => {
    if (group) groupList.current?.focus({ preventScroll: true });
  }, [group]);

  const changeZoom = useCallback((factor: number, offset = viewport / 2) => {
    const next = Math.max(1, Math.min(16, zoom * factor));
    if (next === zoom) return;
    pendingAnchor.current = { seconds: scale.seconds((scroll.current?.scrollLeft ?? 0) + offset), offset };
    setTooltip(null);
    setGroup(null);
    setZoom(next);
  }, [scale, setGroup, viewport, zoom]);

  useEffect(() => {
    const view = scroll.current;
    if (!view) return;
    const wheel = (event: WheelEvent) => {
      if (!event.ctrlKey || event.deltaY === 0) return;
      event.preventDefault();
      const offset = event.clientX - view.getBoundingClientRect().left - (rulerLabel.current?.offsetWidth ?? 0);
      changeZoom(event.deltaY < 0 ? 2 : .5, Math.max(0, Math.min(viewport, offset)));
    };
    view.addEventListener("wheel", wheel, { passive: false });
    return () => view.removeEventListener("wheel", wheel);
  }, [changeZoom, viewport]);

  const showTip = (event: FocusEvent<HTMLButtonElement> | MouseEvent<HTMLButtonElement>, message: string) => {
    const rect = event.currentTarget.getBoundingClientRect();
    setTooltip({ text: message, x: rect.left + rect.width / 2, y: rect.bottom + 4 });
  };
  const activate = (event: TrackEvent) => {
    setSelectedEvent(event);
    seek(event.seconds);
  };

  const edges: number[] = [];
  const distinct = [...new Map([...windows].reverse().map((window) => [window.number, window])).values()];
  const markers = distinct.sort((a, b) => a.start - b.start).map((window) => {
    const x = scale.position(window.start);
    const size = Math.max(24, scale.position(window.end) - x);
    const free = edges.findIndex((edge) => x >= edge + 4);
    const lane = free === -1 ? edges.length : free;
    edges[lane] = x + size;
    return { window, x, size, lane };
  });

  const track = ({ player, rows }: typeof tracks[number], mirror: boolean) => {
    const visible = rows.filter((row) => !hidden.includes(row.layer));
    const arrivals = [...rows[0].events].filter((event) => event.kind === "arrival").sort((a, b) => a.seconds - b.seconds);
    const lead = (event: TrackEvent) => {
      if (event.kind !== "arrival" || tracks.length !== 2) return null;
      const other = tracks.find((entry) => entry.player.id !== player.id)?.rows[0].events
        .find((item) => item.kind === "arrival" && item.name === event.name);
      return other && other.seconds > event.seconds
        ? `${formatTime(other.seconds - event.seconds)} earlier` : null;
    };
    return <div className="review-track" key={player.id} data-player={player.name} style={{ "--track-player": player.color } as CSSProperties}>
      {!mirror && <div className="review-track-heading"><PlayerKey player={player} showCiv /></div>}
      {(mirror ? [...visible].reverse() : visible).map((row) => {
        const chips = row.layer !== "ages";
        const groups = chips
          ? groupTimelineEvents(row.events, scale.position, (events) => chipWidth(events) + 2, width + chipAnchor)
          : groupTimelineEvents(row.events, scale.position);
        return <div className="review-track-row" data-layer={row.layer} key={row.name}>
        <div className="review-track-label">
          {row.totals?.length === 1 && <LocalIcon category="units" name={row.totals[0].unit} size={18}
            fallback={<span className="track-initials">{initials(row.name)}</span>} />}
          <span>{row.name}</span>
          {row.totals?.length === 1 && <small title={evidenceMessage(row.totals[0].evidence)}>
            {row.totals[0].ordered_total}{row.totals[0].ordered_per_building !== row.totals[0].ordered_total &&
              ` or ${row.totals[0].ordered_per_building}`}
          </small>}
        </div>
        <div className="review-track-plot">
          {!hidden.includes("ages") && arrivals.map((arrival, index) => <div aria-hidden="true" className="review-age-band"
            data-age={ageNumber(arrival.name)} key={`${arrival.name}-${arrival.seconds}`}
            style={{ left: scale.position(arrival.seconds), right: arrivals[index + 1]
              ? width - scale.position(arrivals[index + 1].seconds) : 0 }} />)}
          {chips && row.events.map((event, index) => <i aria-hidden="true" className="review-order-tick"
            key={index} style={{ left: scale.position(event.seconds) }} />)}
          {groups.map(({ x, events }) => {
            const first = events[0];
            const multiple = events.length > 1;
            const message = multiple ? describeGroup(events, player.name, row.name)
              : [describe(first, player.name), lead(first)].filter(Boolean).join(" · ");
            return <button key={`${first.seconds}-${first.kind}-${first.name}`} type="button"
              className="review-mark" data-kind={multiple ? "group" : first.kind} data-chip={chips || undefined}
              data-military={events.some((event) => event.military) || undefined}
              data-edge={first.kind === "arrival" && !multiple && width - x < (lead(first) ? 190 : 80) ? "end" : undefined}
              style={{ left: x }}
              aria-label={message} aria-expanded={multiple ? group?.events[0] === first : undefined}
              aria-pressed={!multiple ? selectedEvent === first : undefined}
              aria-describedby={tooltip?.text === message ? "review-event-tooltip" : undefined}
              onMouseEnter={(event) => showTip(event, message)} onFocus={(event) => showTip(event, message)}
              onMouseLeave={() => setTooltip(null)} onBlur={() => setTooltip(null)}
              onClick={(event) => {
                setTooltip(null);
                if (multiple) {
                  groupTrigger.current = event.currentTarget;
                  setGroup({ player, events });
                } else { setGroup(null); activate(first); }
              }}>
              {chips ? <Chip events={events} /> : multiple ? events.length
                : <><Mark event={first} />{lead(first) && <span className="review-lead">{lead(first)}</span>}</>}
            </button>;
          })}
        </div>
      </div>;
      })}
      {mirror && <div className="review-track-heading"><PlayerKey player={player} showCiv /></div>}
    </div>;
  };

  return <div className="review-timeline" onKeyDown={(event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === "+" || event.key === "=") changeZoom(2);
    else if (event.key === "-" || event.key === "−") changeZoom(.5);
    else if (event.key === "0") changeZoom(0);
    else if (event.key === "Escape") { setTooltip(null); return; }
    else return;
    event.preventDefault();
  }}>
    <div className="review-tools">
      <div role="group" aria-label="Time zoom">
        <button type="button" className="button" aria-label="Zoom out" onClick={() => changeZoom(.5)} disabled={zoom === 1}>−</button>
        <button type="button" className="button" aria-label="Zoom in" onClick={() => changeZoom(2)} disabled={zoom === 16}>+</button>
        <button type="button" className="button" onClick={() => changeZoom(0)} aria-pressed={zoom === 1}>Fit</button>
        <span className="review-zoom-level" aria-live="polite">{zoom}×<span className="sr-only"> zoom</span></span>
      </div>
      <div role="group" aria-label="Timeline layers">
        {(Object.keys(layers) as Layer[]).map((layer) => <button key={layer} type="button" className="button" aria-pressed={!hidden.includes(layer)}
          onClick={() => {
            setGroup(null);
            setHidden(hidden.includes(layer) ? hidden.filter((item) => item !== layer) : [...hidden, layer]);
          }}>{layers[layer]}</button>)}
      </div>
    </div>
    <p role="status" className="lane-highlight-label">{selection && highlightedReviewWindow(selection.start, selection.end)}</p>
    <div className="review-timeline-scroll" ref={scroll} onScroll={() => setTooltip(null)}>
      <div className="review-tape" style={{ "--track-width": `${width}px` } as CSSProperties}>
        {tracks[0] && track(tracks[0], false)}
        <div className="review-track-row review-ruler">
          <div className="review-track-label" ref={rulerLabel}>Match time</div>
          <div className="review-track-plot">
            {timelineTicks(end, width).map((seconds) => <span key={seconds} style={{ left: scale.position(seconds) }}
              className="review-tick" data-edge={width - scale.position(seconds) < 48 ? "end" : undefined}>{formatTime(seconds)}</span>)}
          </div>
        </div>
        {markers.length > 0 && <div className="review-track-row review-marker-row">
          <div className="review-track-label">Review</div>
          <div className="review-track-plot" style={{ minHeight: edges.length * 24 + 4 }}>
            {markers.map(({ window, x, size, lane }) => <button className="review-mark review-number" type="button"
              key={window.number} style={{ left: x, width: size, top: lane * 24 + 2 }} data-evidence={window.evidence}
              aria-label={`Review window ${window.number} · ${highlightedReviewWindow(window.start, window.end)} · ${evidenceMessage(window.evidence)}`}
              aria-pressed={selection?.number === window.number} onClick={() => selectWindow(window)}>{window.number}</button>)}
          </div>
        </div>}
        {tracks.slice(1).map((entry) => track(entry, true))}
        <div className="review-track-overlay" aria-hidden="true">
          {selection && <div className="review-window" data-evidence={selection.evidence}
            style={{ left: scale.position(selection.start), width: Math.max(2, scale.position(selection.end) - scale.position(selection.start)) }} />}
          <div ref={cursor} className="review-map-cursor" hidden />
        </div>
      </div>
    </div>
    <p className="caption review-track-key">◇ Advance order · ◆ Observed arrival · ×n Units ordered, not produced (cancellations are not subtracted) · Small marks: each order · Stacked chip: several orders, select to list them · Double border: military research · │ Map time</p>
    <p className="caption">Age bands begin at observed arrivals. An advance order alone leaves the age band unchanged.</p>
    {!hidden.includes("military") && tracks.some(({ rows }) => rows.some((row) => row.totals)) &&
      <p className="caption review-totals">Unit row totals <EvidenceTag evidence="reconstructed" /></p>}
    {!hidden.includes("military") && tracks.map(({ player, rows }) => {
      const other = rows.find((row) => row.totals && row.totals.length > 1);
      return other && <details key={player.id} className="method">
        <summary>{player.name} · {other.name}</summary>
        <ul className="review-row-totals">{other.totals?.map((unit) => <li key={unit.unit}>
          {unit.unit ?? "Unknown unit"} · {unit.ordered_total}
          {unit.ordered_per_building !== unit.ordered_total && ` or ${unit.ordered_per_building}`}
        </li>)}</ul>
      </details>;
    })}
    {group && <div className="review-group" ref={groupList} tabIndex={-1} role="group" aria-label="Grouped events">
      <div className="review-tools"><strong>{group.player.name} · {group.events.length} orders</strong>
        <button type="button" className="button" onClick={() => {
          setGroup(null);
          groupTrigger.current?.focus({ preventScroll: true });
        }}>Close events</button></div>
      <ol>{group.events.map((event, index) => <li key={index}><button type="button" className="button"
        aria-pressed={selectedEvent === event} onClick={() => activate(event)}>
        {describe(event, group.player.name)}</button></li>)}</ol>
    </div>}
    <KeyMomentsList lanes={textual} highlight={selection} seek={seek} />
    {tooltip && createPortal(<div id="review-event-tooltip" role="tooltip" className="review-tooltip"
      style={{ "--tip-x": `${tooltip.x}px`, "--tip-y": `${tooltip.y}px` } as CSSProperties}>{tooltip.text}</div>, document.body)}
  </div>;
}

function Mark({ event }: { event: TrackEvent }) {
  if (event.kind === "click") return <>◇</>;
  return <>◆ <LocalIcon category="techs" name={event.name} size={16}
    fallback={<span className="review-age-roman">{ageNumber(event.name)}</span>} /> <time>{formatTime(event.seconds)}</time></>;
}

function Chip({ events }: { events: TrackEvent[] }) {
  const tech = events[0].kind === "tech";
  const items = summarizeOrders(events);
  const shown = items.slice(0, chipNames(events[0].kind));
  return <>
    {shown.map((item) => <span className="review-chip" key={item.name}>
      <LocalIcon category={tech ? "techs" : "units"} name={item.name} size={18}
        fallback={<span className="track-initials">{initials(item.name)}</span>} />
      {!tech && <span>×{item.quantity ?? "?"}</span>}
    </span>)}
    {items.length > shown.length && <span>+{items.length - shown.length}</span>}
  </>;
}
