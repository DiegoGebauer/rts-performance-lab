"use client";

import { economicTimings, partitionEconomicTechs } from "../../lib/economic-timings";
import { categories, resourceValue, resources, type Resource } from "../../lib/investment";
import { ProductionOrders } from "./production-orders";
import { ageMessages, categoryMessages, economicTimingText as timingText, en, eventNameMessage, formatNumber, formatTime, productionText, signalMessage, versusMessage } from "../../lib/messages/en";
import { netByUnit, productionCount, sumNet } from "../../lib/net-orders";
import { useProduction } from "../../lib/use-production";
import { LocalIcon } from "../local-icon";
import { EvidenceTag, Methodology, Panel, PlayerKey } from "./index";
import { ComparisonTable, PairedBars, type ComparisonRow } from "./comparisons";
import { MetricChart, type ChartMetric } from "./metric-chart";
import { DataTable, Datum, DetailPanel, MetricValue, ageKeys, numeric, totalResources, useReviewData, type Schema } from "./match-data";

const categoryRows = categories;
const resourceKeys = resources.map(([id]) => id);
const resourceHeadings = resourceKeys.map((id) => en[id]);

function ResourceKey({ resource }: { resource: Resource }) {
  return <span className="resource-key" data-resource={resource}>
    <LocalIcon category="ui" name={en[resource]} size={16} fallback={<i aria-hidden="true" />} />{en[resource]}
  </span>;
}

type ResourceKey = Resource | "total";

function amount(values: Schema["Resources"] | undefined, key: ResourceKey, partial: boolean) {
  return resourceValue(values && (key === "total" ? totalResources(values) : values[key]), partial);
}

function cells(values: Schema["Resources"] | undefined, partial: boolean) {
  return resourceKeys.map((key) => <Datum key={key} value={amount(values, key, partial)} evidence="estimated" />);
}

export function InvestmentDetails({ military = false }: { military?: boolean }) {
  const { match, all, visible } = useReviewData();
  const players = military ? visible : all;
  const entries = players.flatMap((player) => {
    const entry = match.investment.participants.find((row) => row.player === player.id);
    return entry ? [{ player, entry }] : [];
  });
  if (match.investment.status !== "ready") return <p className="empty">
    {match.investment.status === "no_catalog" ? en.catalogMissing : en.investUnavailable}
  </p>;

  return <>
    {/* How does nominal investment break down by age? */}
    <details className="method"><summary>{en.perAge}</summary>
      <DataTable label={en.perAge} headings={[en.participant, en.age, ...resourceHeadings, en.total]}
        rows={entries.flatMap(({ player, entry }) => Object.keys(ageMessages).flatMap((age) => {
          const principal = entry.views?.principal;
          const values = military ? principal?.by_age_category[age]?.military_unit : principal?.by_age[age];
          return values ? [[player.name, ageMessages[age as keyof typeof ageMessages], ...cells(values, entry.coverage.partial),
            <Datum key="total" value={amount(values, "total", entry.coverage.partial)} evidence="estimated" />]] : [];
        }))} />
    </details>
    {/* What did each participant’s valuation include? */}
    {!military && <details className="method"><summary>{en.allParticipants}</summary>
      <DataTable label={en.allParticipants} headings={[en.participant, ...resourceHeadings, en.total, en.coverage]}
        rows={entries.map(({ player, entry }) => {
          const values = entry.views?.principal.total;
          return [player.name, ...cells(values, entry.coverage.partial),
            <Datum key="total" value={amount(values, "total", entry.coverage.partial)} evidence="estimated" />,
            <Coverage key="coverage" entry={entry} />];
        })} />
    </details>}
    {/* Which resources went into each category, or when did military orders incur nominal costs? */}
    <details className="method"><summary>{military ? en.resourceSamples : en.resourceBreakdown}</summary>
      <DataTable label={military ? en.resourceSamples : en.resourceBreakdown}
        headings={[en.participant, military ? en.time : en.categories, ...resourceHeadings]}
        rows={entries.flatMap(({ player, entry }) => {
          const view = entry.views?.principal;
          if (military) return (view?.timeline_by_category.military_unit ?? []).map((point) =>
            [player.name, formatTime(point.t_s), ...cells(point, entry.coverage.partial)]);
          return categoryRows.map(([key]) =>
            [player.name, categoryMessages[key], ...cells(view?.by_category[key], entry.coverage.partial)]);
        })} />
    </details>
  </>;
}

