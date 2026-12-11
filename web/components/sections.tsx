"use client";

import type { ReactNode } from "react";
import type { MatchAnalysis } from "../lib/api";
import { presentMetric, type MetricData } from "../lib/evidence";
import { ageNames, amountText, clock, secondDifference, secondsText } from "../lib/match-events";
import { Bar, ChartBlock, OrderChart, SeriesChart } from "./charts";
import { Detail, OrderIcon } from "./events";
import { IdleTC, IdleTCVersion } from "./idle-tc";
import { InvestmentBlock } from "./investment";
import { PlayerKey, useMatch } from "./match";
import { LocalIcon } from "./local-icon";
import { UnitIcon } from "./obsidian";
import { Empty, EvidenceMark, Method, Metric } from "./metric";
import { Timeline } from "./timeline";
import { Table } from "./ui";

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return <div className="match-section">
    <h2>{title}</h2>
    {children}
  </div>;
}

function Findings() {
  const { match, players } = useMatch();
  const findings = match.findings.filter((item) => item.kind === "descriptive");
  const limits = match.findings.filter((item) => item.kind === "limitation");
  const labels = (text: string) => text.replace(/\b(antes que )?Jugador (\d+)\b(?: (llegó|emitió))?/g, (original, compared, n, verb) => {
    const player = players.find((p) => p.number === Number(n));
    if (!player) return original;
    if (compared) return compared + (player.label === "Rival" ? "tu rival" : player.label === "Tú" ? "tú" : player.label);
    if (!verb) return player.label;
    if (player.label === "Tú") return verb === "llegó" ? "Llegaste" : "Emitiste";
    return `${player.label === "Rival" ? "Tu rival" : player.label} ${verb}`;
  });
  const finding = (item: MatchAnalysis["findings"][number]) => <li key={item.id} className="finding" data-evidence={item.evidence}>
    <h3>{item.title} <EvidenceMark evidence={item.evidence} /></h3>
    <p>{labels(item.detail)}</p>
    {item.limitation && <p className="caption">{item.limitation}</p>}
    {item.values.length > 0 && <Method><ul>{item.values.map(({ player, metric }) => <li key={player}>
      {players.find((p) => p.number === player)?.label} · <Metric data={metric} />
    </li>)}</ul></Method>}
  </li>;

  return <section className="analysis-block">
    <h2>Hallazgos</h2>
    {findings.length ? <ul className="findings-list">{findings.slice(0, 6).map(finding)}</ul>
      : <Empty reason="El análisis no contiene hallazgos descriptivos." />}
    {findings.length > 6 && <Detail label={`Ver ${findings.length - 6} hallazgos más`}><ul className="findings-list">{findings.slice(6).map(finding)}</ul></Detail>}
    {limits.length > 0 && <aside className="limitations">
      <h3>Qué no se puede saber con una grabación</h3>
      {limits.map((item) => <p key={item.id}>{item.limitation}</p>)}
    </aside>}
  </section>;
}

function comparisonNumber(metric: MetricData | undefined) {
  if (!metric || !presentMetric(metric).available) return null;
  if (typeof metric.value === "number") return metric.value;
  const pair = typeof metric.value === "string" && /^(\d+) o (\d+)$/.exec(metric.value);
  return pair ? Number(pair[1]) : null;
}

