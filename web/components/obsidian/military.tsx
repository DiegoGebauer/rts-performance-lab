"use client";

import { useState } from "react";
import { resourceValue } from "../../lib/investment";
import { lineNet, netByUnit, netSeries, type NetCounts } from "../../lib/net-orders";
import { useProduction } from "../../lib/use-production";
import {
  availabilityMessage, counterNameMessage, en, eventNameMessage, findingMessage, formatNumber, formatTime,
  keyUpgradeNames, militaryLineMessage, orderedUpgradeMessage, orderSegmentLimit, orderSegmentMessage, orderSegmentTime, progressionUnavailableMessage, signalMessage,
  productionText, tech, unorderedUpgradesMessage, upgradeOrderCountMessage,
} from "../../lib/messages/en";
import { groupComposition, otherUpgrades, visibleSegments } from "../../lib/progression";
import { EvidenceTag, Panel, PlayerKey, UnitIcon, playerColor } from "./index";
import { LocalIcon } from "../local-icon";
import { ComparisonTable, type ComparisonRow } from "./comparisons";
import { Coverage, InvestmentDetails, OrdersTable } from "./economy";
import { DataTable, Datum, DetailPanel, numeric, totalResources, useReviewData } from "./match-data";
import { ProductionOrders } from "./production-orders";
import { MetricChart } from "./metric-chart";
import type { ChartPlayer } from "./comparisons";

const t = productionText;
const fullyCancelled = (counts?: NetCounts | null) => counts?.net === 0 && (counts.cancelled ?? 0) > 0;
const barGross = (ordered: number, counts?: NetCounts | null) =>
  counts?.net == null ? ordered : counts.ordered ?? counts.net;

function CompositionBar({ ordered, scale, color, counts }: {
  ordered: number; scale: number; color: string; counts?: NetCounts | null;
}) {
  const total = counts?.net ?? ordered;
  const gross = barGross(ordered, counts);
  return <div className="bar-track" aria-hidden="true">
    <i style={{ width: `${total / scale * 100}%`, backgroundColor: color }} />
    {gross > total && <i className="composition-cancelled" style={{ width: `${(gross - total) / scale * 100}%`, backgroundColor: color }} />}
  </div>;
}

function CompositionCounts({ counts }: { counts?: NetCounts | null }) {
  if (counts === undefined) return null;
  if (counts?.net == null) return <p className="caption">{t.netUnavailable}</p>;
  const cancelled = counts.cancelled === null || counts.ambiguous === null ? null : counts.cancelled - counts.ambiguous;
  return <p className="caption">{t.orderedAndCancelled(counts.ordered, cancelled)}
    {counts.removed ? <> · {t.removedCount(counts.removed)}</> : null}
    {" "}<EvidenceTag evidence="reconstructed" />
  </p>;
}

function MilitaryOrderChart({ series, players, duration }: {
  series: NonNullable<ReturnType<typeof netSeries>>; players: readonly ChartPlayer[]; duration: number | null;
}) {
  const times = [...new Set(series.flatMap(({ points }) => points.filter((point) => point.cancellation)
    .map(({ seconds }) => seconds)))].sort((a, b) => a - b);
  const bounds = series.flatMap(({ player, points }) => {
    const first = points.find(({ upperBound }) => upperBound);
    return first ? [{ player, seconds: first.seconds }] : [];
  });
  const end = Math.max(1, duration ?? 0, ...series.map(({ points }) => points.at(-1)?.seconds ?? 0));
  return <div className="military-order-chart">
    <MetricChart title={t.seriesTitle} players={players} duration={end} metrics={[
      { id: "gross-ordered", label: t.grossSeries, evidence: "reconstructed", allowDecimals: false,
        samples: Object.fromEntries(series.map(({ player, points }) => [player,
          points.map(({ seconds, gross }) => ({ seconds, value: gross }))])) },
      { id: "net-ordered", label: t.netSeries, evidence: "reconstructed", allowDecimals: false,
        samples: Object.fromEntries(series.map(({ player, points }) => [player, points])) },
    ]} note={bounds.length ? bounds.map(({ player, seconds }) =>
      `${players.find(({ id }) => id === player)?.name} · ${t.seriesUpperBound(t.commandTime(seconds))}`).join(" · ") : undefined} />
    {times.length > 0 && <div className="cancellation-axis">
      <p className="caption">{t.cancellationTimes} <EvidenceTag evidence="observed" /></p>
      <div className="cancellation-axis-track" aria-hidden="true">
        {times.map((seconds) => <i key={seconds} style={{ left: `${seconds / end * 100}%` }} />)}
      </div>
      <div className="caption cancellation-axis-range" aria-hidden="true">
        <span>{formatTime(0)}</span><span>{formatTime(end)}</span>
      </div>
      <details className="method"><summary>{en.time}</summary>
        <p className="caption">{times.map(t.commandTime).join(" · ")}</p>
      </details>
    </div>}
  </div>;
}

