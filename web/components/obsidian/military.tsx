"use client";

import { resourceValue } from "../../lib/investment";
import { availabilityMessage, counterNameMessage, en, eventNameMessage, findingMessage, formatNumber, keyUpgradeNames, signalMessage, tech } from "../../lib/messages/en";
import { EvidenceTag, Panel, PlayerKey, UnitIcon, playerColor } from "./index";
import { LocalIcon } from "../local-icon";
import { ComparisonTable, type ComparisonRow } from "./comparisons";
import { Coverage, InvestmentDetails, OrdersTable } from "./economy";
import { DataTable, Datum, DetailPanel, numeric, totalResources, useReviewData } from "./match-data";

export function Military() {
  const { match, all, visible, pair, duel, context } = useReviewData();
  const composition = visible.map((player) => ({
    player, units: match.military.units.filter((row) => row.player === player.id).sort((a, b) => b.ordered_total - a.ordered_total),
  }));
  const scale = Math.max(1, ...composition.flatMap(({ units }) => units.map((unit) => unit.ordered_total)));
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
      annotations: Object.fromEntries(firstMilitary.map(({ id, first }) => [id, first?.unit ?? undefined])) },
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
    <Panel title={en.units} evidence={composition.some(({ units }) => units.length > 0) ? "reconstructed" : "unknown"}>
      <div className="obsidian-columns">{composition.map(({ player, units }) => <section key={player.id}>
        <h3><PlayerKey player={player} /></h3>
        {units.length ? <ul className="composition-list">
            {units.map(({ unit, ordered_total: total }, index) => <li key={index}>
            <UnitIcon name={unit} /><div>
              <span>{unit ?? en.unknownOrder}</span>
              <div className="bar-track" aria-hidden="true"><i style={{ width: `${total / scale * 100}%`, backgroundColor: playerColor(player) }} /></div>
            </div>
            <strong>{formatNumber(total)}</strong>
          </li>)}
        </ul> : <p className="empty">{en.empty}</p>}
        {units.length > 0 && <details className="method"><summary>{en.firstUnit}</summary>
          <DataTable label={en.firstUnit} headings={[en.unit, en.firstOrder, en.amountTotal, en.byBuilding]}
            rows={units.map(({ unit, first_order_s, ordered_total, ordered_per_building, evidence }) => [unit ?? en.unknownOrder,
              <Datum key="time" value={first_order_s} evidence={evidence} time />,
              <Datum key="total" value={ordered_total} evidence={evidence} />, <Datum key="alternative" value={ordered_per_building} evidence={evidence} />])} />
        </details>}
      </section>)}</div>
      <p className="caption composition-note">{en.armyLimit}</p>
    </Panel>
    {/* When did the key military orders and age-ups happen? */}
    <Panel title={en.timings}>
      <ComparisonTable label={en.milestone} players={all} pair={pair} duelConfirmed={duel} rows={timings} />
    </Panel>
    {/* Which military upgrades did each participant order, and in what sequence? */}
    <Panel title={en.upgrades}>
      <div className="obsidian-columns">{visible.map((player) => {
        const upgrades = techs.filter((row) => row.player === player.id);
        return <section key={player.id}>
          <h3><PlayerKey player={player} /></h3>
          {upgrades.length ? <ul className="upgrade-chips">{upgrades.map((row, index) => <li key={index}>
            <LocalIcon category="techs" name={row.tech} fallback={<span aria-hidden="true">◇</span>} /> <strong>{row.tech}</strong> <Datum value={row.t_s} evidence={row.evidence} time />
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
          const techName = techId === null ? undefined : tech(techId, context);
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
