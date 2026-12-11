import type { ReactNode } from "react";
import { resolvePair, type PlayerPair } from "../../lib/comparison-pair";
import { formatDifference, formatNumber, formatTime } from "../../lib/messages/en";
import type { Evidence } from "../metric";
import { EvidenceTag, PlayerKey, playerColor, type VisualPlayer } from "./index";

export type ChartPlayer = VisualPlayer & { id: number };

type Row = {
  id: string; label: ReactNode; evidence: Evidence;
  values: Readonly<Partial<Record<number, number | null>>>;
  format?: "count" | "time"; comparable?: boolean;
};

export function ComparisonTable({ players, rows, pair, duelConfirmed = false, label }: {
  players: readonly ChartPlayer[]; rows: readonly Row[]; pair?: PlayerPair | null;
  duelConfirmed?: boolean; label: string;
}) {
  const comparison = resolvePair(players, pair, duelConfirmed);
  const columns = comparison ?? players;
  return <div className="comparison-wrap">
    <table className="obsidian-comparison" aria-label={label}>
      <thead><tr><th scope="col">{label}</th>
        {columns.map((player) => <th scope="col" key={player.id}><PlayerKey player={player} /></th>)}
        {comparison && <th scope="col">{comparison.map((player) => player.name).join(" vs ")}</th>}
      </tr></thead>
      <tbody>{rows.map((row) => {
        const format = row.format === "time" ? formatTime : formatNumber;
        const value = (id: number) => row.evidence === "unknown" ? null : row.values[id];
        const a = comparison && value(comparison[0].id);
        const b = comparison && value(comparison[1].id);
        return <tr key={row.id}>
          <th scope="row">{row.label} <EvidenceTag evidence={row.evidence} /></th>
          {columns.map(({ id }) => <td key={id}>{value(id) == null ? "—" : format(value(id)!)}</td>)}
          {comparison && <td>{typeof a === "number" && typeof b === "number" && row.comparable !== false
            ? formatDifference(a - b, row.format) : "—"}</td>}
        </tr>;
      })}</tbody>
    </table>
  </div>;
}

export function PairedBars({ players, rows, evidence }: {
  players: readonly [ChartPlayer, ChartPlayer];
  rows: readonly Omit<Row, "evidence" | "format" | "comparable">[]; evidence: Evidence;
}) {
  const max = Math.max(1, ...rows.flatMap(({ values }) => players.map(({ id }) => values[id] ?? 0)));
  return <div className="paired-bars">
    <div className="chart-key">{players.map((player) => <PlayerKey key={player.id} player={player} />)}
      <EvidenceTag evidence={evidence} /></div>
    <dl>{rows.map((row) => <div className="paired-bar-category" key={row.id}>
      <dt>{row.label}</dt>
      <dd>{players.map((player) => {
        const value = evidence === "unknown" ? null : row.values[player.id];
        return <div className="paired-bar" key={player.id}>
          <div className="bar-track" aria-hidden="true">
            {value != null && <i style={{ backgroundColor: playerColor(player), width: `${100 * value / max}%` }} />}
          </div>
          <span><span className="sr-only">{player.name} </span>{value == null ? "—" : formatNumber(value)}</span>
        </div>;
      })}</dd>
    </div>)}</dl>
  </div>;
}
