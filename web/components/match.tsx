import Link from "next/link";
import type { MatchAnalysis } from "../lib/api";
import { ages, modeLabel } from "../lib/match-labels";
import { IdleTC } from "./idle-tc";
import { Metric } from "./metric";
import { Card, Table } from "./ui";

const kinds = { build: "Construcción", research: "Investigación", train: "Entrenamiento" };
const ordersNote = "órdenes emitidas, no unidades producidas";
const suppressedLabels = new Map([
  ["civ", "Civilizaciones"],
  ["map", "Mapa"],
  ["game_build", "Build del juego"],
  ["age_ups.order_s", "Orden de avance de edad"],
  ["age_ups.effective_start_s", "Inicio efectivo del avance de edad"],
  ["production", "Órdenes de aldeanos y casas"],
  ["idle_tc", "Idle TC"],
  ["build_order", "Build order"],
]);

function MatchHeader({ match }: { match: MatchAnalysis }) {
  const { compatibility, completeness, header } = match;
  const complete = completeness.state === "complete";
  const reasons = complete ? [] : [...new Set(completeness.reasons)].filter((reason) => reason !== completeness.label);
  const shown = new Set([completeness.label, ...reasons]);
  const compatibilityNotes = [...new Set([
    ...compatibility.suppressed.map(({ reason }) => reason),
    ...compatibility.notes,
  ])].filter((note) => !shown.has(note));
  const warnings = [...new Set(match.warnings)].filter((warning) =>
    !shown.has(warning) && !compatibilityNotes.includes(warning),
  );
  return (
    <header className="match-header">
      <Link className="back-link" href="/">Subir otra grabación</Link>
      <h1>Análisis de la partida</h1>
      {complete ? (
        <p className="completion">{completeness.label}</p>
      ) : (
        <section className="notice" aria-labelledby="completeness-title">
          <h2 id="completeness-title">{completeness.label}</h2>
          {reasons.length > 0 && <ul>{reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
        </section>
      )}
      {compatibility.catalog === "validated" ? (
        <>
          <p className="compatibility">Catálogo validado para esta versión.</p>
          {compatibilityNotes.map((note) => <p key={note} className="muted">{note}</p>)}
        </>
      ) : (
        <section className="notice" aria-labelledby="compatibility-title">
          <h2 id="compatibility-title">Versión sin validar</h2>
          {compatibilityNotes.map((note) => <p key={note}>{note}</p>)}
          {compatibility.suppressed.length > 0 && (
            <ul>
              {compatibility.suppressed.map(({ field }) => (
                <li key={field}>{suppressedLabels.get(field) ?? field}</li>
              ))}
            </ul>
          )}
          {compatibility.notes.length === 0 && compatibility.suppressed.length === 0 && (
            <p>La API carece de un catálogo validado para esta versión.</p>
          )}
        </section>
      )}
      {warnings.length > 0 && (
        <ul className="match-warnings">{warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
      )}
      <dl className="match-facts">
        <div><dt>Modo</dt><dd><Metric data={{ ...header.mode, value: modeLabel(header.mode.value) }} /></dd></div>
        <div><dt>Mapa</dt><dd><Metric data={header.map} /></dd></div>
        <div><dt>Duración</dt><dd><Metric data={header.duration_s} /></dd></div>
        <div><dt>Build</dt><dd><Metric data={header.game_build} /></dd></div>
      </dl>
    </header>
  );
}

export function Match({ match }: { match: MatchAnalysis }) {
  const aliases = Object.fromEntries(match.players.map((player) => [player.number, player.alias]));
  return (
    <>
      <MatchHeader match={match} />
      <div className="blocks" data-testid="analysis-blocks">
        <Card title="Participantes">
          {match.players.length === 0 ? <p className="muted">No disponible para esta grabación.</p> : (
            <Table columns={["Participante", "Civilización", "Rating"]}>
              {match.players.map((player) => (
                <tr key={player.number}>
                  <th scope="row">{player.alias}</th>
                  <td className="civilization"><Metric data={player.civ} /></td>
                  <td><Metric data={player.rating} /></td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
        <Card title="Llegadas a cada edad">
          {match.age_ups_note && <p className="muted">{match.age_ups_note}</p>}
          {match.age_ups_status === "available" && match.age_ups.length > 0 && (
            <Table columns={["Participante y edad", "Llegada"]}>
              {match.age_ups.map((row) => (
                <tr key={`${row.player}-${row.age}`}>
                  <th scope="row">
                    <span className="row-player">{aliases[row.player]}</span>
                    <span className="age-label">{ages[row.age]}</span>
                  </th>
                  <td><Metric data={row.arrival_s} /></td>
                </tr>
              ))}
            </Table>
          )}
          {match.age_ups.length === 0 && !match.age_ups_note && <p className="muted">No disponible para esta grabación.</p>}
        </Card>
        <Card title="Órdenes de aldeanos y casas">
          <p className="muted">{ordersNote}</p>
          {match.production.length === 0 ? <p className="muted">No disponible para esta grabación.</p> : (
            <Table columns={["Participante y edad", "Aldeanos", "Casas"]}>
              {match.production.map((row) => (
                <ProductionRows key={row.player} row={row} alias={aliases[row.player]} />
              ))}
            </Table>
          )}
        </Card>
        <IdleTC rows={match.idle_tc} aliases={aliases} />
        <Card title="Build order resumido">
          {match.build_order_truncated && <p className="notice">Build order truncado. El análisis solo incluye las primeras órdenes del resumen.</p>}
          {match.build_order.length === 0 ? <p className="muted">No disponible para esta grabación.</p> : (
            <Table columns={["Participante y tipo", "Tiempo", "Orden"]}>
              {match.build_order.map((event, index) => (
                <tr key={index}>
                  <th scope="row">
                    <span className="row-player">{aliases[event.player]}</span>
                    <span className="row-note">{kinds[event.kind]}</span>
                  </th>
                  <td><Metric data={event.t_s} /></td>
                  <td><Metric data={event.what} /></td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      </div>
    </>
  );
}

function OrderMetric({ data }: { data: MatchAnalysis["production"][number]["villager_orders"] }) {
  return <Metric data={data.note === ordersNote ? { ...data, note: null } : data} />;
}

function ProductionRows({ row, alias }: { row: MatchAnalysis["production"][number]; alias: string }) {
  return (
    <>
      <tr>
        <th scope="row"><span className="row-player">{alias}</span>Total</th>
        <td><OrderMetric data={row.villager_orders} /></td>
        <td><OrderMetric data={row.house_orders} /></td>
      </tr>
      {row.by_age?.map((age) => (
        <tr key={age.age}>
          <th scope="row"><span className="row-player">{alias}</span><span className="age-label">{ages[age.age]}</span></th>
          <td><OrderMetric data={age.villager_orders} /></td>
          <td><OrderMetric data={age.house_orders} /></td>
        </tr>
      ))}
    </>
  );
}
