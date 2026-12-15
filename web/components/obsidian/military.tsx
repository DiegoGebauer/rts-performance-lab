"use client";

import { resourceValue } from "../../lib/investment";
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

export function Military() {
  const { match, all, visible, pair, duel, context } = useReviewData();
  const progression = match.progression;
  const composition = visible.map((player) => {
    const units = match.military.units.filter((row) => row.player === player.id).sort((a, b) => b.ordered_total - a.ordered_total);
    const participant = progression.participants.find((entry) => entry.player === player.id);
    const ready = progression.status === "ready" && participant?.status === "ready";
    const lines = ready ? participant.lines : [];
    return { player, units, ready, ...groupComposition(units, lines) };
  });
  const hasLines = composition.some(({ lines }) => lines.length > 0);
  const hasSegments = composition.some(({ lines }) => lines.some((line) => visibleSegments(line).length > 0));
  const scale = Math.max(1, ...composition.flatMap(({ standalone, lines }) => [
    ...standalone.map((unit) => unit.ordered_total), ...lines.map((line) => line.units_ordered),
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

  return <div className="obsidian-content" lang="en">
    {/* Which units did each participant order most? */}
    <Panel title={en.units} evidence={composition.some(({ units, lines }) => units.length || lines.length) ? "reconstructed" : "unknown"}>
      <p className="caption">{productionText.grossOrders}</p>
      <div className="obsidian-columns">{composition.map(({ player, units, lines, ready, standalone }) => <section key={player.id}>
        <h3><PlayerKey player={player} /></h3>
        {standalone.length || lines.length ? <ul className="composition-list">
          {lines.map((line) => {
            const ordered = line.steps.filter((step) => step.ordered_s.length > 0);
            const unordered = line.steps.filter((step) => step.ordered_s.length === 0);
            return <li key={line.root_unit_id} className="composition-line">
              <UnitIcon name={line.name} /><div>
                <span>{militaryLineMessage(line.name, line.root_unit_id)}</span> <EvidenceTag evidence={line.evidence} />
                {line.ordered_units.length ? <div className="bar-track" aria-hidden="true">
                  <i style={{ width: `${line.units_ordered / scale * 100}%`, backgroundColor: playerColor(player) }} />
                </div> : <p className="caption">{en.noLineUnitOrders}</p>}
              </div>
              {line.ordered_units.length ? <strong>{formatNumber(line.units_ordered)}</strong> : <span />}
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
          {standalone.map(({ unit, ordered_total: total }, index) => <li key={`unit-${index}`}>
            <UnitIcon name={unit} /><div>
              <span>{unit ? eventNameMessage(unit) : en.unknownOrder}</span>
              <div className="bar-track" aria-hidden="true"><i style={{ width: `${total / scale * 100}%`, backgroundColor: playerColor(player) }} /></div>
            </div>
            <strong>{formatNumber(total)}</strong>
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
      <p className="caption composition-note">{en.armyLimit}</p>
      {hasLines && <p className="caption composition-note">{en.progressionNote}</p>}
      {hasSegments && <p className="caption composition-note">{orderSegmentLimit}</p>}
      {progression.status !== "ready" && <p className="caption composition-note">{progressionUnavailableMessage(progression.reason)}</p>}
    </Panel>
    <ProductionOrders group="military" />
    {/* When did the key military orders and age-ups happen? */}
    <Panel title={en.timings}>
      <ComparisonTable label={en.milestone} players={all} pair={pair} duelConfirmed={duel} rows={timings} />
    </Panel>
    {/* Which military upgrades did each participant order, and in what sequence? */}
    <Panel title={hasLines ? en.otherUpgrades : en.upgrades}>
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
    <DetailPanel title={en.militarySeries}><OrdersTable title={en.militarySeries} series={match.military.series} /></DetailPanel>
    {/* What nominal cost corresponds to the recorded military orders? */}
    <DetailPanel title={en.militaryInvestment}>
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
