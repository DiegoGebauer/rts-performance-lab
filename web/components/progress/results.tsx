"use client";

import { useState } from "react";
import { performanceHabit, performanceMessages as m, performanceMode, performancePercent, performanceValue,
  strategyLabelMessage } from "../../lib/messages/en";
import { matrixTone, missingDecisions, type PerformanceReport } from "../../lib/performance";

export function WorkOn({ report }: { report: PerformanceReport }) {
  const { habits, rules, observations, groups_examined: examined, thresholds } = report;
  const improvements = habits.filter((habit) => habit.verdict === "improvement");
  const strengths = habits.filter((habit) => habit.verdict === "strength");
  return <section className="progress-panel" aria-labelledby="progress-work">
    <h2 id="progress-work">{m.workOn}</h2>
    <div className="progress-work-grid">
      <div className="progress-habits">
        {improvements.length > 0 && <>
          <ul className="progress-list">
            {improvements.map((habit) => <li key={habit.finding_id}>
              <strong>{performanceHabit(habit.finding_id, habit.verdict)}</strong>
              <HabitCoverage habit={habit} />
            </li>)}
          </ul>
        </>}
      <div className="progress-strengths">
        {strengths.length > 0 && <>
          <h3>{m.doneWell}</h3>
          <ul className="progress-list">
            {strengths.map((habit) => <li key={habit.finding_id}>
              <strong>{performanceHabit(habit.finding_id, habit.verdict)}</strong>
              <HabitCoverage habit={habit} />
            </li>)}
          </ul>
        </>}
      </div>
      </div>
      {[["difficulty"], ["strength", "underused"]].map((column) => <div className="progress-observations" key={column[0]}>
        {(["difficulty", "strength", "underused"] as const).filter((group) => column.includes(group)).map((group) => {
          const items = observations.filter((item) => item.kind === group);
          return items.length > 0 && <div key={group}>
            <h3>{m.groupTitle[group]}</h3>
            <ul className="progress-list">
              {items.map(({ dimension, confidence, kind, key, stat, rest_rate, rest_wins, rest_losses }) =>
                <li key={`${dimension}:${key}`}>
                  <strong>{dimension === "opening" ? strategyLabelMessage(key) : key}</strong>
                  <span>{m.kind[kind]} · {m.dimension[dimension]} · {m.confidence[confidence]}</span>
                  <span>{performancePercent(stat.win_rate)} · {m.wilson} {m.interval(stat)} · {m.groupSample(stat)}
                    {" · "}{m.rest(rest_rate, rest_wins, rest_losses)}</span>
                </li>)}
            </ul>
          </div>;
        })}
      </div>)}
    </div>
    <details className="method progress-checks">
      <summary>{m.whatCouldBeChecked}</summary>
      {rules.length > 0 ? <div className="progress-scroll" tabIndex={0} role="region" aria-label={m.whatCouldBeChecked}>
        <table className="progress-table" aria-label={m.whatCouldBeChecked}>
          <thead><tr>{[m.rule, m.checked, m.flagged, m.insufficient, m.noOpportunity]
            .map((title) => <th key={title} scope="col">{title}</th>)}</tr></thead>
          <tbody>{rules.map((rule) => <tr key={`${rule.id}:${rule.verdict}`}>
            <th scope="row">{performanceHabit(rule.id, rule.verdict)}</th>
            <td>{rule.evaluable}</td><td>{rule.flagged}</td><td>{rule.insufficient}</td><td>{rule.no_opportunity}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p>{m.noChecks}</p>}
    </details>
    {observations.length === 0 && <p>{m.needGames(missingDecisions(report), thresholds.min_exploratory)}</p>}
    {observations.some((item) => item.confidence === "exploratory") && <p className="muted">{m.exploratoryNote}</p>}
    <p className="muted">{m.examined(examined)}</p>
  </section>;
}

function HabitCoverage({ habit }: { habit: PerformanceReport["habits"][number] }) {
  const { flagged, evaluable, share, insufficient, recent_flagged, recent_evaluable, earlier_flagged, earlier_evaluable } = habit;
  return <>
    <span>{m.frequency(flagged, evaluable)} · {performancePercent(share)}</span>
    {insufficient > 0 && <span className="muted">{m.missingData(insufficient)}</span>}
    <span className="muted">{recent_flagged !== null && recent_evaluable !== null &&
      earlier_flagged !== null && earlier_evaluable !== null
      ? m.trend(m.frequency(recent_flagged, recent_evaluable), m.frequency(earlier_flagged, earlier_evaluable))
      : m.noTrend}</span>
  </>;
}

export function GroupResults({ title, groups, label = (key) => key }: {
  title: string;
  groups: PerformanceReport["maps"];
  label?: (key: string) => string;
}) {
  return <div className="progress-group">
    <h3>{title}</h3>
    {groups.length ? <table className="progress-table" aria-label={title}>
      <thead><tr><th scope="col">{title}</th><th scope="col">{m.games}</th><th scope="col">{m.winRate}</th><th scope="col" title={m.wilson}>{m.intervalColumn}</th></tr></thead>
      <tbody>{groups.map(({ key, stat }) => <tr key={key}>
        <th scope="row">{label(key)}</th><td>{stat.games}</td><td>{performancePercent(stat.win_rate)}</td>
        <td className="muted">{m.interval(stat)}</td>
      </tr>)}</tbody>
    </table> : <p className="muted">{m.noGroupData}</p>}
  </div>;
}

export function ResultBreakdowns({ report, openingName }: {
  report: PerformanceReport;
  openingName: (id: string) => string;
}) {
  return <details className="progress-panel">
    <summary>{m.breakdowns}</summary>
    <div className="progress-detail-grid">
      <GroupResults title={m.openings} groups={report.openings} label={openingName} />
      <GroupResults title={m.maps} groups={report.maps} />
      <GroupResults title={m.opponents} groups={report.opponents} />
      <GroupResults title={m.builds} groups={report.builds} label={(key) => performanceValue(key, m.allBuilds)} />
      <GroupResults title={m.modes} groups={report.modes} label={performanceMode} />
    </div>
  </details>;
}

const MATRIX_MIN_GAMES = 3;

export function OpeningMatrix({ report }: { report: PerformanceReport }) {
  const { civ_openings, overall, thresholds } = report;
  const [all, setAll] = useState(false);
  const byGames = <T extends { stat: { games: number } }>(items: T[]) => [...items].sort((a, b) => b.stat.games - a.stat.games);
  const openings = byGames(report.openings);
  const ranked = byGames(report.civs);
  const frequent = ranked.filter((civ) => civ.stat.games >= MATRIX_MIN_GAMES);
  const civs = all || !frequent.length ? ranked : frequent;
  const hidden = ranked.length - frequent.length;
  const rows = new Map<string, Map<string, PerformanceReport["overall"]>>();
  for (const { civ, key, stat } of civ_openings) {
    if (!rows.has(civ)) rows.set(civ, new Map());
    rows.get(civ)?.set(key, stat);
  }
  return <section className="progress-panel" aria-labelledby="progress-matrix">
    <h2 id="progress-matrix">{m.matrix}</h2>
    {openings.length > 0 && civs.length > 0 ? <>
      <p className="muted">{m.matrixLegend(thresholds.min_exploratory)} {m.multiOpening}</p>
      {frequent.length > 0 && hidden > 0 && <label className="progress-toggle">
        <input type="checkbox" checked={all} onChange={(event) => setAll(event.target.checked)} />
        {m.showAllCivs(hidden, MATRIX_MIN_GAMES)}
      </label>}
      <div className="progress-scroll" tabIndex={0} role="region" aria-label={m.matrix}>
        <table className="progress-table progress-matrix">
          <thead><tr><th scope="col">{m.dimension.civ}</th>{openings.map(({ key }) =>
            <th scope="col" key={key}>{strategyLabelMessage(key)}</th>)}</tr></thead>
          <tbody>{civs.map(({ key }) => <tr key={key}>
            <th scope="row">{key}</th>
            {openings.map((opening) => {
              const stat = rows.get(key)?.get(opening.key);
              return <td key={opening.key} data-tone={matrixTone(stat, overall.win_rate, thresholds.min_exploratory)}>
                {performancePercent(stat?.win_rate ?? null)}
                {stat && <span>{m.matrixSample(stat.games)}</span>}
              </td>;
            })}
          </tr>)}</tbody>
        </table>
      </div>
    </> : <p className="muted">{m.noGroupData}</p>}
  </section>;
}
