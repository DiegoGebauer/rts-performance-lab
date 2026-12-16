"use client";

import { Area, CartesianGrid, ComposedChart, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { performanceMessages as m, performancePercent } from "../../lib/messages/en";
import type { PerformanceReport } from "../../lib/performance";

const tick = { fill: "var(--muted)", fontSize: 13 };

export function Evolution({ report }: { report: PerformanceReport }) {
  const points = report.timeline.points.map(({ key, stat }) => ({
    period: key, rate: stat.win_rate,
    interval: stat.low === null || stat.high === null ? null : [stat.low, stat.high],
    stat,
  }));
  const showRates = points.filter((point) => point.rate !== null).length >= 2;
  return <section className="progress-panel" aria-labelledby="progress-evolution">
    <h2 id="progress-evolution">{m.evolution}</h2>
    <div className="progress-evolution">
      <div>
        <h3>{m.winRate} · {m[report.timeline.period]}</h3>
        {showRates ? <>
          <div className="progress-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={points} margin={{ top: 12, right: 20, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="var(--rule)" vertical={false} />
                <XAxis dataKey="period" tick={tick} minTickGap={20} />
                <YAxis width={45} tick={tick} tickFormatter={performancePercent} domain={[0, 1]} />
                <Tooltip content={({ active, payload }) => {
                  const point = payload?.[0]?.payload as typeof points[number] | undefined;
                  return active && point ? <div className="progress-tooltip">
                    <strong>{point.period}</strong>
                    <div>{m.record(point.stat)}</div>
                    <div>{m.winRate} {performancePercent(point.rate)}</div>
                    <div>{m.wilson} {m.interval(point.stat)}</div>
                  </div> : null;
                }} />
                <Area dataKey="interval" stroke="none" fill="var(--progress-positive)" fillOpacity={0.6}
                  isAnimationActive={false} />
                <Line dataKey="rate" stroke="var(--progress-positive-ink)" strokeWidth={2} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <p className="muted">{m.wilson}</p>
        </> : <p className="muted">{m.noPeriods}</p>}
      </div>
      <div>
        <h3>{m.rating}</h3>
        {report.ratings.length >= 2 ? <div className="progress-chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={report.ratings} margin={{ top: 12, right: 16, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="var(--rule)" vertical={false} />
              <XAxis dataKey="played_at" tickFormatter={(value: string) => value.slice(0, 10)} tick={tick} minTickGap={20} />
              <YAxis width={45} tick={tick} domain={["auto", "auto"]} />
              <Tooltip labelFormatter={(value) => String(value).slice(0, 10)}
                itemStyle={{ color: "var(--ink)" }} contentStyle={{ background: "var(--bg)", borderColor: "var(--rule)" }} />
              <Line dataKey="rating" name={m.rating} stroke="var(--special)" strokeWidth={2} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div> : <p className="muted">{m.noRatings}</p>}
      </div>
    </div>
  </section>;
}
