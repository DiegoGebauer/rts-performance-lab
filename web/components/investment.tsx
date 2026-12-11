"use client";

import { useState } from "react";
import {
  ageRows, categories, coveragePercent, defaultParticipant, investmentMessage, investmentNumber,
  methodTotals, resources, resourceValue, type Investment, type InvestmentParticipant,
  type InvestmentPoint, type InvestmentView, type Resource, type Resources,
} from "../lib/investment";
import { Bar, ChartBlock } from "./charts";
import { Detail } from "./events";
import { LocalIcon } from "./local-icon";
import { playerCiv, PlayerKey, useMatch } from "./match";
import { MetricChart } from "./obsidian/metric-chart";
import { Empty, EvidenceMark, Method } from "./metric";
import { Button, Table } from "./ui";

const economyNote = "Coste base de lo que se ordenó. No es lo gastado ni lo producido.";
const militaryNote = "Coste base de las unidades militares ordenadas. No es el valor del ejército vivo, ni la producción efectiva, ni el daño causado.";
const resourceLabels = resources.map(([, label]) => label);
const color = (resource: Resource) => resource === "gold" ? "var(--gold-res)" : `var(--${resource})`;
const seconds = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 3 });

function ResourceNumber({ value }: { value: number | null }) {
  return value === null
    ? <span className="muted" title="Dato no disponible"><span aria-hidden="true">—</span><span className="sr-only">Dato no disponible</span></span>
    : investmentNumber(value);
}

function ResourceCells({ values, partial, maximum }: { values?: Resources; partial: boolean; maximum?: number }) {
  return resources.map(([resource]) => {
    const value = resourceValue(values?.[resource], partial);
    return <td key={resource}>
      <ResourceNumber value={value} />
      {value !== null && maximum !== undefined && <Bar value={value} maximum={maximum} color="var(--muted)" />}
    </td>;
  });
}

function ResourceStrip({ view, partial }: { view: InvestmentView; partial: boolean }) {
  return <>
    <dl className="investment-resources">
      {resources.map(([resource, label]) => {
        const total = view.total[resource];
        return <div className="investment-resource" key={resource}>
          <dt><LocalIcon category="ui" name={resource}
            fallback={<span className="investment-dot" style={{ backgroundColor: color(resource) }} />} />{label}</dt>
          <dd>
            <strong className="investment-amount"><ResourceNumber value={resourceValue(total, partial)} /></strong>
            <div className="investment-segments" aria-hidden="true">
              {total > 0 && categories.map(([category, name]) => {
                const amount = view.by_category[category]?.[resource];
                return amount > 0 && <span key={category} data-category={category}
                  title={`${name} · ${investmentNumber(amount)} ${label}`}
                  style={{ width: `${100 * amount / total}%`, backgroundColor: "var(--muted)" }} />;
              })}
            </div>
          </dd>
        </div>;
      })}
    </dl>
    <ul className="investment-key" aria-label="Categories">
      {categories.map(([category, label]) => <li key={category}><i data-category={category} aria-hidden="true" />{label}</li>)}
    </ul>
  </>;
}

function CumulativeInvestment({ timeline, partial, duration, military, selected }: {
  timeline: InvestmentPoint[]; partial: boolean; duration: number | null; military: boolean; selected: number;
}) {
  const { match, players, pair } = useMatch();
  const caption = "Los escalones marcan los momentos en que se valoraron órdenes.";
  if (!timeline.length) return <ChartBlock title="Cumulative investment" caption={caption}>
    <Empty reason="Sin órdenes valoradas para el gráfico." />
  </ChartBlock>;
  const chartPlayers = players.map((player) => ({
    id: player.number, name: player.label, color: player.color, civ: playerCiv(player),
    muted: !match.header.duel_confirmed && !!pair && !pair.includes(player.number),
  }));
  const metrics = resources.map(([resource, label]) => ({
    id: resource, label, evidence: "estimated" as const,
    samples: Object.fromEntries(match.investment.participants.map((entry) => {
      const view = entry.views?.principal;
      const points = military ? view?.timeline_by_category.military_unit : view?.timeline;
      const samples = (points ?? []).map((point) => ({
        seconds: point.t_s, value: resourceValue(point[resource], entry.coverage.partial),
      }));
      if (!entry.coverage.partial && samples.length > 0 && samples[0].seconds > 0) samples.unshift({ seconds: 0, value: 0 });
      const last = samples.at(-1);
      if (last && duration !== null && last.seconds < duration) samples.push({ ...last, seconds: duration });
      return [entry.player, samples];
    })),
  }));
  return <>
    <MetricChart key={military ? "military" : "economy"} title="Cumulative investment" players={chartPlayers}
      metrics={metrics} duration={duration} />
    <p className="caption">{caption}</p>
    <Detail label={`All resource values · ${players.find((p) => p.number === selected)?.label ?? ""}`}>
      <Table columns={["Time (s)", ...resourceLabels]}>
        {timeline.map((point) => <tr key={point.t_s}>
          <th scope="row">{seconds.format(point.t_s)}</th><ResourceCells values={point} partial={partial} />
        </tr>)}
      </Table>
    </Detail>
  </>;
}

