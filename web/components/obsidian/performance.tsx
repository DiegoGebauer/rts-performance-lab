"use client";

import Link from "next/link";
import { ageMessages, en, findingMessage, idleIssueMessage } from "../../lib/messages/en";
import { detailPath } from "../match";
import { Panel, EvidenceTag, PlayerKey } from "./index";
import { ComparisonTable, type ComparisonRow } from "./comparisons";
import { MetricChart } from "./metric-chart";
import { OrdersTable } from "./economy";
import { townCenterOrdersByAge } from "../../lib/town-center-orders";
import { DataTable, Datum, DetailPanel, MetricValue, ageKeys, currentIdle, metricValue, numeric, useReviewData } from "./match-data";

export function Performance() {
  const { id, match, all, visible, pair, duel, name, context } = useReviewData();
  const idle = currentIdle(match.idle_tc);
  const comparable = idle.filter((row) => visible.some((player) => player.id === row.player)).every((row) => row.comparable);
  const production = match.production;
  const villagerRows: ComparisonRow[] = [...ageKeys, "total" as const].map((age) => {
    const values = production.map((row) => [row.player, age === "total" ? row.villager_orders
      : row.by_age?.find((entry) => entry.age === age)?.villager_orders] as const);
    return { id: age, label: age === "total" ? en.total : ageMessages[age],
      evidence: values.find(([, metric]) => metricValue(metric) !== null)?.[1]?.evidence ?? "unknown",
      values: Object.fromEntries(values.map(([player, metric]) => [player, metricValue(metric)])) };
  });
  const findings = match.review.state === "insufficient" ? [] : match.review.findings
    .filter((row) => row.section === "performance" && row.players.every((id) => visible.some((player) => player.id === id)));
  const villagerTen = match.comparison.find((row) => row.key === "villagers_by_10");
  const { per_minute, commands_per_min, by_type } = match.activity;
  const tcOrders = townCenterOrdersByAge(match.timeline, match.completeness.state === "complete", match.header.header_validated);
  const tcHistoryAvailable = match.completeness.state === "complete" && match.header.header_validated;

  return <div className="obsidian-content review-layout macro-page" lang="en">
    <h1>{en.macro}</h1>
    <Panel title={en.idleTcTime}>
      <ComparisonTable label={en.idle} players={all} pair={pair} duelConfirmed={duel}
        rows={ageKeys.map((age) => ({
          id: age, label: ageMessages[age], evidence: idle.some((row) => row.age === age && numeric(row.idle_s) !== null) ? "estimated" : "unknown",
          comparable, format: "duration", differenceLabel: "TC-seconds", values: Object.fromEntries(idle.filter((row) => row.age === age).map((row) => [row.player, numeric(row.idle_s)])),
        }))} />
      {!comparable && <p className="caption">{en.notComparable}</p>}
    </Panel>
    <Panel title={en.tcDetail}>
      {idle.length > 0 && <p className="caption">{en.idleAlgorithm} · {idle[0].algorithm_version}
        {idle.some((row) => row.stale) && <> · {en.staleIdle}</>}</p>}
      <DataTable label={en.tcDetail} headings={[en.participant, en.tcWholeGame, en.age, en.tcOrders, en.tcIdentified, en.idleIssues]}
        rows={idle.map((row, index) => [name(row.player), index === 0 || idle[index - 1].player !== row.player
          ? <span key="total"><small>{en.tcWholeGame}</small><MetricValue metric={idle.find((item) => item.player === row.player)?.n_tcs} /></span> : null,
          ageMessages[row.age], <Datum key="orders" value={tcHistoryAvailable ? tcOrders.get(row.player)?.get(row.age) ?? 0 : null}
            evidence={tcHistoryAvailable ? "observed" : "unknown"} />,
          <MetricValue key="identified" metric={row.n_tcs_identified} />,
          [...new Set(row.issues.map(idleIssueMessage))].join(" · ") || null])} />
      <p className="caption">{en.tcWholeGameNote}</p>
      <Link href={detailPath(id, "data") + "#idle-sensitivity"}>{en.idleSensitivity}</Link>
    </Panel>
    <Panel title={en.villagerProduction}>
      <div className="obsidian-columns">
        <section>
          <ComparisonTable label={en.age} players={all} pair={pair} duelConfirmed={duel} rows={villagerRows} />
          {villagerTen && <DataTable label={en.villagersTen} headings={[en.participant, en.villagersTen]}
            rows={villagerTen.values.map((row) => [name(row.player), <MetricValue key="orders" metric={row.metric} />])} />}
        </section>
        <section>
          <MetricChart title={en.villagerSeries} players={visible} duration={numeric(match.header.duration_s)} metrics={[
            { id: "total", label: en.totalOrders, evidence: match.economy.villager_series.evidence,
              samples: Object.fromEntries(visible.map((player) => [player.id, match.economy.villager_series.points
                .filter((point) => point.player === player.id).map((point) => ({ seconds: point.minute * 60, value: point.total }))])) },
            { id: "per-building", label: en.byBuilding, evidence: match.economy.villager_series.evidence,
              samples: Object.fromEntries(visible.map((player) => [player.id, match.economy.villager_series.points
                .filter((point) => point.player === player.id).map((point) => ({ seconds: point.minute * 60, value: point.per_building }))])) },
          ]} />
          <details className="method"><summary>{en.villagerSeries} · {en.table}</summary>
            <OrdersTable title={en.villagerSeries} series={match.economy.villager_series} />
          </details>
        </section>
      </div>
    </Panel>
    <MetricChart title={en.commandsMinute} note={visible.map((player) => `${name(player.id)}: ${metricValue(commands_per_min[player.id]) ?? "—"} ${en.commandsPerMinUnit} · ${en.notEapm}`).join(" · ")} players={visible} duration={numeric(match.header.duration_s)} metrics={[{
        id: "commands", label: en.commandsMinute, evidence: per_minute.length ? "observed" : "unknown", allowDecimals: false,
        samples: Object.fromEntries(visible.map((player) => [
          player.id, per_minute.filter((point) => point.player === player.id)
            .map((point) => ({ seconds: point.minute * 60, value: point.commands })),
        ])),
      }]} />
    {/* Which observed orders or estimates suggest something to revisit or practise? */}
    {findings.some((row) => row.type !== "recommendation") && <Panel title={en.whereImprove}>
      <ul className="improvement-list">{findings.map((row) => <li key={row.priority}>
        {findingMessage(row, context)} <EvidenceTag evidence={row.evidence} />
      </li>)}</ul>
    </Panel>}
    <DetailPanel title={en.actionCounts} wide>
      <DataTable label={en.average} headings={[en.participant, en.average]} rows={all.map((player) => [
        <PlayerKey key="player" player={player} />, <MetricValue key="average" metric={commands_per_min[player.id]} />,
      ])} />
      <DataTable label={en.actionCounts} headings={[en.participant, en.orderType, en.total]}
        rows={by_type.map((row) => [name(row.player), row.action, <Datum key="total" value={row.n} evidence={row.evidence} />])} />
    </DetailPanel>
  </div>;
}