export function Coverage({ entry }: { entry: Schema["InvestmentParticipant"] }) {
  const { ratio, partial } = entry.coverage;
  return <span className="caption">{ratio == null ? "—" : `${formatNumber(ratio * 100)}%`}
    {partial && <> · {en.investPartial}</>} <EvidenceTag evidence={ratio == null ? "unknown" : "reconstructed"} />
  </span>;
}

export function InvestmentCoverage() {
  const { match, name } = useReviewData();
  const { participants } = match.investment;
  return <div className="detail-stack">{participants.map((entry) => {
    const { coverage, orders, views } = entry;
    return <details className="method" key={entry.player}>
      <summary>{name(entry.player)} · <Coverage entry={entry} /></summary>
      <dl className="fact-list">
        {([[en.raw, orders.raw], [en.deduplicated, orders.deduplicated], [en.repeatedTech, orders.repeated_tech],
          [en.repeatedBuilding, orders.repeated_building], [en.multiBuilding, orders.multi_building_unit_orders]] as const)
          .map(([label, value]) => <div key={label}><dt>{label}</dt><dd><Datum value={value} evidence="reconstructed" /></dd></div>)}
      </dl>
      <DataTable label={en.coverage} headings={[en.orderType, en.orders, en.valued, en.excluded]}
        rows={Object.entries(coverage.by_kind).map(([kind, stats]) => [signalMessage(kind),
          <Datum key="orders" value={stats.orders} evidence="reconstructed" />, <Datum key="valued" value={stats.valued} evidence="reconstructed" />,
          Object.entries(stats.excluded).map(([reason, count]) => <div key={reason}>{signalMessage(reason)} <Datum value={count} evidence="reconstructed" /></div>)])} />
      {coverage.unknown_ids.length > 0 && <p>{en.unknownIds} · {coverage.unknown_ids.map(({ kind, id }) =>
        `${signalMessage(kind)} ${id ?? "—"}`).join(", ")} <EvidenceTag evidence="reconstructed" /></p>}
      {views && <DataTable label={en.amountSensitivity} headings={[en.metric, ...resourceHeadings, en.total]}
        rows={([[en.rawScenario, views.raw_orders], [en.byBuilding, views.amount_per_building]] as const).map(([label, view]) =>
          [label, ...cells(view.total, coverage.partial), <Datum key="total" value={amount(view.total, "total", coverage.partial)} evidence="estimated" />])} />}
    </details>;
  })}{!participants.length && <p className="empty">{en.empty}</p>}</div>;
}

export function OrdersTable({ title, series }: { title: string; series: Schema["OrdersSeries"] }) {
  const { name } = useReviewData();
  return <DataTable label={title} headings={[en.participant, en.time, en.orders, en.byBuilding]}
    rows={series.points.map((point) => [name(point.player), formatTime(point.minute * 60),
      <Datum key="total" value={point.total} evidence={series.evidence} />,
      <Datum key="building" value={point.per_building} evidence={series.evidence} />])} />;
}