function ByAge({ view, partial, military }: { view: InvestmentView; partial: boolean; military: boolean }) {
  const rows = ageRows(view, military ? "military_unit" : undefined);
  const maximum = Math.max(1, ...rows.flatMap(({ values }) => resources.map(([resource]) => values?.[resource] ?? 0)));
  return <section className="investment-table">
    <h3>Investment by age</h3>
    <Table columns={["Age", ...resourceLabels]}>
      {rows.map(({ label, values }) => <tr key={label}><th scope="row">{label}</th>
        <ResourceCells values={values} partial={partial} maximum={maximum} /></tr>)}
    </Table>
  </section>;
}

function ByCategory({ view, partial }: { view: InvestmentView; partial: boolean }) {
  return <section className="investment-table">
    <h3>Where each resource went</h3>
    <Table columns={["Category", ...resourceLabels]}>
      {categories.map(([category, label]) => <tr key={category}><th scope="row">
        <span className="unit-label">{label}</span>
      </th><ResourceCells values={view.by_category[category]} partial={partial} /></tr>)}
    </Table>
  </section>;
}

function ParticipantsCompared({ investment }: { investment: Investment }) {
  const { players } = useMatch();
  const rows = players.map((player) => ({
    player, entry: investment.participants.find((item) => item.player === player.number),
  }));
  const maximum = Math.max(1, ...rows.flatMap(({ entry }) =>
    resources.map(([resource]) => entry?.views?.principal.total[resource] ?? 0)));
  return <section className="investment-table">
    <h3>Participants compared</h3>
    <Table columns={["Participant", ...resourceLabels]}>
      {rows.map(({ player, entry }) => <tr key={player.number}>
        <th scope="row"><PlayerKey player={player} /></th>
        <ResourceCells values={entry?.views?.principal.total} partial={entry?.coverage.partial ?? false} maximum={maximum} />
      </tr>)}
    </Table>
  </section>;
}

