"use client";

import { useState } from "react";
import { CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { performanceMessages as m, performancePercent, performanceValue, strategyLabelMessage } from "../../lib/messages/en";
import { sortCivilizations, stackCivilizations, type PerformanceReport, type SortColumn } from "../../lib/performance";
import { CivEmblem, LocalIcon } from "../local-icon";
import { GroupResults } from "./results";

const columns = [
  ["key", m.dimension.civ], ["games", m.games], ["pick_rate", m.pickRate], ["win_rate", m.winRate],
] as const;

export function CivilizationMeta({ report }: { report: PerformanceReport }) {
  const [minimum, setMinimum] = useState(3);
  const [selected, setSelected] = useState<string>();
  const [sort, setSort] = useState<{ column: SortColumn; descending: boolean }>({ column: "games", descending: true });
  const civs = sortCivilizations(report.civs, sort.column, sort.descending);
  const active = civs.find((civ) => civ.key === selected);
  return <section className="progress-panel" aria-labelledby="progress-meta">
    <div className="progress-panel-heading">
      <h2 id="progress-meta">{m.meta}</h2>
      <label>{m.minimum}
        <select value={minimum} onChange={(event) => setMinimum(Number(event.target.value))}>
          {[1, 3, 5].map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>
    </div>
    <div className="progress-meta">
      <CivScatter report={report} minimum={minimum} selected={active?.key} onSelect={setSelected} />
      <div className="progress-group progress-civ-table" tabIndex={0} role="region" aria-label={m.civTable}>
        <table className="progress-table" aria-label={m.civTable}>
          <thead><tr>{columns.map(([column, label]) =>
            <th key={column} scope="col" aria-sort={column === sort.column ? sort.descending ? "descending" : "ascending" : undefined}>
              <button onClick={() => setSort({ column, descending: column === sort.column ? !sort.descending : column !== "key" })}>
                {label} {column === sort.column && <span aria-hidden="true">{sort.descending ? "↓" : "↑"}</span>}
              </button>
            </th>)}</tr></thead>
          <tbody>{civs.map((civ) => <tr key={civ.key} data-selected={active?.key === civ.key}>
            <th scope="row"><button aria-pressed={active?.key === civ.key} onClick={() => setSelected(civ.key)}>
              <CivEmblem civ={civ.key} size={22} color="var(--muted)" /> {civ.key}
            </button></th>
            <td>{civ.stat.games}</td><td>{performancePercent(civ.pick_rate)}</td>
            <td>{performancePercent(civ.stat.win_rate)}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </div>
    {active ? <section className="progress-civ-detail" aria-labelledby="progress-civ">
      <h3 id="progress-civ">{m.civDetails(active.key)}</h3>
      <div className="progress-detail-grid">
        <GroupResults title={m.openings} groups={active.openings} label={strategyLabelMessage} />
        <GroupResults title={m.maps} groups={active.maps} />
        <GroupResults title={m.opponents} groups={active.opponents} />
        <GroupResults title={m.builds} groups={active.builds} label={(key) => performanceValue(key, m.allBuilds)} />
      </div>
      {active.builds.filter((build) => build.key !== "unknown").length < 2 && <p className="muted">{m.noPatches}</p>}
    </section> : <p className="muted">{m.selectCiv}</p>}
  </section>;
}

type Point = ReturnType<typeof stackCivilizations>[number];
const pointName = (point: Point) => point.keys.length > 1 ? m.stacked(point.keys.length) : point.key;

function CivScatter({ report, minimum, selected, onSelect }: {
  report: PerformanceReport;
  minimum: number;
  selected?: string;
  onSelect: (civ: string) => void;
}) {
  const [width, setWidth] = useState(0);
  const points = stackCivilizations(report.civs, minimum);
  if (!points.length) return <p className="muted">{m.noPoints}</p>;

  const meanPick = 1 / report.civs.length;
  const overall = report.overall.win_rate;
  const maxPick = Math.min(1, Math.ceil((Math.max(meanPick, ...points.map((point) => point.pick_rate)) + 0.1) * 10) / 10);
  const plotWidth = Math.max(1, width - 66);
  const labelEnd = (point: Point) => point.pick_rate * plotWidth / maxPick + pointName(point).length * 8 + 21;
  const hasRoom = (point: Point) => labelEnd(point) < plotWidth && points.every((other) =>
    other === point || Math.abs(other.rate - point.rate) > 0.065 ||
    labelEnd(other) + 16 < point.pick_rate * plotWidth / maxPick ||
    labelEnd(point) + 16 < other.pick_rate * plotWidth / maxPick);

  return <figure className="progress-figure">
    <div className="progress-axis-note"><span>{m.winRate}</span><span>{m.pickRate} →</span></div>
    <div className="progress-scatter">
      <ResponsiveContainer width="100%" height="100%" onResize={(next) => setWidth(next)}>
        <ScatterChart margin={{ top: 18, right: 21, bottom: 3, left: 0 }}>
          <CartesianGrid stroke="var(--rule)" vertical={false} />
          <XAxis type="number" dataKey="pick_rate" domain={[0, maxPick]} tickFormatter={performancePercent}
            tick={{ fill: "var(--muted)", fontSize: 13 }} />
          <YAxis type="number" dataKey="rate" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} width={45}
            tickFormatter={performancePercent} tick={{ fill: "var(--muted)", fontSize: 13 }} />
          <ZAxis type="number" dataKey="stat.games" range={[360, 1160]} />
          <ReferenceLine x={meanPick} stroke="var(--muted)" strokeDasharray="5 4" />
          {overall !== null && <ReferenceLine y={overall} stroke="var(--muted)" strokeDasharray="5 4" />}
          <Tooltip cursor={false} content={({ active, payload }) => {
            const point = payload?.[0]?.payload as Point | undefined;
            return active && point ? <div className="progress-tooltip">
              <strong>{point.keys.join(", ")}</strong>
              <div>{m.record(point.stat)} · {m.groupSample(point.stat)}</div>
              <div>{m.winRate} {performancePercent(point.rate)}</div>
              <div>{m.wilson} {m.interval(point.stat)}</div>
            </div> : null;
          }} />
          <Scatter data={points} isAnimationActive={false} shape={({ cx, cy, size, payload }) => {
            const point = payload as Point;
            if (cx === undefined || cy === undefined) return <g />;
            const radius = Math.sqrt(size / Math.PI);
            const hollow = point.stat.wins + point.stat.losses < report.thresholds.min_exploratory;
            const active = selected !== undefined && point.keys.includes(selected);
            // En un punto compartido, cada clic recorre sus civilizaciones.
            const next = point.keys[(point.keys.indexOf(selected ?? "") + 1) % point.keys.length];
            return <g className="progress-point" onClick={() => onSelect(next)}>
              <circle cx={cx} cy={cy} r={radius} fill={hollow ? "var(--surface)" : "var(--progress-positive)"}
                stroke={active ? "var(--special)" : "var(--progress-positive-ink)"}
                strokeWidth={active ? 3 : 1.5} />
              <foreignObject x={cx - 9} y={cy - 9} width={18} height={18} pointerEvents="none">
                {point.keys.length > 1 ? <span className="progress-point-letters">{point.keys.length}</span>
                  : <LocalIcon category="civs" name={point.key} size={18}
                    fallback={<span className="progress-point-letters">{point.key.slice(0, 2)}</span>} />}
              </foreignObject>
              {hasRoom(point) && <text x={cx + radius + 4} y={cy + 4} fill="var(--ink)" fontSize={13}>{pointName(point)}</text>}
            </g>;
          }} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
    <figcaption className="muted">
      <ul className="progress-quadrants">{m.quadrants.map((quadrant) => <li key={quadrant}>{quadrant}</li>)}</ul>
      {m.lowSample(report.thresholds.min_exploratory)}
    </figcaption>
  </figure>;
}
