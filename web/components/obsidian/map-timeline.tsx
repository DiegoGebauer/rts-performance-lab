"use client";

import { useMemo, useRef, useState, useEffect } from "react";
import type { components } from "../../lib/api-types";
import { clusterMoments, spreadMarks, timelineRows, type TacticalMoment } from "../../lib/map";
import { formatTime, mapText as t } from "../../lib/messages/en";

type Tactical = components["schemas"]["TacticalData"];

export function MapTimeline({ data, instant, duration, name, select, selected, windowsVisible, hiddenPlayers }: {
  data: Tactical | null; instant: number; duration: number; name: (id: number) => string;
  select: (moment: TacticalMoment) => void; selected: string | null; windowsVisible: boolean; hiddenPlayers: ReadonlySet<number>;
}) {
  const all = useMemo(() => timelineRows(data, hiddenPlayers).filter(({ kind }) => kind !== "window" || windowsVisible), [data, hiddenPlayers, windowsVisible]);
  const track = useRef<HTMLDivElement>(null);
  const [buckets, setBuckets] = useState(160);
  const [trackWidth, setTrackWidth] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [filter, setFilter] = useState("all");
  const [limit, setLimit] = useState(50);
  useEffect(() => {
    if (!track.current) return;
    const observer = new ResizeObserver(([entry]) => {
      setTrackWidth(entry.contentRect.width);
      setBuckets(Math.max(1, Math.floor(entry.contentRect.width / 14)));
    });
    observer.observe(track.current);
    return () => observer.disconnect();
  }, []);
  const clusters = useMemo(() => clusterMoments(all, duration, buckets), [all, duration, buckets]);
  const reviews = all.flatMap((row) => row.kind === "review" ? [row] : []);
  const reviewPositions = useMemo(() => spreadMarks(reviews.map((row) => row.row.t_ms), duration, trackWidth, 29), [reviews, duration, trackWidth]);
  const key = (moment: TacticalMoment) => `${moment.kind}/${moment.row.id}`;
  const range = (moment: TacticalMoment) => moment.kind === "review" ? [moment.row.from_ms, moment.row.to_ms] : [moment.row.start_ms, moment.row.end_ms];
  const label = (moment: TacticalMoment) => {
    const [start, end] = range(moment);
    const kind = moment.kind === "review" ? t.tacticalText.reviewMoment(moment.row.rank)
      : moment.kind === "contact" ? t.tacticalText.contactTitle : t.tacticalText.windowTitle(t.tacticalText.windowType[moment.row.type]);
    const player = moment.kind === "review" ? moment.row.players.map(name).join(" · ") : name(moment.row.player);
    return `${formatTime(start / 1000)}–${formatTime(end / 1000)} · ${kind} · ${player}`;
  };
  const visible = filter === "all" ? all : all.filter((row) => row.kind === filter);
  return <section className="map-timeline" aria-label={t.tacticalText.timeline} onKeyDown={(event) => { if (event.key === "Escape") setOpen(null); }}>
    <h3>{t.tacticalText.timeline}</h3>
    <div className="map-timeline-axis" aria-hidden="true">{[0, .25, .5, .75, 1].map((part) => <span key={part} style={{ left: `${part * 100}%` }}>{formatTime(duration * part / 1000)}</span>)}</div>
    {(["review", "contact", "window"] as const).map((kind) => {
      const rows = all.filter((moment) => moment.kind === kind);
      if (!rows.length && kind !== "review") return null;
      return <div className="map-timeline-row" key={kind}>
        <strong>{kind === "review" ? t.tacticalText.review : kind === "contact" ? t.tacticalText.contact : t.tacticalText.hypotheses}</strong>
        <div className="map-timeline-track" ref={kind === "review" ? track : undefined} aria-label={kind === "review" ? t.tacticalText.review : kind === "contact" ? t.tacticalText.contact : t.tacticalText.hypotheses}>
          <span className="map-timeline-cursor" style={{ left: `${Math.min(100, Math.max(0, instant / Math.max(1, duration) * 100))}%` }} />
          {kind === "review" && reviewPositions.map((position, index) => {
            const moment = reviews[index];
            if (!moment) return null;
            const realPosition = duration > 0 ? moment.row.t_ms / duration * trackWidth : 0;
            return <span className="map-review-mark" key={key(moment)} style={{ left: `${position}px` }}>
              {Math.abs(position - realPosition) > 1 && <span className="map-review-leader" style={{ width: `${Math.abs(position - realPosition)}px`, left: `${realPosition - position + 14.4}px` }} aria-hidden="true" />}
              <button type="button" className="map-timeline-mark map-review" aria-pressed={selected === key(moment)} aria-label={t.tacticalText.reviewMoment(moment.row.rank)} onClick={() => select(moment)}>{`R${moment.row.rank}`}</button>
            </span>;
          })}
          {clusters.filter((cluster) => cluster.moments[0].kind === kind && kind !== "review").map((cluster) => {
            const id = cluster.moments.map(key).join(",");
            const left = `${Math.min(100, Math.max(0, cluster.time / Math.max(1, duration) * 100))}%`;
            if (cluster.moments.length > 1) return <span className="map-timeline-cluster" key={id} style={{ left }}>
              <button type="button" className={`map-timeline-mark map-${kind}`} aria-label={t.tacticalText.clusterLabel(cluster.moments.length)} aria-expanded={open === id}
                onClick={() => setOpen(open === id ? null : id)}>{cluster.moments.length}</button>
              {open === id && <div className="map-timeline-popover" role="group" aria-label={t.tacticalText.clusterMembers}>
                {cluster.moments.map((moment) => <button type="button" key={key(moment)} onClick={() => { select(moment); setOpen(null); }}>{label(moment)}</button>)}
              </div>}
            </span>;
            const moment = cluster.moments[0];
            return <button type="button" className={`map-timeline-mark map-${kind}`} key={id} aria-pressed={selected === key(moment)} aria-label={label(moment)} style={{ left }} onClick={() => select(moment)}>•</button>;
          })}
        </div>
      </div>;
    })}
    <details className="method map-moments-list"><summary>{t.tacticalText.momentsCount(all.length)}</summary>
      <label>{t.tacticalText.filter}<select value={filter} onChange={(event) => { setFilter(event.currentTarget.value); setLimit(50); }}>
        <option value="all">{t.tacticalText.allTypes}</option><option value="review">{t.tacticalText.review}</option><option value="contact">{t.tacticalText.contact}</option><option value="window">{t.tacticalText.hypotheses}</option>
      </select></label>
      <ul>{visible.slice(0, limit).map((moment) => <li key={key(moment)}><button type="button" className="map-timeline-mark" aria-pressed={selected === key(moment)} onClick={() => select(moment)}>{label(moment)}</button></li>)}</ul>
      {visible.length > limit && <button type="button" className="button" onClick={() => setLimit(limit + 50)}>{t.tacticalText.showMore}</button>}
    </details>
  </section>;
}
