"use client";

import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
  useActiveTooltipCoordinate, usePlotArea, useXAxisScale, useYAxisScale } from "recharts";
import { en, formatNumber, formatTime } from "../../lib/messages/en";
import type { Evidence } from "../metric";
import { Panel, PlayerKey, playerColor } from "./index";
import type { ChartPlayer } from "./comparisons";

type Point = { seconds: number; value: number | null };
export type ChartMetric = {
  id: string; label: string; evidence: Evidence; allowDecimals?: boolean;
  samples: Readonly<Partial<Record<number, readonly Point[]>>>;
};

function Crosshair() {
  const point = useActiveTooltipCoordinate();
  const plot = usePlotArea();
  if (!point || !plot || point.y < plot.y || point.y > plot.y + plot.height) return null;
  return <line x1={plot.x} x2={plot.x + plot.width} y1={point.y} y2={point.y}
    stroke="var(--muted)" strokeDasharray="3 3" pointerEvents="none" />;
}

function EndLabels({ points }: { points: { name: string; seconds: number; value: number }[] }) {
  const xScale = useXAxisScale();
  const yScale = useYAxisScale();
  const plot = usePlotArea();
  if (!xScale || !yScale || !plot) return null;
  const labels = points.flatMap(({ name, seconds, value }) => {
    const x = xScale(seconds);
    const y = yScale(value);
    return x === undefined || y === undefined ? [] : [{ name, x, y }];
  }).sort((a, b) => a.y - b.y);
  let previousY = plot.y - 14;
  const positions = [];
  for (const [index, { name, x, y }] of labels.entries()) {
    const maxY = plot.y + plot.height - (labels.length - index - 1) * 14;
    const labelY = Math.min(maxY, Math.max(previousY + 14, y));
    previousY = labelY;
    positions.push({ name, x, y, labelY });
  }
  const labelX = plot.x + plot.width + 6;
  return <g>
    {positions.map(({ name, x, y, labelY }, index) => <g key={index} pointerEvents="none">
      {(Math.abs(y - labelY) > 2 || x < labelX - 8) && <line x1={x} y1={y} x2={labelX - 2} y2={labelY}
        stroke="var(--muted)" strokeDasharray="2 2" />}
      <text x={labelX} y={labelY} dy=".35em" fill="var(--ink)" fontSize={12}>
        {name.length > 14 ? name.slice(0, 13) + "…" : name}
      </text>
    </g>)}
  </g>;
}

export function MetricChart({ title = en.overTime, players, metrics, duration, note }: {
  title?: string; players: readonly ChartPlayer[]; metrics: readonly ChartMetric[]; duration?: number | null; note?: string;
}) {
  const [selected, setSelected] = useState(metrics[0]?.id);
  const metric = metrics.find(({ id }) => id === selected) ?? metrics[0];
  if (!metric) return null;
  const series = players.map((player) => {
    const points = metric.evidence === "unknown" ? [] : [...(metric.samples[player.id] ?? [])];
    const samples = points.sort((a, b) => a.seconds - b.seconds);
    const last = samples.findLastIndex(({ value }) => value !== null);
    return { player, samples, last };
  });
  const end = Math.max(1, duration ?? 0, ...series.map(({ samples }) => samples.at(-1)?.seconds ?? 0));
  const plotted = series.filter(({ last }) => last >= 0);
  const rightMargin = Math.max(54, Math.min(106, 14 + Math.max(0, ...plotted.map(({ player }) => player.name.length)) * 7));
  const endpoints = plotted.map(({ player, samples, last }) => ({
    name: player.name, seconds: samples[last].seconds, value: samples[last].value!,
  }));

  return <Panel title={title} evidence={metric.evidence} actions={<div className="metric-picker" role="group" aria-label={en.metric}>
    {metrics.map(({ id, label }) => <button key={id} type="button" aria-pressed={id === metric.id}
      onClick={() => setSelected(id)}>{label}</button>)}
  </div>}>
    {note && <p className="caption">{note}</p>}
    {plotted.length > 1 && <div className="chart-key">{plotted.map(({ player }) => <PlayerKey key={player.id} player={player} />)}</div>}
    {plotted.length > 0 ? <div className="metric-chart" aria-hidden="true" data-metric={metric.id}>
      <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 320, height: 224 }}>
        <LineChart margin={{ top: 12, right: rightMargin, bottom: 8, left: 0 }} accessibilityLayer={false}>
          <CartesianGrid stroke="var(--rule)" vertical={false} />
          <XAxis type="number" dataKey="seconds" domain={[0, end]} tickFormatter={formatTime}
            tickLine={false} minTickGap={26} stroke="var(--muted)" fontSize={12} />
          <YAxis width={54} tickLine={false} axisLine={false} tickFormatter={formatNumber}
            allowDecimals={metric.allowDecimals ?? true} stroke="var(--muted)" fontSize={12} />
          <Crosshair />
          <Tooltip isAnimationActive={false} labelFormatter={(value) => formatTime(Number(value))}
            cursor={{ stroke: "var(--muted)", strokeDasharray: "3 3" }}
            contentStyle={{ background: "var(--surface)", borderColor: "var(--muted)" }}
            itemStyle={{ color: "var(--ink)" }} labelStyle={{ color: "var(--ink)" }}
            formatter={(value, name) => [typeof value === "number" ? formatNumber(value) : "—", name]} />
          {plotted.map(({ player, samples, last }) => <Line key={player.id} name={player.name}
            data={samples} dataKey="value" type="stepAfter" stroke={playerColor(player)} strokeWidth={2}
            dot={last === 0} isAnimationActive={false} />)}
          <EndLabels points={endpoints} />
        </LineChart>
      </ResponsiveContainer>
    </div> : <p className="empty">{en.empty}</p>}
    {series.some(({ samples }) => samples.length > 0) && <details className="method">
      <summary>{en.resourceSamples}</summary>
      <table aria-label={metric.label}>
        <thead><tr><th scope="col">{en.participant}</th><th scope="col">{en.time}</th><th scope="col">{metric.label}</th></tr></thead>
        <tbody>{series.flatMap(({ player, samples }) => samples.map(({ seconds, value }, index) =>
          <tr key={`${player.id}-${index}`}><td>{player.name}</td><td>{formatTime(seconds)}</td>
            <td>{value == null ? "—" : formatNumber(value)}</td></tr>))}</tbody>
      </table>
    </details>}
  </Panel>;
}