function EconomicTechnologyTimings() {
  const { match, all, pair, duel, name } = useReviewData();
  const complete = match.completeness.state === "complete" && match.header.header_validated;
  const { columns, comparison, rows: allRows } = economicTimings(match.military.techs, match.age_ups, all, pair, duel, complete);
  const { economic, other } = partitionEconomicTechs(allRows);
  const table = (rows: typeof economic, title: string) => rows.length > 0 && <DataTable label={title}
      headings={[timingText.technology, ...columns.map((player) => <PlayerKey key={player.id} player={player} showCiv />),
        ...(comparison ? [<span key="gap">{timingText.difference}
          <small className="comparison-note">{versusMessage(comparison[0].name, comparison[1].name)}</small>
        </span>] : [])]}
      rows={rows.map(({ tech, timings, absolute, relative }) => [
        eventNameMessage(tech),
        ...columns.map(({ id }) => {
          const timing = timings.get(id);
          if (!timing) return <span key={id} className="caption">{timingText.noOrder}</span>;
          const age = timing.age ? ageMessages[timing.age] : timingText.ageUnknown;
          return <span key={id}>
            <Datum value={timing.orderS} evidence="observed" time />
            <small className="comparison-note">{timing.afterArrivalS === null
              ? age : <Datum value={timingText.ageArrival(timing.afterArrivalS, age)} evidence="reconstructed" />}</small>
          </span>;
        }),
        ...(comparison ? [<div key="difference">
          {absolute ? <>
            <span>{timingText.absolute} · <Datum value={timingText.gap(absolute.seconds)} evidence="reconstructed" /></span>
            <small className="comparison-note">{absolute.earlier === null ? timingText.tie : timingText.earlier(name(absolute.earlier))}</small>
            {relative && <>
              <span>{timingText.relative} · <Datum value={timingText.gap(relative.seconds)} evidence="reconstructed" /></span>
              <small className="comparison-note">{relative.earlier === null ? timingText.relativeTie : timingText.earlierRelative(name(relative.earlier))}</small>
            </>}
          </> : "—"}
        </div>] : []),
      ])} />;
  const unavailable = !complete ? <p className="empty">{timingText.incomplete}</p> : null;
  return <>
    <Panel title={timingText.title} subtitle={economic.length ? timingText.firstOrder : undefined}>
      {economic.length ? table(economic, timingText.title) : unavailable ?? <p className="empty">{timingText.empty}</p>}
      <p className="caption">{timingText.availability}</p>
    </Panel>
    <Panel title={timingText.otherTitle} secondary={other.length === 0}>
      {other.length ? table(other, timingText.otherTitle)
        : unavailable ?? <p className="empty">{timingText.otherEmpty}</p>}
      <p className="caption">{timingText.otherNote}</p>
    </Panel>
  </>;
}

