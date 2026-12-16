import type { ReactNode } from "react";
import { resolvePair, type PlayerPair } from "../../lib/comparison-pair";
import { eventNameMessage, formatDifference, formatNumber, formatTime, versusMessage } from "../../lib/messages/en";
import type { Evidence } from "../metric";
import { EvidenceTag, PlayerKey, playerColor, type VisualPlayer } from "./index";

export type ChartPlayer = VisualPlayer & { id: number };

export type ComparisonRow = {
  id: string; label: ReactNode; evidence: Evidence;
  values: Readonly<Partial<Record<number, number | string | null>>>;
  annotations?: Readonly<Partial<Record<number, string>>>;
  format?: "count" | "time" | "duration"; comparable?: boolean; differenceLabel?: string;
};

export function ComparisonTable({ players, rows, pair, duelConfirmed = false, label }: {
  players: readonly ChartPlayer[]; rows: readonly ComparisonRow[]; pair?: PlayerPair | null;
  duelConfirmed?: boolean; label: string;
}) {
  const comparison = resolvePair(players, pair, duelConfirmed);
  const columns = comparison ?? players;
  const common = rows.every((row) => row.evidence === rows[0]?.evidence) ? rows[0]?.evidence : undefined;
  return <div className="comparison-wrap">
    <table className="obsidian-comparison" aria-label={label}>
      <thead><tr><th scope="col">{label} {common && <EvidenceTag evidence={common} />}</th>
        {columns.map((player) => <th scope="col" key={player.id}><PlayerKey player={player} /></th>)}
        {comparison && <th scope="col">{versusMessage(comparison[0].name, comparison[1].name)}</th>}
      </tr></thead>
      <tbody>{rows.map((row) => {
        const format = row.format === "time" || row.format === "duration" ? formatTime : formatNumber;
        const value = (id: number) => row.evidence === "unknown" ? null : row.values[id];
        const a = comparison && value(comparison[0].id);
        const b = comparison && value(comparison[1].id);
        return <tr key={row.id}>
          <th scope="row">{row.label} <span className={common ? "sr-only" : undefined}>
            <EvidenceTag evidence={row.evidence} />
          </span></th>
          {columns.map(({ id }) => {
            const current = value(id);
            return <td key={id}>{typeof current === "number" ? format(current)
              : typeof current === "string" ? eventNameMessage(current) : "—"}
              {row.annotations?.[id] && <small className="comparison-note">{row.annotations[id]}</small>}
            </td>;
          })}
          {comparison && <td>{typeof a === "number" && typeof b === "number" && row.comparable !== false
            ? row.differenceLabel ? `${formatDifference(a - b, row.format)} ${row.differenceLabel}`
              : formatDifference(a - b, row.format) : "—"}</td>}
        </tr>;
      })}</tbody>
    </table>
  </div>;
}

export function PairedBars({ players, rows, evidence }: {
  players: readonly [ChartPlayer, ChartPlayer];
  rows: readonly { id: string; label: ReactNode; values: Readonly<Partial<Record<number, number | null>>> }[];
  evidence: Evidence;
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