function Comparison() {
  const { match, players } = useMatch();
  const duel = match.header.duel_confirmed && players.length === 2;

  return <ChartBlock title={duel ? "Frente a frente" : "Participantes"}
    caption="Tiempos y recuentos por participante. Las barras comparten escala dentro de cada fila.">
    {!match.comparison.length && <Empty reason="El análisis no contiene tiempos ni recuentos para comparar." />}
    {match.comparison.map((row) => {
      const cells = players.map((player) => {
        const metric = row.values.find((item) => item.player === player.number)?.metric;
        const value = comparisonNumber(metric);
        const alternate = typeof metric?.value === "string" ? /^(\d+) o (\d+)$/.exec(metric.value)?.[2] : undefined;
        return { player, metric, value, alternate: alternate === undefined ? undefined : Number(alternate) };
      });
      const [a, b] = cells;
      const timed = duel && a?.metric?.unit === "s" && b?.metric?.unit === "s" && a.value !== null && b.value !== null;
      const delta = timed ? secondDifference(a.value!, b.value!) : null;
      const maximum = Math.max(1, ...cells.map((c) => c.alternate ?? c.value ?? 0));
      return <div key={row.key} className="comparison-row" data-evidence={row.evidence}>
        <h3>{row.label} <EvidenceMark evidence={row.evidence} /></h3>
        <div className="comparison-cells" data-duel={duel}>
          {cells.map(({ player, metric, value, alternate }, i) => <div className="comparison-cell" key={player.number}>
            <div><PlayerKey player={player} /><Metric data={metric} /></div>
            {value !== null && <Bar value={value} maximum={maximum} alternate={alternate} color={player.color} />}
            {delta !== null && delta > 0 && i === (a.value! < b.value! ? 0 : 1) && <span className="delta">{secondsText(delta)} s antes</span>}
            {delta === 0 && i === 0 && <span className="delta">A la vez</span>}
          </div>)}
        </div>
      </div>;
    })}
    <Method><p>Los deltas usan llegadas registradas o instantes de la primera orden. Si hay dos lecturas de una cantidad, aparecen como «total o por edificio».</p>
      <ul>{[...new Set(match.comparison.flatMap((r) => r.values.flatMap(({ metric }) => metric.note ? [metric.note] : [])))]
        .map((note) => <li key={note}>{note}</li>)}</ul>
    </Method>
  </ChartBlock>;
}

export function Summary() {
  const { match } = useMatch();
  return <Section title="Resumen">
    <Timeline />
    <div className="blocks">
      <Findings /><Comparison />
      <OrderChart title="Aldeanos pedidos" series={match.economy.villager_series} />
      <OrderChart title="Unidades militares pedidas" series={match.military.series} />
      <OrderChart title="Casas ordenadas" series={match.economy.house_series} />
      <IdleTC />
    </div>
  </Section>;
}

function Market() {
  const { match, players } = useMatch();
  const market = match.economy.market;
  const resources = { food: "Comida", wood: "Madera", gold: "Oro", stone: "Piedra" };
  const maximum = Math.max(1, ...Object.values(market ?? {}).flatMap((m) => [m.buys, m.sells])
    .map((m) => presentMetric(m).available && typeof m.value === "number" ? m.value : 0));
  return <ChartBlock title="Mercado" caption="Compras y ventas registradas por participante.">
    {market && Object.keys(market).length > 0 ? <div className="bar-list">
      {(["buys", "sells"] as const).map((kind) => <div className="bar-group" key={kind}>
        <h3>{kind === "buys" ? "Compras" : "Ventas"}</h3>
        {players.map((player) => {
          const metric = market[player.number]?.[kind];
          return <div className="bar-row" key={player.number}><PlayerKey player={player} />
            {metric && presentMetric(metric).available && typeof metric.value === "number" &&
              <Bar value={metric.value} maximum={maximum} color={player.color} />}
            <Metric data={metric} />
            {(market[player.number]?.resources ?? []).filter((row) => row.kind === kind).map(({ resource, orders }) =>
              <span className="market-resource" data-resource={resource} key={resource}>
                <LocalIcon category="ui" name={resource} fallback={<svg width="18" height="18" viewBox="0 0 18 18">
                  <circle cx="9" cy="9" r="4" fill="var(--resource-color)" />
                </svg>} />{resources[resource]} <Metric data={orders} />
              </span>)}
          </div>;
        })}
      </div>)}
    </div> : <Empty reason={market === null ? "La grabación no aporta un registro de mercado." : "No se registraron compras ni ventas."} />}
    <Method><p>Recuento observado de comandos de compra y venta. Nuestro motor actual no puede reconstruir el saldo de recursos de forma fiable a partir de la grabación.</p></Method>
  </ChartBlock>;
}

export function Economy() {
  const { match } = useMatch();
  return <Section title="Economía">
    <InvestmentBlock />
    <p className="section-note">Las órdenes emitidas no indican cuántas unidades se produjeron.</p>
    <div className="blocks">
      <OrderChart title="Aldeanos pedidos" series={match.economy.villager_series} />
      <OrderChart title="Casas ordenadas" series={match.economy.house_series} />
      <IdleTC /><Market />
    </div>
  </Section>;
}