export function Economy() {
  const { id, match, all, visible, pair, duel, selectedPair, name } = useReviewData();
  const summary = useProduction(id)?.response.data.unit_orders;
  const investment = match.investment;
  const status = investment.status;
  const evidence = status === "ready" ? "estimated" : "unknown";
  const partial = new Map(investment.participants.map((entry) => [entry.player, entry.coverage.partial]));
  const canCompare = visible.every((player) => partial.get(player.id) === false);
  const metrics = ["total", ...resourceKeys] as const;
  const labels = { total: en.allResources, food: en.food, wood: en.wood, gold: en.gold, stone: en.stone };
  const chart: ChartMetric[] = metrics.map((key) => ({
    id: key, label: labels[key], evidence,
    samples: Object.fromEntries(investment.participants.map((entry) => [entry.player,
      entry.views?.principal.timeline.map((point) => ({
        seconds: point.t_s, value: amount(point, key, entry.coverage.partial),
      })) ?? []])),
  }));
  const resourcesRows: ComparisonRow[] = [...resourceKeys, "total" as const].map((key) => ({
    id: key, label: key === "total" ? en.total : <ResourceKey resource={key} />, evidence,
    comparable: canCompare,
    values: Object.fromEntries(investment.participants.map((entry) => [
      entry.player, amount(entry.views?.principal.total, key, entry.coverage.partial),
    ])),
  }));
  const categoryValues = categoryRows.map(([key]) => ({
    id: key, label: categoryMessages[key],
    values: Object.fromEntries(investment.participants.map((entry) => [
      entry.player, amount(entry.views?.principal.by_category[key], "total", entry.coverage.partial),
    ])),
  }));
  const tcs = match.timeline.filter((row) => row.kind === "build" && row.what === "Town Center");

  return <div className="obsidian-content review-layout economy-page" lang="en">
    {/* How much of each resource do the recorded orders represent? */}
    <Panel title={en.invested} subtitle={en.baseCosts}>
      {status === "ready" ? <>
        <ComparisonTable label={en.resource} players={all} rows={resourcesRows} pair={pair} duelConfirmed={duel} />
        {visible.some(({ id }) => partial.get(id)) && <p className="caption">{en.valuedSubtotal}</p>}
      </> : <>
        <p className="empty">{status === "no_catalog" ? en.catalogMissing : en.investUnavailable}</p>
        <DataTable label={en.orderSamples} headings={[en.participant, en.raw]}
          rows={visible.map((player) => [player.name, <Datum key="raw" evidence="reconstructed"
            value={investment.participants.find((entry) => entry.player === player.id)?.orders.raw} />])} />
      </>}
      <Methodology><p>{en.investMethod}</p></Methodology>
    </Panel>
    {/* When did each resource’s nominal investment accumulate? */}
    {status === "ready" && <div className="economy-chart"><MetricChart players={visible} metrics={chart}
      duration={numeric(match.header.duration_s)} /></div>}
    {/* Which categories account for the nominal investment? */}
    {status === "ready" && <Panel title={en.categories} secondary={!!selectedPair}>
      {selectedPair ? <PairedBars players={selectedPair} rows={categoryValues} evidence={investment.evidence} />
        : <ComparisonTable label={en.categories} players={all}
          rows={categoryValues.map((row) => ({ ...row, evidence }))} />}
    </Panel>}
    <EconomicTechnologyTimings />
    {summary && <Panel title={en.villagers} secondary>
      <div className="obsidian-columns">{visible.map((player) => {
        const participant = summary.participants.find((row) => row.player === player.id);
        const units = participant?.units.filter((unit) => unit.group === "villager") ?? [];
        const rows = netByUnit(participant);
        const counts = sumNet(units.map((unit) => rows.get(unit.unit_id)));
        const ordered = units.reduce<number | null>((total, unit) => {
          const value = productionCount(unit.ordered);
          return total === null || value === null ? null : total + value;
        }, units.length ? 0 : null);
        return <section key={player.id}>
          <h3><PlayerKey player={player} /></h3>
          <p className="caption">{productionText.villagers(ordered, counts?.net ?? null, counts?.upperBound ?? false)}
            {" "}<EvidenceTag evidence={ordered === null && counts?.net == null ? "unknown" : "reconstructed"} />
          </p>
        </section>;
      })}</div>
      <p className="caption">{productionText.experimental}</p>
    </Panel>}
    <ProductionOrders group="villager" />
    {/* How do raw orders, exclusions and alternative quantities affect valuation? */}
    <DetailPanel title={en.coverage}><InvestmentCoverage /><InvestmentDetails /></DetailPanel>
    {/* Which market commands were recorded? */}
    <DetailPanel title={en.market}>
      <DataTable label={en.market} headings={[en.participant, en.resource, en.bought, en.sold]}
        rows={Object.entries(match.economy.market ?? {}).flatMap(([id, market]) => [
          [name(Number(id)), en.total, <MetricValue key="buys" metric={market.buys} />, <MetricValue key="sells" metric={market.sells} />],
          ...resourceKeys.filter((key) => market.resources?.some((row) => row.resource === key)).map((key) => [
            name(Number(id)), en[key], <MetricValue key="buys" metric={market.resources?.find((r) => r.resource === key && r.kind === "buys")?.orders} />,
            <MetricValue key="sells" metric={market.resources?.find((r) => r.resource === key && r.kind === "sells")?.orders} />,
          ]),
        ])} />
    </DetailPanel>
    {/* When were extra Town Centers and houses ordered? */}
    <DetailPanel title={en.econOrders} wide>
      <DataTable label={en.townCenters} headings={[en.participant, en.orders, en.time, en.age]}
        rows={tcs.map((row) => [name(row.player), eventNameMessage(row.what!), <Datum key="time" value={row.t_s} evidence={row.evidence} time />, row.age])} />
      <DataTable label={en.houses} headings={[en.participant, en.age, en.houses]}
        rows={match.production.flatMap((row) => [[name(row.player), en.total, <MetricValue key="houses" metric={row.house_orders} />],
          ...ageKeys.map((age) => [name(row.player), age, <MetricValue key="houses" metric={row.by_age?.find((item) => item.age === age)?.house_orders} />])])} />
      <OrdersTable title={en.houseSeries} series={match.economy.house_series} />
    </DetailPanel>
  </div>;
}