export function Military() {
  const { id, match, all, visible, pair, duel, context } = useReviewData();
  const production = useProduction(id)?.response.data;
  const summary = production?.unit_orders;
  const cancellations = summary?.cancellations ?? null;
  const [showNet, setShowNet] = useState(false);
  const net = cancellations !== null && showNet;
  const series = netSeries(production?.ordered?.filter(({ player }) => visible.some(({ id }) => id === player)),
    cancellations, summary?.participants ?? [], "military");
  const progression = match.progression;
  const composition = visible.map((player) => {
    const units = match.military.units.filter((row) => row.player === player.id).sort((a, b) => b.ordered_total - a.ordered_total);
    const participant = progression.participants.find((entry) => entry.player === player.id);
    const ready = progression.status === "ready" && participant?.status === "ready";
    const lines = ready ? participant.lines : [];
    const { standalone } = groupComposition(units, lines);
    const byUnit = net ? netByUnit(summary?.participants.find((row) => row.player === player.id)) : undefined;
    const lineRows = lines.map((line) => ({ line, counts: byUnit && lineNet(line, byUnit) }));
    const unitRows = standalone.map((row) => ({
      row, counts: byUnit && (row.unit === null ? null : byUnit.get(row.unit) ?? null),
    }));
    const shownLines = lineRows.filter(({ line, counts }) => !fullyCancelled(counts) || line.steps.some((step) => step.ordered_s.length));
    const shownUnits = unitRows.filter(({ counts }) => !fullyCancelled(counts));
    return { player, units, ready, lines, shownLines, shownUnits,
      hidden: lineRows.length + unitRows.length - shownLines.length - shownUnits.length };
  });
  const hasLines = composition.some(({ lines }) => lines.length > 0);
  const hasSegments = composition.some(({ lines }) => lines.some((line) => visibleSegments(line).length > 0));
  const hidden = composition.reduce((total, item) => total + item.hidden, 0);
  const hasUpperBound = composition.some(({ shownUnits, shownLines }) =>
    [...shownUnits, ...shownLines].some(({ counts }) => counts?.net != null && counts.upperBound));
  const scale = Math.max(1, ...composition.flatMap(({ shownUnits, shownLines }) => [
    ...shownUnits.map(({ row, counts }) => barGross(row.ordered_total, counts)),
    ...shownLines.map(({ line, counts }) => barGross(line.units_ordered, counts)),
  ]));
  const techs = match.military.techs.filter((row) => row.is_military).sort((a, b) => a.t_s - b.t_s);
  const completeOrders = match.completeness.state === "complete" && match.header.header_validated
    && !match.compatibility.suppressed.some(({ field }) => field === "military");
  const ageTime = (age: "Feudal Age" | "Castle Age" | "Imperial Age", field: "arrival_s" | "order_s", label: string): ComparisonRow => ({
    id: label, label, format: "time",
    evidence: match.age_ups.find((row) => row.age === age && numeric(row[field]) !== null)?.[field].evidence ?? "unknown",
    values: Object.fromEntries(all.map(({ id }) => [id, numeric(match.age_ups.find((row) => row.player === id && row.age === age)?.[field])])),
  });
  const firstMilitary = all.map(({ id }) => {
    const units = match.military.units.filter((unit) => unit.player === id);
    const first = [...units].sort((a, b) => a.first_order_s - b.first_order_s)[0];
    const reported = match.comparison.find((row) => row.key === "first_military_order")?.values.find((row) => row.player === id)?.metric;
    const names = new Set(units.flatMap((unit) => unit.unit ? [unit.unit] : []));
    const castleReached = numeric(match.age_ups.find((row) => row.player === id && row.age === "Castle Age")?.arrival_s);
    const castle = castleReached === null ? undefined : match.timeline.filter((row) =>
      row.player === id && row.kind === "train" && row.age === "Castle Age" && row.t_s >= castleReached &&
      names.has(row.what?.replace(/ x\d+.*$/, "") ?? "")).sort((a, b) => a.t_s - b.t_s)[0];
    return { id, first, reported, castle };
  });
  const upgrades: ComparisonRow[] = keyUpgradeNames.filter((tech) => techs.some((row) => row.tech === tech)).map((tech) => ({
    id: tech, label: <><LocalIcon category="techs" name={tech} fallback={<span aria-hidden="true">◇</span>} /> {tech}</>, evidence: "observed", format: "time",
    values: Object.fromEntries(all.map(({ id }) => [id, techs.find((row) => row.player === id && row.tech === tech)?.t_s
      ?? (completeOrders ? en.notOrdered : null)])),
  }));
  const timings: ComparisonRow[] = [
    ageTime("Feudal Age", "arrival_s", en.feudalReached),
    { id: "first", label: en.firstMilitary, evidence: "observed", format: "time",
      values: Object.fromEntries(firstMilitary.map(({ id, reported, first }) => [id, numeric(reported) ?? first?.first_order_s])),
      annotations: Object.fromEntries(firstMilitary.map(({ id, first }) => [id, first?.unit ? eventNameMessage(first.unit) : undefined])) },
    ...upgrades.filter((row) => row.id === "Fletching"),
    ageTime("Castle Age", "arrival_s", en.castleReached),
    { id: "castle-unit", label: en.firstCastle, evidence: firstMilitary.some(({ castle }) => castle) ? "reconstructed" : "unknown", format: "time",
      values: Object.fromEntries(firstMilitary.map(({ id, castle }) => [id, castle?.t_s])),
      annotations: Object.fromEntries(firstMilitary.map(({ id, castle }) => [id, castle?.what ? eventNameMessage(castle.what) : undefined])) },
    ...upgrades.filter((row) => row.id !== "Fletching"),
    ageTime("Imperial Age", "order_s", en.imperialClick),
  ];
  const counters = match.review.findings.filter((item) => item.id === "finding.counter_check" &&
    item.players.every((id) => visible.some((player) => player.id === id)));

  return <div className="obsidian-content review-columns review-layout military-page" lang="en">
    {/* Which units did each participant order most? */}
    <Panel title={en.units} evidence={composition.some(({ units, lines }) => units.length || lines.length) ? "reconstructed" : "unknown"}
      actions={cancellations !== null && <div className="metric-picker" role="group" aria-label={t.orderView}>
        <button type="button" aria-pressed={!net} onClick={() => setShowNet(false)}>{t.grossView}</button>
        <button type="button" aria-pressed={net} onClick={() => setShowNet(true)}>{t.netView}</button>
      </div>}>
      {cancellations !== null && <p className="caption">{t.netCaption}</p>}
      {!net && <p className="caption">{t.grossOrders}</p>}
      <div className="obsidian-columns">{composition.map(({ player, units, ready, shownLines, shownUnits }) => <section key={player.id}>
        <h3><PlayerKey player={player} /></h3>
        {shownUnits.length || shownLines.length ? <ul className="composition-list">
          {shownLines.map(({ line, counts }) => {
            const ordered = line.steps.filter((step) => step.ordered_s.length > 0);
            const unordered = line.steps.filter((step) => step.ordered_s.length === 0);
            return <li key={line.root_unit_id} className="composition-line">
              <UnitIcon name={line.name} /><div>
                <span>{militaryLineMessage(line.name, line.root_unit_id)}</span> <EvidenceTag evidence={line.evidence} />
                {fullyCancelled(counts) ? <p className="caption">
                  {t.allCancelled(counts?.ordered ?? line.units_ordered, Boolean(counts?.removed))}
                </p> : line.ordered_units.length ? <>
                  <CompositionBar ordered={line.units_ordered} counts={counts} scale={scale} color={playerColor(player)} />
                  <CompositionCounts counts={counts} />
                </> : <p className="caption">{en.noLineUnitOrders}</p>}
              </div>
              {line.ordered_units.length && !fullyCancelled(counts) ? <strong>{counts?.net == null
                ? formatNumber(line.units_ordered) : t.netValue(counts.net, counts.upperBound, 0)}</strong> : <span />}
              <div className="line-progression">
                <p>{ordered.length ? en.upgradeOrdered : en.noUpgradeOrdered}</p>
                {ordered.map((step) => <div className="line-step" key={step.unit_id}>
                  <LocalIcon category="techs" name={step.tech} fallback={null} />
                  <span>{orderedUpgradeMessage(eventNameMessage(step.tech))}</span>
                  <time>{formatTime(step.ordered_s[0])}</time> <EvidenceTag evidence={step.evidence} />
                  {step.ordered_s.length > 1 && <details className="line-order-times">
                    <summary>{upgradeOrderCountMessage(step.ordered_s.length)}</summary>
                    <p>{step.ordered_s.map(formatTime).join(", ")}</p>
                  </details>}
                </div>)}
                {unordered.length > 0 && <p className="caption">{unorderedUpgradesMessage(unordered.map((step) => eventNameMessage(step.tech)))}</p>}
                {visibleSegments(line).length > 0 && <ul className="order-segments">{visibleSegments(line).map((segment, index) => <li key={index}>
                  <span>{orderSegmentMessage(segment.after_tech, segment.after_tech_id)}
                    <small className="comparison-note">{orderSegmentTime(segment.from_s, segment.to_s)}</small>
                  </span>
                  <strong>{formatNumber(segment.units_ordered)}</strong>
                </li>)}</ul>}
              </div>
            </li>;
          })}
          {shownUnits.map(({ row: { unit, ordered_total: total, evidence }, counts }, index) => <li key={`unit-${index}`}>
            <UnitIcon name={unit} /><div>
              <span>{unit ? eventNameMessage(unit) : en.unknownOrder}</span>{" "}
              {net && <EvidenceTag evidence={counts?.net == null ? evidence : "reconstructed"} />}
              <CompositionBar ordered={total} counts={counts} scale={scale} color={playerColor(player)} />
              <CompositionCounts counts={counts} />
            </div>
            <strong>{counts?.net == null ? formatNumber(total) : t.netValue(counts.net, counts.upperBound, 0)}</strong>
          </li>)}
        </ul> : <p className="empty">{en.empty}</p>}
        {progression.status === "ready" && !ready && <p className="caption composition-note">{progressionUnavailableMessage("unknown_civ")}</p>}
        {units.length > 0 && <details className="method"><summary>{en.firstUnit}</summary>
          <DataTable label={en.firstUnit} headings={[en.unit, en.firstOrder, en.amountTotal, en.byBuilding]}
            rows={units.map(({ unit, first_order_s, ordered_total, ordered_per_building, evidence }) => [unit ? eventNameMessage(unit) : en.unknownOrder,
              <Datum key="time" value={first_order_s} evidence={evidence} time />,
              <Datum key="total" value={ordered_total} evidence={evidence} />, <Datum key="alternative" value={ordered_per_building} evidence={evidence} />])} />
        </details>}
      </section>)}</div>
      {hidden > 0 && <div className="composition-hidden">
        <span className="caption">{t.hidden(hidden)} <EvidenceTag evidence="reconstructed" /> · </span>
        <button type="button" className="button" onClick={() => setShowNet(false)}>{t.showGross}</button>
      </div>}
      <p className="caption composition-note">{en.armyLimit}</p>
      {hasUpperBound && <p className="caption composition-note">{t.upperBound}</p>}
      {hasLines && <p className="caption composition-note">{en.progressionNote}</p>}
      {hasSegments && <p className="caption composition-note">{orderSegmentLimit}</p>}
      {net && hasSegments && <p className="caption composition-note">{t.grossSegments}</p>}
      {progression.status !== "ready" && <p className="caption composition-note">{progressionUnavailableMessage(progression.reason)}</p>}
    </Panel>
    {/* When did the key military orders and age-ups happen? */}
    <Panel title={en.timings}>
      <ComparisonTable label={en.milestone} players={all} pair={pair} duelConfirmed={duel} rows={timings} />
    </Panel>
    {/* Which military upgrades did each participant order, and in what sequence? */}
    <Panel title={hasLines ? en.otherUpgrades : en.upgrades} secondary>
      <div className="obsidian-columns">{composition.map(({ player, lines }) => {
        const upgrades = otherUpgrades(techs, player.id, lines);
        return <section key={player.id}>
          <h3><PlayerKey player={player} /></h3>
          {upgrades.length ? <ul className="upgrade-chips">{upgrades.map((row, index) => <li key={index}>
            <LocalIcon category="techs" name={row.tech} fallback={<span aria-hidden="true">◇</span>} /> <strong>{eventNameMessage(row.tech)}</strong> <Datum value={row.t_s} evidence={row.evidence} time />
          </li>)}</ul> : <p className="empty">{en.empty}</p>}
        </section>;
      })}</div>
    </Panel>
    {/* Which recorded response orders does the catalog support in context? */}
    <DetailPanel title={en.counters}>
      {counters.length ? <ul className="detail-stack">{counters.map((row) => <li key={row.priority}>
        <p>{findingMessage(row, context)} <EvidenceTag evidence={row.evidence} /></p>
        {Array.isArray(row.params.options) && <ul>{row.params.options.flatMap((option, index) => {
          if (!option || typeof option !== "object" || Array.isArray(option) || typeof option.unit_id !== "number") return [];
          const techId = typeof option.required_tech_id === "number" ? option.required_tech_id : null;
          const label = counterNameMessage(row.params.counter);
          const techName = typeof option.required_tech_name === "string" ? option.required_tech_name
            : techId === null ? undefined : tech(techId, context);
          return [<li key={index}>{availabilityMessage(option.unit_id, techId, label, techName)}
            {techName && techName !== "the upgrade" && <LocalIcon category="techs" name={techName} fallback={null} />}
            <span className="caption"> (#{option.unit_id})</span></li>];
        })}</ul>}
        <p className="caption">{[row.params.catalog_id, row.params.rule_source, row.params.rule_status]
          .filter((value): value is string => typeof value === "string").map(signalMessage).join(" · ")}</p>
      </li>)}</ul> : <p className="empty">{en.empty}</p>}
    </DetailPanel>
    {/* How did military orders accumulate under either quantity scenario? */}
    <ProductionOrders group="military" />
    <DetailPanel title={en.militarySeries} wide>
      <OrdersTable title={en.militarySeries} series={match.military.series} />
      {series && <MilitaryOrderChart series={series} players={visible} duration={numeric(match.header.duration_s)} />}
    </DetailPanel>
    {/* What nominal cost corresponds to the recorded military orders? */}
    <DetailPanel title={en.militaryInvestment} wide>
      {match.investment.status === "ready" && <DataTable label={en.militaryInvestment} headings={[en.participant, en.food, en.wood, en.gold, en.stone, en.total, en.coverage]}
        rows={match.investment.participants.filter((entry) => visible.some((player) => player.id === entry.player)).map((entry) => {
          const total = entry.views?.principal.by_category.military_unit;
          const partial = entry.coverage.partial;
          return [context.playerName(entry.player),
            ...(["food", "wood", "gold", "stone"] as const).map((resource) =>
              <Datum key={resource} evidence="estimated" value={resourceValue(total?.[resource], partial)} />),
            <Datum key="total" evidence="estimated" value={resourceValue(total && totalResources(total), partial)} />,
            <Coverage key="coverage" entry={entry} />];
        })} />}
      <InvestmentDetails military />
    </DetailPanel>
  </div>;
}