function UnitComposition() {
  const { match, players } = useMatch();
  const units = match.military.units;
  const maximum = Math.max(1, ...units.map((row) => Math.max(row.ordered_total, row.ordered_per_building)));
  return <ChartBlock title="Composición militar" caption="Unidades pedidas por jugador y por botón de producción."
    evidence={units.length ? "reconstructed" : "unknown"}>
    {units.length ? <div className="composition">
      {players.map((player) => {
        const rows = units.filter((row) => row.player === player.number)
          .sort((a, b) => b.ordered_total - a.ordered_total || (a.unit ?? "").localeCompare(b.unit ?? ""));
        return <div key={player.number}>
          <h3><PlayerKey player={player} /></h3>
          {rows.length ? <ul>{rows.map((row) => <li key={row.unit ?? ""} className="unit-row"
            title={`Reconstruido · Primera orden ${clock(row.first_order_s)} · total: ${row.ordered_total} · por edificio: ${row.ordered_per_building}`}>
            <div><span className="unit-label"><UnitIcon name={row.unit} />{row.unit ?? "— unidad sin identificar"}</span>
              <strong>{amountText(row.ordered_total, row.ordered_per_building)}</strong></div>
            <Bar value={row.ordered_total} maximum={maximum} alternate={row.ordered_per_building} color={player.color} />
          </li>)}</ul> : <Empty reason="Sin órdenes militares registradas para este participante." />}
        </div>;
      })}
    </div> : <Empty reason="No se registraron órdenes militares disponibles para el análisis." />}
    {units.some((u) => u.ordered_total !== u.ordered_per_building) && <p className="caption">La extensión tenue indica la lectura por edificio.</p>}
    <Method><p>Se suman cantidades de órdenes bajo el botón base, incluidas sus mejoras. Por ejemplo, Militia incluye Man-at-Arms. Las dos lecturas de amount siguen sin verificar.</p></Method>
  </ChartBlock>;
}

function TechMilestones() {
  const { match, players } = useMatch();
  const techs = [...match.military.techs].sort((a, b) => a.t_s - b.t_s);
  const milestones = (military: boolean) => players.map((p) => {
    const rows = techs.filter((row) => row.player === p.number && row.is_military === military);
    return <div className="milestone-lane" key={p.number}>
      <h3><PlayerKey player={p} /></h3>
      {rows.length ? <ol style={{ borderColor: p.color }}>
        {rows.map((row, i) => <li key={i} title="Observado · Instante de la orden de investigación">
          <OrderIcon kind="research" name={row.tech} /><time>{clock(row.t_s)}</time><span>{row.tech}</span>
        </li>)}
      </ol> : <Empty reason="Sin órdenes de este tipo para el participante." />}
    </div>;
  });
  return <ChartBlock title="Mejoras ordenadas" caption="Hitos de investigación militar por participante, en orden temporal."
    evidence={techs.some((r) => r.is_military) ? "observed" : "unknown"}>
    {milestones(true)}
    <Detail label="Otras tecnologías">{milestones(false)}</Detail>
    <Method><p>Se muestra el momento observado de la orden. Las llegadas a edad se consultan en el timeline.</p></Method>
  </ChartBlock>;
}

export function Military() {
  const { match } = useMatch();
  const unavailable = match.limitations.filter((item) => item.code !== "idle_tc");
  return <Section title="Militar">
    <p className="section-note">Unidades pedidas. El botón base incluye sus mejoras (por ejemplo, Militia incluye Man-at-Arms).</p>
    <div className="blocks">
      <UnitComposition /><OrderChart title="Acumulado militar" series={match.military.series} /><TechMilestones />
      <InvestmentBlock military />
      <section className="analysis-block limitations"><h2>No se puede saber desde el replay</h2>
        <p>Kills, bajas, valor del ejército, daño, tiempo housed y recursos.</p>
        {unavailable.map((item) => <p key={item.code}>{item.text}</p>)}
      </section>
    </div>
  </Section>;
}

export function TimelinePage() {
  return <Section title="Timeline"><Timeline interactive /></Section>;
}

