"use client";

import { useMemo, type ReactNode } from "react";
import type { components } from "../../lib/api-types";
import { en, eventNameMessage, formatNumber, formatTime, playerMessage } from "../../lib/messages/en";
import { resolvePair } from "../../lib/comparison-pair";
import { playerCiv, useMatch } from "../match";
import { EvidenceTag } from "./index";
import type { Evidence } from "../metric";

export type Schema = components["schemas"];
export const ageKeys = ["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"] as const;
export const missing = "—";
export const metricValue = (metric?: Schema["Metric"]) =>
  metric?.evidence !== "unknown" ? metric?.value ?? null : null;
export const numeric = (metric?: Schema["Metric"]) => {
  const value = metricValue(metric);
  return typeof value === "number" ? value : null;
};
export const totalResources = ({ food, wood, gold, stone }: Schema["Resources"]) => food + wood + gold + stone;
export const idleVersion = (rows: Schema["IdleTC"][]) => Math.max(1, ...rows.map((row) => row.algorithm_version ?? 1));
export const currentIdle = (rows: Schema["IdleTC"][]) =>
  rows.filter((row) => (row.algorithm_version ?? 1) === idleVersion(rows));

export function useReviewData() {
  const { id, match, players, pair } = useMatch();
  const duel = match.header.duel_confirmed && players.length === 2;
  const me = match.identity.me;
  const all = useMemo(() => players.map((player) => ({
    id: player.number, civ: playerCiv(player), color: player.color,
    name: player.number === me ? en.you : duel && me !== null
      ? en.opponent : player.displayName,
  })), [duel, me, players]);
  const selectedPair = useMemo(() => resolvePair(all, duel ? null : pair, duel), [all, duel, pair]);
  const visible = selectedPair ?? all;
  const name = (id: number) => all.find((player) => player.id === id)?.name ?? playerMessage(id);
  const context = { playerName: name };
  return { id, match, all, visible, pair, duel, selectedPair, name, context };
}

export function Datum({ value, evidence, time = false }: {
  value: string | number | null | undefined; evidence: Evidence; time?: boolean;
}) {
  return <span className="datum">
    {value == null || evidence === "unknown" ? missing : typeof value === "number"
      ? time ? formatTime(value) : formatNumber(value) : eventNameMessage(value)}
    {" "}<EvidenceTag evidence={value == null ? "unknown" : evidence} />
  </span>;
}

export function MetricValue({ metric, time }: { metric?: Schema["Metric"]; time?: boolean }) {
  const value = metricValue(metric);
  return <Datum value={typeof value === "boolean" ? (value ? en.yes : en.no) : value}
    evidence={metric?.evidence ?? "unknown"} time={time} />;
}

export function DetailPanel({ title, children, wide = false }: { title: ReactNode; children: ReactNode; wide?: boolean }) {
  return <details className={`obsidian-panel obsidian-detail${wide ? "" : " review-secondary"}`}><summary>{title}</summary>
    <div className="detail-body">{children}</div>
  </details>;
}

export function DataTable({ label, headings, rows }: {
  label: string; headings: ReactNode[]; rows: ReactNode[][];
}) {
  if (!rows.length) return <p className="empty">{en.empty}</p>;
  return <div className="comparison-wrap"><table className="detail-table" aria-label={label}>
    <thead><tr>{headings.map((heading, index) => <th scope="col" key={index}>{heading}</th>)}</tr></thead>
    <tbody>{rows.map(([first, ...cells], index) => <tr key={index}><th scope="row">{first}</th>
      {cells.map((cell, position) => <td key={position}>{cell ?? missing}</td>)}</tr>)}</tbody>
  </table></div>;
}
