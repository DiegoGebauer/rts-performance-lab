"use client";

import { useState } from "react";
import { presentMetric } from "../lib/evidence";
import { ageKeys, ageNames } from "../lib/match-events";
import { Bar, ChartBlock } from "./charts";
import { PlayerKey, useMatch } from "./match";
import { Empty, Method, Metric } from "./metric";

export function IdleTCVersion({ version, stale }: { version: number; stale: boolean }) {
  return <>
    <p className="caption">Versión {version} del algoritmo de Idle TC.</p>
    {stale && <p className="limitation-note">Calculado con la versión {version} del algoritmo. Vuelve a analizar la partida para usar la versión 2.</p>}
    {version === 2 && <p className="limitation-note">
      SAGE respalda un total de un aldeano por orden a varios TC en el build 175278. Aplicar esa regla al build 188329
      o interpretar cantidades mayores como un total son hipótesis. El modelo asigna cada unidad al TC cuya cola
      termina antes. En caso de empate elige el primero de la orden. El cálculo omite las bonificaciones de producción de civilización.
      Versión experimental: se validó solo con seis jugadores de SAGE, los mismos que sirvieron para diagnosticar el error, así que
      no es una evaluación independiente.
    </p>}
  </>;
}

export function IdleTC() {
  const { match, players } = useMatch();
  const version = Math.max(1, ...match.idle_tc.map((row) => row.algorithm_version ?? 1));
  const rows = match.idle_tc.filter((row) => (row.algorithm_version ?? 1) === version);
  const available = players.filter((p) => rows.some((row) => row.player === p.number));
  const [selected, setSelected] = useState<number | null>(null);
  const comparable = rows.every((row) => row.comparable);
  const selection = selected ?? available[0]?.number;
  const visible = comparable ? available : available.filter((p) => p.number === selection);
  const max = Math.max(1, ...rows.filter((r) => visible.some((p) => p.number === r.player))
    .map((r) => presentMetric(r.idle_s).available && typeof r.idle_s.value === "number" ? r.idle_s.value : 0));
  const issues = [...new Set(rows.filter((r) => r.player === selection).flatMap((r) => r.issues))];
  const notes = [...new Set(rows.map((r) => r.note))];
  const reason = match.compatibility.suppressed.find((s) => s.field === "idle_tc")?.reason
    ?? "Nuestro motor actual no puede estimar Idle TC de forma fiable a partir de esta grabación.";
  const hasEstimate = rows.some((r) => visible.some((p) => p.number === r.player) && presentMetric(r.idle_s).available);

  return <ChartBlock title="Idle TC por edad" caption="Tiempo ocioso estimado, en TC-segundos, por edad y participante."
    evidence={hasEstimate ? "estimated" : "unknown"}>
    {!rows.length ? <Empty reason={reason} /> : <>
      <IdleTCVersion version={version} stale={rows[0].stale ?? (version === 1)} />
      {!comparable && <div className="idle-selection">
        <p className="muted">Idle TC no comparable. Consulta un participante cada vez.</p>
        <label>Participante <select value={selection} onChange={(e) => setSelected(Number(e.target.value))}>
          {available.map((p) => <option value={p.number} key={p.number}>{p.label}</option>)}
        </select></label>
        {issues.length > 0 && <ul>{issues.map((issue) => <li key={issue}>{issue}</li>)}</ul>}
      </div>}
      {!hasEstimate && <Empty reason={reason} />}
      <div className="bar-list">
        {ageKeys.map((age) => <div className="bar-group" key={age}>
          <h3>{ageNames[age]}</h3>
          {visible.map((p) => {
            const row = rows.find((r) => r.player === p.number && r.age === age);
            const value = row?.idle_s.value;
            const reached = age === "Dark Age" || match.age_ups.some((r) =>
              r.player === p.number && r.age === age && presentMetric(r.arrival_s).available);
            const notReached = !reached && match.age_ups_status === "available" && match.completeness.state === "complete" &&
              match.header.header_validated && match.age_ups.some((r) => r.player === p.number && presentMetric(r.arrival_s).available);
            return <div className="bar-row" key={p.number}>
              <PlayerKey player={p} />
              {typeof value === "number" && row && presentMetric(row.idle_s).available
                ? <><Bar value={value} maximum={max} color={p.color} />
                  <Metric data={{ ...row.idle_s, unit: "TC-segundos" }} /></>
                : <span className="muted">{notReached && row ? "— no alcanzada" : <Metric data={row?.idle_s} />}</span>}
            </div>;
          })}
        </div>)}
      </div>
      {notes.map((note) => <p className="limitation-note" key={note}>{note}</p>)}
    </>}
    <Method>
      <p>Un TC-segundo representa un segundo de inactividad de un centro urbano. Tener el mismo número de TC puede implicar distinto tiempo operativo.</p>
      {rows.length > 0 && <ul>{visible.map((p) => <li key={p.number}>
        {p.label} · {ageKeys.flatMap((age) => {
          const row = rows.find((r) => r.player === p.number && r.age === age);
          return row && presentMetric(row.n_tcs).available ? [`${ageNames[age]}: ${row.n_tcs.value} TC`] : [];
        }).join(", ") || "Cantidad de TC desconocida."}
      </li>)}</ul>}
    </Method>
  </ChartBlock>;
}