export function Activity() {
  const { match, players } = useMatch();
  const { activity } = match;
  return <Section title="Actividad">
    <div className="blocks">
      <SeriesChart title="Comandos por minuto" caption="Comandos registrados en cada minuto completo de juego."
        evidence="observed" empty="No hay un registro de minutos completos." note="El eje ubica cada recuento en el inicio de su minuto. Se excluye el minuto final parcial."
        points={activity.per_minute.map((row) => ({ player: row.player, minute: row.minute, total: row.commands }))} />
      <section className="analysis-block">
        <h2>Promedio de comandos <span className="caption">No es eAPM</span></h2>
        <div className="activity-stats">{players.map((player) => <div key={player.number}>
          <PlayerKey player={player} /><Metric data={activity.commands_per_min[player.number]} />
        </div>)}</div>
        <Method><p>Comandos registrados por minuto de partida. Incluye los comandos presentes en el registro sin estimar su efectividad.</p></Method>
        <Detail label="Recuento por tipo">{activity.by_type.length ? <Table columns={["Participante", "Tipo", "Comandos"]}>
          {activity.by_type.map((row, i) => <tr key={i}><td>{players.find((p) => p.number === row.player)?.label}</td>
            <td>{row.action}</td><td>{row.n} <EvidenceMark evidence={row.evidence} /></td></tr>)}
        </Table> : <Empty reason="No hay recuentos por tipo." />}</Detail>
      </section>
    </div>
  </Section>;
}

function numberMetric(value: number | null, evidence: MetricData["evidence"] = "estimated", unit: string | null = null): MetricData {
  return { value, evidence: value === null ? "unknown" : evidence, unit, note: null };
}