function InvestmentMethod({ player, provenance }: {
  player: InvestmentParticipant; provenance: NonNullable<Investment["provenance"]>;
}) {
  if (!player.views) return null;
  const { raw, sensitivity } = methodTotals(player.views);
  const { orders, coverage } = player;
  const kindLabels = [["unit", "Units"], ["building", "Buildings"], ["tech", "Technologies"]] as const;

  return <Method>
    <ul>{provenance.notes.map((note) => <li key={note}>{note}</li>)}</ul>
    <dl className="investment-method-facts">
      <div><dt>catalog_id</dt><dd>{provenance.catalog_id}</dd></div>
      <div><dt>algorithm_version</dt><dd>{investmentNumber(provenance.algorithm_version)}</dd></div>
      <div><dt>modifiers_applied</dt><dd>{String(provenance.modifiers_applied)}</dd></div>
    </dl>
    <h3>Raw orders</h3>
    <p>{investmentNumber(orders.raw)} órdenes brutas · {investmentNumber(orders.deduplicated)} deduplicadas.</p>
    <p>{investmentNumber(orders.repeated_building)} órdenes de edificios repetidas · {investmentNumber(orders.repeated_tech)} de tecnologías repetidas · {investmentNumber(orders.multi_building_unit_orders)} de unidades dirigidas a varios edificios.</p>
    <Table columns={resourceLabels}><tr><ResourceCells values={raw} partial={coverage.partial} /></tr></Table>
    <h3>Sensitivity scenario: amount × buildings</h3>
    <p>Escenario alternativo de sensibilidad: no es un máximo demostrado ni forma un intervalo con la cifra principal.</p>
    <Table columns={resourceLabels}><tr><ResourceCells values={sensitivity} partial={coverage.partial} /></tr></Table>
    <h3>Coverage</h3>
    <Table columns={["Type", "Orders", "Valued", "Excluded"]}>
      {kindLabels.map(([kind, label]) => {
        const counts = coverage.by_kind[kind];
        return <tr key={kind}><th scope="row">{label}</th><td>{investmentNumber(counts.orders)}</td>
          <td>{investmentNumber(counts.valued)}</td><td>
            {Object.entries(counts.excluded).map(([reason, count]) =>
              <div key={reason}>{reason} · {investmentNumber(count)}</div>)}
            {!Object.keys(counts.excluded).length && "—"}
          </td></tr>;
      })}
    </Table>
    {coverage.unknown_ids.length > 0 && <p>Unknown IDs · {coverage.unknown_ids.map(({ kind, id }) =>
      `${kind} ${id === null ? "—" : String(id)}`).join(", ")}</p>}
  </Method>;
}

export function InvestmentBlock({ military = false }: { military?: boolean }) {
  const { match, players } = useMatch();
  const investment = match.investment;
  const [selection, setSelection] = useState<number>();
  const selected = selection ?? defaultParticipant(players, match.identity.me);
  const entry = investment.participants.find((player) => player.player === selected);
  const principal = entry?.views?.principal;
  const partial = entry?.coverage.partial ?? false;
  const percentage = coveragePercent(entry?.coverage.ratio ?? null);
  const message = investmentMessage(investment);
  const duration = match.header.duration_s.value;

  return <section className="analysis-block investment-block"
    aria-label={military ? "Military investment" : "Nominal Investment"}>
    <h2>{military ? "Military investment — Estimated" : investment.label}</h2>
    {military && <p>{militaryNote} <EvidenceMark evidence="estimated" /></p>}
    {message ? <>
      <Empty reason={message} />
      {investment.status === "no_catalog" && <div className="caption">
        <p>Recorded orders</p>
        <ul aria-label="Recorded orders">
          {players.map((player) => {
            const orders = investment.participants.find((item) => item.player === player.number)?.orders;
            return <li key={player.number}>
              <PlayerKey player={player} /> · {orders ? investmentNumber(orders.raw) : "Dato no disponible"}
            </li>;
          })}
        </ul>
      </div>}
    </> : <>
      <div className="investment-players" role="group" aria-label="Participant">
        {players.map((player) => <Button className="compact" key={player.number} type="button"
          aria-pressed={selected === player.number} onClick={() => setSelection(player.number)}>
          <PlayerKey player={player} />
        </Button>)}
      </div>
      {entry && principal ? <>
        {!military && <>
          <ResourceStrip view={principal} partial={partial} />
          <p>{economyNote} <EvidenceMark evidence="estimated" /></p>
        </>}
        {partial && percentage !== null &&
          <p className="notice investment-coverage">Parcial: {percentage} de las órdenes tienen coste conocido</p>}
        {military && !principal.timeline_by_category.military_unit.length
          ? <Empty reason="Sin órdenes militares valoradas" /> : <>
            <CumulativeInvestment timeline={military ? principal.timeline_by_category.military_unit : principal.timeline}
              partial={partial} duration={typeof duration === "number" ? duration : null} military={military} selected={entry.player} />
            <div className="investment-breakdown" data-military={military}>
              <ByAge view={principal} partial={partial} military={military} />
              {!military && <ByCategory view={principal} partial={partial} />}
            </div>
          </>}
        {!military && <>
          {players.length > 1 && <ParticipantsCompared investment={investment} />}
          {investment.provenance && <InvestmentMethod player={entry} provenance={investment.provenance} />}
        </>}
      </> : <Empty reason="Sin datos de inversión para este participante." />}
    </>}
  </section>;
}
