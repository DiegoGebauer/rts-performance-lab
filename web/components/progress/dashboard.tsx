"use client";

import { useEffect, useState } from "react";
import { getIconStatus, getPerformance } from "../../lib/api";
import { performanceMessages as m, performanceMode, performanceValue, strategyLabelMessage } from "../../lib/messages/en";
import { changeFilter, type PerformanceFilters, type PerformanceReport } from "../../lib/performance";
import { LocalIcons } from "../local-icon";
import { CivilizationMeta } from "./civilizations";
import { OpeningMatrix, ResultBreakdowns, WorkOn } from "./results";
import { Evolution } from "./evolution";

export function PerformanceDashboard() {
  const [query, setQuery] = useState<PerformanceFilters>({});
  const [report, setReport] = useState<PerformanceReport>();
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [icons, setIcons] = useState(false);

  useEffect(() => {
    let mounted = true;
    getIconStatus().then((status) => { if (mounted) setIcons(status.enabled); }).catch(() => {});
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    const request = new AbortController();
    getPerformance(query, request.signal).then((data) => {
      if (request.signal.aborted) return;
      setReport(data);
      setLoading(false);
    }).catch(() => {
      if (request.signal.aborted) return;
      setFailed(true);
      setLoading(false);
    });
    return () => request.abort();
  }, [query]);

  function load(next: PerformanceFilters) {
    setLoading(true);
    setFailed(false);
    setQuery(next);
  }

  return <main className="page progress-page" lang="en">
    <h1>{m.title}</h1>
    {report && <div className="progress-panel progress-controls">
      <Filters report={report} pending={loading ? query : {}} onChange={(field, value) =>
        load(changeFilter(loading ? { ...report.filters, ...query } : report.filters, field, value))} />
      <p>{m.coverage(report.coverage)}</p>
      <p className="muted">{m.exclusions(report.coverage)} · {m.arrivals(report.coverage)}</p>
      {report.warnings.length > 0 && <ul className="progress-warnings">
        {report.warnings.map((warning) => <li key={warning}>{m.warnings[warning]}</li>)}
      </ul>}
    </div>}
    {loading && <p role="status">{m.loading}</p>}
    {failed && <p role="alert">{m.error} <button className="button" onClick={() => load({ ...query })}>{m.retry}</button></p>}
    {report && <div className="progress-body" aria-busy={loading}>
      {report.overall.games === 0 && <p className="progress-panel" role="status">{m.empty}</p>}
      <WorkOn report={report} />
      {report.overall.games > 0 && <>
        <LocalIcons enabled={icons}><CivilizationMeta report={report} /></LocalIcons>
        <OpeningMatrix report={report} />
        <Evolution report={report} />
        <ResultBreakdowns report={report} openingName={strategyLabelMessage} />
      </>}
      <p className="muted">{m.methodology}</p>
    </div>}
  </main>;
}

function Filters({ report, pending, onChange }: {
  report: PerformanceReport;
  pending: PerformanceFilters;
  onChange: (field: keyof PerformanceFilters, value: string) => void;
}) {
  const { options, filters } = report;
  const fields = [
    { key: "player", label: m.player, values: options.players.map((player) => [player.key, player.name ?? m.playerOption(player.key)]) },
    { key: "mode", label: m.mode, values: ["all", ...options.modes].map((key) => [key, performanceMode(key)]) },
    { key: "build", label: m.build, values: ["all", ...options.builds].map((key) => [key, performanceValue(key, m.allBuilds)]) },
    { key: "map", label: m.map, values: ["all", ...options.maps].map((key) => [key, performanceValue(key, m.allMaps)]) },
  ] as const;

  return <div className="progress-filters">
    {fields.map(({ key, label, values }) => {
      const applied = pending[key] ?? filters[key];
      const current = applied ?? "";
      return <label key={key}>{label}
        <select value={current} onChange={(event) => onChange(key, event.target.value)}>
          {applied == null && <option value="" disabled>{m.noPlayer}</option>}
          {applied != null && !values.some(([value]) => value === applied) &&
            <option value={applied}>{key === "mode" ? performanceMode(applied) : performanceValue(applied, m.allBuilds)}</option>}
          {values.map(([value, name]) => <option key={value} value={value}>{name}</option>)}
        </select>
      </label>;
    })}
  </div>;
}
