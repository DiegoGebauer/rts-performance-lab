"use client";

import type { ReactNode } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { components } from "../lib/api-types";
import { amountText, clock } from "../lib/match-events";
import { Detail } from "./events";
import { PlayerKey, useMatch } from "./match";
import { Empty, EvidenceMark, Method, type Evidence } from "./metric";
import { Table } from "./ui";

type OrdersSeries = components["schemas"]["OrdersSeries"];
type Sample = { player: number; minute: number; total: number; per_building?: number | null };

export function ChartBlock({ title, caption, evidence, children }: {
  title: string; caption: string; evidence?: Evidence; children: ReactNode;
}) {
  return <section className="analysis-block">
    <h2>{title} {evidence && <EvidenceMark evidence={evidence} />}</h2>
    <p className="caption">Qué muestra · {caption}</p>
    {children}
  </section>;
}

export function Bar({ value, maximum, color, alternate }: {
  value: number; maximum: number; color: string; alternate?: number;
}) {
  if (maximum <= 0) return null;
  return <div className="bar-track" aria-hidden="true">
    <i style={{ backgroundColor: color, width: `${100 * value / maximum}%` }} />
    {alternate !== undefined && alternate > value && <i className="bar-extension"
      style={{ backgroundColor: color, width: `${100 * (alternate - value) / maximum}%` }} />}
  </div>;
}

export function OrderChart({ title, series }: { title: string; series: OrdersSeries }) {
  const { match } = useMatch();
  const duration = match.header.duration_s.value;
  const maxMinute = typeof duration === "number" && match.header.duration_s.evidence !== "unknown" ? duration / 60 : undefined;
  const reason = match.compatibility.catalog === "unvalidated" ? "El catálogo de esta versión no permite interpretar estas órdenes." : null;
  return <SeriesChart title={title} caption="Cantidad acumulada de órdenes a lo largo de la partida."
    empty={reason ?? "No hay órdenes de este tipo en el análisis."}
    points={series.points} evidence={series.evidence} note={series.note}
    stepped maxMinute={maxMinute} />;
}

export function SeriesChart({ title, caption, empty, points, evidence, note, stepped, maxMinute }: {
  title: string; caption: string; empty: string; points: Sample[]; evidence: Evidence; note: string; stepped?: boolean; maxMinute?: number;
}) {
  const { players } = useMatch();
  const series = players.flatMap((player) => {
    const samples = points.filter((p) => p.player === player.number)
      .sort((a, b) => a.minute - b.minute);
    return samples.length ? [{ player, samples, alternate: samples.some((p) => p.per_building != null && p.per_building !== p.total) }] : [];
  });
  const end = Math.max(1, maxMinute ?? 0, ...series.map(({ samples }) => samples.at(-1)!.minute));
  const interval = Math.max(1, Math.ceil(end / 5 / 5) * 5);
  const ticks = end < 5 ? undefined : Array.from({ length: Math.floor(end / interval) + 1 }, (_, i) => i * interval);
  const alternate = series.some((s) => s.alternate);
  const decimals = (value: number) => new Intl.NumberFormat("es-CL", { maximumFractionDigits: 1 }).format(value);
  const label = stepped ? "Órdenes" : "Comandos";
  const lastValues = series.map(({ player, samples }) => ({ player, last: samples.at(-1)! }));

  return <ChartBlock title={title} caption={caption} evidence={series.length ? evidence : "unknown"}>
    {series.length === 0 || evidence === "unknown" ? <Empty reason={empty} /> : <>
      <div className="chart-key">{series.map(({ player }) => <PlayerKey player={player} key={player.number} />)}
        {alternate && <span className="caption">Continua = total · discontinua = por edificio</span>}</div>
      <div className="line-chart" aria-hidden="true">
        <ResponsiveContainer width="100%" height={206} minWidth={0} initialDimension={{ width: 420, height: 206 }}>
          <LineChart margin={{ top: 10, right: 22, bottom: 8, left: 0 }} accessibilityLayer={false}>
            <CartesianGrid vertical={false} stroke="var(--color-rule)" />
            <XAxis dataKey="minute" type="number" domain={[0, end]} ticks={ticks} tickFormatter={(value) => `${decimals(value)} min`}
              stroke="var(--color-muted)" tickLine={false} tickMargin={9} minTickGap={24} fontSize={12} />
            <YAxis width={38} allowDecimals={false} stroke="var(--color-muted)" tickLine={false} axisLine={false} tickMargin={6} fontSize={12} />
            <Tooltip isAnimationActive={false} labelFormatter={(value) => clock(Number(value) * 60)}
              contentStyle={{ background: "var(--color-canvas)", borderColor: "var(--color-muted)", color: "var(--color-ink)" }}
              itemStyle={{ color: "var(--color-ink)" }} labelStyle={{ color: "var(--color-ink)" }} />
            {series.map(({ player, samples }) => <Line key={player.number} name={alternate ? `${player.label}, total` : player.label}
              data={samples} type={stepped ? "stepAfter" : "linear"} dataKey="total" stroke={player.color}
              strokeWidth={2} dot={samples.length === 1} isAnimationActive={false} />)}
            {series.filter((s) => s.alternate).map(({ player, samples }) => <Line key={`alt-${player.number}`}
              name={`${player.label}, por edificio`} data={samples} type="stepAfter" dataKey={(p: Sample) => p.per_building ?? p.total}
              stroke={player.color} strokeWidth={2} strokeDasharray="7 4" dot={false} isAnimationActive={false} />)}
          </LineChart>
        </ResponsiveContainer>
      </div>
      {stepped && <div className="chart-totals">{lastValues.map(({ player, last }) =>
        <span key={player.number}><PlayerKey player={player} /> <strong>{amountText(last.total, last.per_building ?? null)}</strong></span>)}</div>}
      <Detail label="Valores del gráfico">
        <Table columns={["Participante", stepped ? "Tiempo" : "Minuto completo desde", label]}>
          {series.flatMap(({ player, samples }) => samples.map((s, i) => <tr key={`${player.number}-${i}`}>
            <td>{player.label}</td><td>{clock(60 * s.minute)}</td><td>{amountText(s.total, s.per_building ?? null)}</td>
          </tr>))}
        </Table>
      </Detail>
    </>}
    <Method><p>{note}</p></Method>
  </ChartBlock>;
}
