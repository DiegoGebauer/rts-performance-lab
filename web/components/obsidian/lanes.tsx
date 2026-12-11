import { formatTime } from "../../lib/messages/en";
import { EvidenceTag, PlayerKey, playerColor } from "./index";
import type { ChartPlayer } from "./comparisons";
import type { Evidence } from "../metric";

const kinds = {
  arrival: { glyph: "◆", label: "Age reached" }, click: { glyph: "◇", label: "Age clicked" },
  order: { glyph: "○", label: "First order of a unit line" }, end: { glyph: "□", label: "Game end" },
};
export type LaneEvent = { seconds: number; label: string; kind: keyof typeof kinds; evidence: Evidence };
type Lane = { player: ChartPlayer; events: readonly LaneEvent[] };

export function Lanes({ lanes, duration }: { lanes: readonly Lane[]; duration: number }) {
  const start = 110;
  const width = 870;
  const end = Math.max(1, duration, ...lanes.flatMap(({ events }) => events.map(({ seconds }) => seconds)));
  const position = (seconds: number) => start + Math.max(0, seconds) / end * width;
  const step = Math.max(60, Math.ceil(end / 6 / 60) * 60);
  const ticks = Array.from({ length: Math.floor(end / step) + 1 }, (_, i) => i * step);
  const height = 76 * lanes.length + 45;

  return <div className="obsidian-lanes">
    <svg className="lanes-diagram" viewBox={`0 0 1000 ${height}`} aria-hidden="true">
      {ticks.map((seconds) => <g key={seconds}>
        <line x1={position(seconds)} x2={position(seconds)} y1="10" y2={height - 24} stroke="var(--rule)" />
        <text x={position(seconds)} y={height - 8} textAnchor="middle" fill="var(--muted)">{formatTime(seconds)}</text>
      </g>)}
      {lanes.map(({ player, events }, index) => {
        const y = 64 + index * 76;
        const slots = [-Infinity, -Infinity, -Infinity];
        return <g key={player.id}>
          <text x="0" y={y + 4} fill="var(--ink)">{player.name.length > 17 ? player.name.slice(0, 16) + "…" : player.name}</text>
          <line x1={start} x2={start + width} y1={y} y2={y} stroke={playerColor(player)} opacity=".7" />
          {[...events].sort((a, b) => a.seconds - b.seconds).map((event, i) => {
            const x = position(event.seconds);
            const slot = slots.findIndex((previous) => x - previous > 142);
            if (slot !== -1) slots[slot] = x;
            return <g key={i}>
              <title>{`${event.label} ${formatTime(event.seconds)}`}</title>
              <text x={x} y={y + 5} textAnchor="middle" fontSize="18" fill={playerColor(player)}>{kinds[event.kind].glyph}</text>
              {slot !== -1 && <text x={x} y={y - 16 - 15 * slot} textAnchor={x > 870 ? "end" : "start"}
                fill="var(--ink)">{event.label} {formatTime(event.seconds)}</text>}
            </g>;
          })}
        </g>;
      })}
    </svg>
    <ul className="lanes-key">{Object.values(kinds).map(({ glyph, label }) =>
      <li key={label}><span aria-hidden="true">{glyph}</span> {label}</li>)}</ul>
    <details className="method lanes-description"><summary>Key moments by participant</summary>
      <LaneList lanes={lanes} />
    </details>
    <div className="lanes-mobile"><LaneList lanes={lanes} /></div>
  </div>;
}

function LaneList({ lanes }: { lanes: readonly Lane[] }) {
  return lanes.map(({ player, events }) => <div className="lane-list" key={player.id}>
    <h3><PlayerKey player={player} /></h3>
    <ol>{[...events].sort((a, b) => a.seconds - b.seconds).map((event, index) => <li key={index}>
      <time>{formatTime(event.seconds)}</time><span aria-hidden="true">{kinds[event.kind].glyph}</span>
      <span>{event.label}<span className="sr-only"> ({kinds[event.kind].label})</span> <EvidenceTag evidence={event.evidence} /></span>
    </li>)}</ol>
  </div>);
}
