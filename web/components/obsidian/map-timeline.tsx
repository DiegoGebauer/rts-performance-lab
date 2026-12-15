"use client";

import type { components } from "../../lib/api-types";
import { timelineRows, type TacticalMoment } from "../../lib/map";
import { formatTime, mapText as t } from "../../lib/messages/en";

type Tactical = components["schemas"]["TacticalData"];

export function MapTimeline({ data, instant, duration, name, select, selected, windowsVisible, hiddenPlayers }: {
  data: Tactical | null; instant: number; duration: number; name: (id: number) => string;
  select: (moment: TacticalMoment) => void; selected: string | null; windowsVisible: boolean; hiddenPlayers: ReadonlySet<number>;
}) {
  const all = timelineRows(data, hiddenPlayers).filter(({ kind }) => kind !== "window" || windowsVisible);
  const key = (moment: TacticalMoment) => `${moment.kind}/${moment.row.id}`;
  const range = (moment: TacticalMoment) => moment.kind === "review"
    ? [moment.row.from_ms, moment.row.to_ms] : [moment.row.start_ms, moment.row.end_ms];
  const label = (moment: TacticalMoment) => {
    const [start, end] = range(moment);
    const kind = moment.kind === "review" ? t.tacticalText.reviewMoment(moment.row.rank)
      : moment.kind === "contact" ? t.tacticalText.contactTitle : t.tacticalText.windowTitle(t.tacticalText.windowType[moment.row.type]);
    const player = moment.kind === "review" ? moment.row.players.map(name).join(" · ") : name(moment.row.player);
    return `${formatTime(start / 1000)}–${formatTime(end / 1000)} · ${kind} · ${player}`;
  };
  const button = (moment: TacticalMoment, track = true, lane = 0) => <button type="button" className={`map-timeline-mark map-${moment.kind}`}
    key={key(moment)} aria-pressed={selected === key(moment)} aria-label={label(moment)}
    style={track ? { left: `${Math.min(100, Math.max(0, ((moment.kind === "review" ? moment.row.t_ms : range(moment)[0]) / Math.max(1, duration)) * 100))}%`, top: `${lane * 1.65}rem`,
      width: moment.kind === "review" ? undefined : `${Math.max(1, ((range(moment)[1] - range(moment)[0]) / Math.max(1, duration)) * 100)}%` } : undefined}
    onClick={() => select(moment)}>{moment.kind === "review" ? moment.row.rank : "●"}</button>;
  return <section className="map-timeline" aria-label={t.tacticalText.timeline}>
    <h3>{t.tacticalText.timeline}</h3>
    {(["review", "contact", "window"] as const).map((kind) => {
      const rows = all.filter((moment) => moment.kind === kind);
      if (!rows.length) return null;
      return <div className="map-timeline-row" key={kind}>
        <strong>{kind === "review" ? t.tacticalText.review : kind === "contact" ? t.tacticalText.contact : t.tacticalText.hypotheses}</strong>
        <div className="map-timeline-track" style={{ height: `${Math.max(1, rows.length) * 1.65 + .4}rem` }}
          aria-label={kind === "review" ? t.tacticalText.review : kind === "contact" ? t.tacticalText.contact : t.tacticalText.hypotheses}>
          <span className="map-timeline-cursor" style={{ left: `${Math.min(100, Math.max(0, instant / Math.max(1, duration) * 100))}%` }} />
          {rows.map((moment, index) => button(moment, true, index))}
        </div>
      </div>;
    })}
    <details className="method map-moments-list"><summary>{t.tacticalText.momentsCount(all.length)}</summary>
      <ul>{all.map((moment) => <li key={key(moment)}>{button(moment, false)}</li>)}</ul>
    </details>
  </section>;
}