export function Technical() {
  const { match, players } = useMatch();
  const { technical } = match;
  const names = new Map(players.map((p) => [p.number, p.label]));
  const idleVersion = Math.max(1, ...match.idle_tc.map((row) => row.algorithm_version ?? 1));
  const idleRows = match.idle_tc.filter((row) => (row.algorithm_version ?? 1) === idleVersion);
  const baseIdle = new Map(idleRows.map((row) => [`${row.player}-${row.age}`, row.idle_s]));
  const idleSensitivity = technical.idle_sensitivity.filter((row) => (row.algorithm_version ?? 1) === idleVersion
    && baseIdle.has(`${row.player}-${row.age}`));
  const source = [["Contrato", match.contract_version], ["Motor", technical.engine], ["Esquema de resultado", technical.result_schema],
    ["Parser", technical.parser], ["Parser de cabecera", technical.header_parser], ["Catálogo", technical.refdata]];
  const inconsistencies = match.age_ups.flatMap((row) => {
    const wait = row.queue_wait_s.value;
    if (typeof wait !== "number" || wait >= 0 || !presentMetric(row.queue_wait_s).available) return [];
    return [`${names.get(row.player)} · ${ageNames[row.age]}: llegada antes del tiempo nominal.`];
  });
  return <Section title="Técnica">
    <div className="blocks">
      <ChartBlock title="Sensibilidad de Idle TC"
        caption="Estimación base y con exponente 0,8 para las órdenes por lote. Escala por participante."
        evidence={idleSensitivity.length ? "estimated" : "unknown"}>
        {idleRows.length > 0 && <IdleTCVersion version={idleVersion} stale={idleRows[0].stale ?? (idleVersion === 1)} />}
        {idleSensitivity.length ? <>
          <p className="caption">Barra superior · base. Barra inferior tenue · exponente 0,8. Valores en TC-segundos.</p>
          {players.map((player) => {
            const rows = idleSensitivity.filter((r) => r.player === player.number);
            const baseline = (age: keyof typeof ageNames) => baseIdle.get(`${player.number}-${age}`);
            const maximum = Math.max(1, ...rows.flatMap((row) => {
              const base = baseline(row.age);
              return [row.idle_s, base && presentMetric(base).available && typeof base.value === "number" ? base.value : 0];
            }));
            return <div key={player.number} className="bar-list sensitivity">
              <h3><PlayerKey player={player} /></h3>
              {rows.length ? rows.map((row, i) => {
                const base = baseline(row.age);
                return <div className="bar-group" key={i}>
                  <h3>{ageNames[row.age]}</h3>
                  <div className="bar-row">
                    <span>Base</span>
                    {base && typeof base.value === "number" && presentMetric(base).available &&
                      <Bar value={base.value} maximum={maximum} color={player.color} />}
                    <Metric data={base && { ...base, unit: null }} />
                  </div>
                  <div className="bar-row sensitivity-alternate">
                    <span>Exp. 0,8</span>
                    <Bar value={row.idle_s} maximum={maximum} color={player.color} />
                    <Metric data={numberMetric(row.idle_s, row.evidence)} />
                  </div>
                </div>;
              }) : <Empty reason="Sin escenario alternativo para este participante." />}
            </div>;
          })}
          <Detail label="Parámetros de sensibilidad">
            {idleSensitivity.map((row, i) => <details key={i} className="method">
              <summary>{names.get(row.player)} · {ageNames[row.age]}</summary>
              <dl className="technical-facts">{([
                ["Idle entre órdenes", row.idle_inner_s, "TC-segundos"], ["Idle al final", row.idle_tail_s, "TC-segundos"],
                ["Centros urbanos", row.n_tcs, null], ["Órdenes a varios TC", row.multi_target_orders, null],
                ["Órdenes de duración desconocida", row.unknown_tc_orders, null], ["Corrección de cola", row.queue_resync_phantom_s, "s"],
                ["Velocidad", row.speed, null],
              ] as const).map(([label, value, unit]) => <div key={label}><dt>{label}</dt>
                <dd><Metric data={numberMetric(value, row.evidence, unit)} /></dd></div>)}</dl>
            </details>)}
          </Detail>
        </> : <Empty reason="El análisis no incluye filas de sensibilidad para esta grabación." />}
        <Method><p>El exponente alternativo explora cuánto cambia el modelo al variar la duración supuesta de una cola por lote.</p></Method>
      </ChartBlock>
      <section className="analysis-block"><h2>Contexto de la partida</h2>
        {match.result.note && <p data-evidence={match.result.evidence}>{match.result.note}</p>}
        {match.coach.summary[0]?.detail && <p data-evidence={match.coach.summary[0].evidence}>{match.coach.summary[0].detail}</p>}
        <dl className="technical-facts">{players.map((player) => <div key={player.number}>
          <dt><PlayerKey player={player} /> · Rating</dt><dd><Metric data={player.rating} /></dd>
        </div>)}</dl>
      </section>
      <section className="analysis-block"><h2>Procedencia</h2>
        <dl className="technical-facts">
          {source.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
          <div><dt>Build</dt><dd><Metric data={match.header.game_build} /></dd></div>
          <div><dt>Versión de guardado</dt><dd><Metric data={match.header.save_version} /></dd></div>
          <div><dt>Versión de cabecera</dt><dd><Metric data={match.header.game_version} /></dd></div>
        </dl>
      </section>
      <section className="analysis-block"><h2>Avances de edad</h2>
        {match.age_ups.length ? <>
          <div className="milestone-lane">{players.map((p) => <div key={p.number}>
            <h3><PlayerKey player={p} /></h3>
            <div className="technical-ages">{match.age_ups.filter((r) => r.player === p.number).map((r) =>
              <span key={r.age}>{ageNames[r.age]} <Metric data={r.arrival_s} /></span>)}</div>
          </div>)}</div>
          <Detail label="Orden, cola y velocidad">
            <Table columns={["Participante y edad", "Orden", "Inicio efectivo", "Llegada", "Espera", "Velocidad"]}>
              {match.age_ups.map((r, i) => <tr key={i}><th scope="row">{names.get(r.player)} · {ageNames[r.age]}</th>
                <td><Metric data={r.order_s} /></td><td><Metric data={r.effective_start_s} /></td><td><Metric data={r.arrival_s} /></td>
                <td><Metric data={{ ...r.queue_wait_s, unit: "segundos" }} /></td><td><Metric data={r.implied_speed} /></td></tr>)}
            </Table>
          </Detail>
        </> : <Empty reason={match.age_ups_note ?? "Sin llegadas registradas."} />}
        <Method><p>La espera en cola y la velocidad implícita dependen de los tiempos nominales del modelo.</p></Method>
        <h3>Incoherencias</h3>
        {inconsistencies.length ? <>
          <ul>{inconsistencies.map((note) => <li key={note}>{note}</li>)}</ul>
          <p className="caption">Una espera negativa indica una diferencia con el tiempo nominal del avance.</p>
        </> : <p className="caption">{match.age_ups.some((r) => presentMetric(r.queue_wait_s).available)
          ? "Sin esperas negativas en los avances con espera calculada." : "— Espera en cola no disponible."}</p>}
      </section>
    </div>
  </Section>;
}
