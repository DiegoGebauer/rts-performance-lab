"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { ageMessages, en, formatTime, limitCodes, limitMessage, mapText, messageCatalogVersion, signalMessage } from "../../lib/messages/en";
import { hasIdleTc } from "../../lib/data-coverage";
import { EvidenceTag, Panel } from "./index";
import { Coverage } from "./economy";
import { DataTable, Datum, DetailPanel, MetricValue, idleVersion, metricValue, numeric, useReviewData, type Schema } from "./match-data";
import { Timeline } from "../timeline";
import { detailPath } from "../match";
import { EngineFacts, EngineNotices, useMapEngines } from "./map-engines";
import { townCenterOrdersByAge } from "../../lib/town-center-orders";

function MapEnginesPanel({ id }: { id: string }) {
  const model = useMapEngines(id);
  if (!model.show) return null;
  return <Panel title={mapText.engines}>
    <div className="map-engines">
      <EngineNotices model={model} />
      {model.responses.map((response) => <EngineFacts key={response.engine} response={response} />)}
    </div>
  </Panel>;
}

function Facts({ items }: { items: [string, ReactNode][] }) {
  return <dl className="fact-list">{items.map(([label, value]) => <div key={label}><dt>{label}</dt>
    <dd>{value ?? "—"}</dd></div>)}</dl>;
}

function IdleSensitivity() {
  const { match, name } = useReviewData();
  const tcOrders = townCenterOrdersByAge(match.timeline, match.completeness.state === "complete", match.header.header_validated);
  const tcHistoryAvailable = match.completeness.state === "complete" && match.header.header_validated;
  const version = idleVersion(match.idle_tc);
  const sensitivity = match.technical.idle_sensitivity.filter((row) => (row.algorithm_version ?? 1) === version);
  return <>
    <p className="caption">{en.tcWholeGameNote}</p>
    <DataTable label={en.idleSensitivity} headings={[en.participant, en.tcWholeGame, en.age, en.tcOrders, en.tcIdentified, en.baseline, en.alternative, en.idleAlgorithm, en.comparable]}
    rows={sensitivity.map((row) => {
      const comparison = match.idle_tc.find((item) => item.player === row.player && item.age === row.age &&
        (item.algorithm_version ?? 1) === (row.algorithm_version ?? 1));
      const firstForPlayer = sensitivity.findIndex((item) => item.player === row.player) === sensitivity.indexOf(row);
      return [name(row.player), firstForPlayer ? <span key="total"><small>{en.tcWholeGame}</small>
        <Datum value={sensitivity.find((item) => item.player === row.player)?.n_tcs ?? null} evidence={row.evidence} /></span> : null,
        ageMessages[row.age], <Datum key="orders" value={tcHistoryAvailable ? tcOrders.get(row.player)?.get(row.age) ?? 0 : null}
          evidence={tcHistoryAvailable ? "observed" : "unknown"} />,
        <Datum key="identified" value={row.n_tcs_identified} evidence="reconstructed" />,
        <MetricValue key="baseline" metric={comparison?.idle_s} />,
        <Datum key="alternative" value={row.idle_s} evidence={row.evidence} />, <span key="version">{row.algorithm_version}
          {comparison?.stale && <> · {en.staleIdle}</>}</span>,
        comparison ? (comparison.comparable ? en.yes : en.no) : null];
    })} />
  </>;
}

const unavailableKpis = [
  ["Idle Villager Time", "Commands do not record whether a Villager is working."],
  ["Housed Time", "The recording does not show the living population. Only estimated capacity is available behind a Capability Gate."],
  ["Eco K/D", "The recording does not include kills or deaths."],
  ["Villagers alive over time", "Villager orders and production estimates do not subtract deaths."],
  ["Military K/D", "The recording does not include kills or deaths."],
];

function DataCoverage() {
  const { id, match } = useReviewData();
  const estimated = hasIdleTc(match);
  const reason = match.compatibility.suppressed.find(({ field }) => field === "idle_tc")?.reason;
  const reasonText = reason === "La versión de guardado no está validada para usar el catálogo."
    ? "The game catalog has not been verified for this save version." : reason;
  return <div id="data-coverage">
    <Panel title="Data Coverage">
      <dl className="data-coverage-list">
        <div><dt>Idle TC</dt><dd>
          {estimated ? <EvidenceTag evidence="estimated" /> : <strong>Not available for this match</strong>}
          {" · "}<Link href={detailPath(id, "performance")}>{en.macro}</Link>
          {!estimated && reasonText && <p>{reasonText}</p>}
          <p>The estimate does not account for cancellations, rejected orders, time spent housed or bonuses.</p>
        </dd></div>
        {unavailableKpis.map(([label, note]) => <div key={label}><dt>{label}</dt>
          <dd><strong>Not available</strong> · {note}</dd>
        </div>)}
      </dl>
    </Panel>
  </div>;
}

export function MethodologyPage({ version }: { version: Schema["Version"] | null }) {
  const { id, match, name } = useReviewData();
  const { strategy, review, technical, result, header, completeness, compatibility } = match;
  const investment = match.investment.provenance;
  const issueSet = new Set(match.limitations.map(({ code }) => limitCodes[code]).filter(Boolean));
  for (const code of [...review.limits, ...strategy.limits]) issueSet.add(limitMessage(code));
  issueSet.delete(en.idleMethod);
  const resultNote = result.state === "determined" ? en.inferResign : completeness.state !== "complete"
    ? en.inferComplete : !header.duel_confirmed ? en.inferDuel : en.inferWinner;
  const negative = match.age_ups.some((row) => (numeric(row.queue_wait_s) ?? 0) < 0);

  return <div className="obsidian-content review-columns review-layout" lang="en">
    <div className="data-heading"><h2>{en.data}</h2><Link href="/ajustes">{en.settings}</Link></div>
    <DataCoverage />
    {/* Which versions and sources produced this analysis? */}
    <DetailPanel title={en.provenance}>
      <Facts items={[
        [en.api, version?.api], [en.contract, match.contract_version], [en.engine, technical.engine],
        [en.schema, technical.result_schema], [en.parser, technical.parser], [en.headerParser, technical.header_parser],
        [en.refdata, technical.refdata], [en.build, <MetricValue key="build" metric={header.game_build} />],
        [en.save, <MetricValue key="save" metric={header.save_version} />], [en.header, <MetricValue key="header" metric={header.game_version} />],
        [en.s1Algorithm, strategy.algorithm_version], [en.s1Rules, strategy.rules_version],
        [en.coachAlgorithm, review.review_algorithm_version], [en.coachRules, review.review_rules_version],
        [en.investmentAlgorithm, investment?.algorithm_version], [en.classification, investment?.classification_version],
        [en.catalog, investment?.catalog_id ?? strategy.catalog_id], [en.messages, messageCatalogVersion],
        [en.modifiers, investment?.modifiers_applied === false ? en.no : undefined],
      ]} />
    </DetailPanel>
    {/* What supports the recorded result and the rating context? */}
    <DetailPanel title={en.matchContext}>
      <p>{resultNote} <EvidenceTag evidence={result.evidence} /></p>
      {result.resigned.length > 0 && <p>{en.resigned} · {result.resigned.map(name).join(", ")} <EvidenceTag evidence="observed" /></p>}
      <Facts items={[[en.resultConfidence, result.reliability === "medium" ? en.medium : null]]} />
      <DataTable label={en.rating} headings={[en.participant, en.rating]} rows={match.players.map((player) => [
        name(player.number), <span key="rating"><MetricValue metric={player.rating} />
          {metricValue(player.rating) === null && <small className="comparison-note">{en.missingRating}</small>}</span>,
      ])} />
    </DetailPanel>
    {/* Which parts of this recording could the analysis interpret? */}
    <DetailPanel title={en.compatibility}>
      <p>{en[completeness.state]} · {completeness.state === "complete" ? en.observedEnd
        : completeness.state === "awaiting_end" ? en.noPostgame
          : completeness.reasons.some((reason) => reason.includes("leer")) ? en.unreadablePostgame : en.unverifiedPostgame}</p>
      {completeness.state !== "complete" && <p>{en.partialDuration}</p>}
      {compatibility.catalog === "unvalidated" && <p>{en.unvaluedBuild}</p>}
      {compatibility.suppressed.length > 0 && <><h3>{en.suppressed}</h3>
        <ul>{compatibility.suppressed.map(({ field }) => <li key={field}>{signalMessage(field)}</li>)}</ul></>}
      <DataTable label={en.coverage} headings={[en.participant, en.coverage]}
        rows={match.investment.participants.map((entry) => [name(entry.player), <Coverage key="coverage" entry={entry} />])} />
    </DetailPanel>
    {/* How do the Idle TC estimates change under the alternate duration assumption? */}
    <div id="idle-sensitivity"><DetailPanel title={en.idleSensitivity}>
      <p>{en.sensitivityMethod}</p><IdleSensitivity />
      <details className="method"><summary>{en.tcDetail}</summary>
        {technical.idle_sensitivity.filter((row) => (row.algorithm_version ?? 1) === idleVersion(match.idle_tc)).map((row, index) => <details className="method" key={index}>
          <summary>{name(row.player)} · {ageMessages[row.age]}</summary>
          <Facts items={([
            [en.idleInner, row.idle_inner_s], [en.idleTail, row.idle_tail_s],
            [en.multiTarget, row.multi_target_orders], [en.unknownTc, row.unknown_tc_orders],
            [en.queueCorrection, row.queue_resync_phantom_s], [en.speed, row.speed], [en.threshold, row.batch_exponent],
          ] as const).map(([label, value]) => [label, <Datum key="value" value={value} evidence={row.evidence} />])} />
        </details>)}
      </details>
    </DetailPanel></div>
    <MapEnginesPanel id={id} />
    {/* Which conclusions are outside the scope of the replay or these engines? */}
    <DetailPanel title={en.limits}>
      {issueSet.size > 0 ? <ul>{[...issueSet].map((issue) => <li key={issue}>{issue}</li>)}</ul> : <p className="empty">{en.empty}</p>}
    </DetailPanel>
    {/* How were the metrics and their evidence derived? */}
    <DetailPanel title={en.methodology}>
      <Facts items={[
        [en.nominal, <Link key="economy" href={detailPath(id, "economy")}>{en.economy}</Link>],
        [en.idle, en.idleMethod], [en.commandsMinute, en.activityMethod], [en.fullAges, en.ageMethod],
        [en.buildOrder, <Link key="strategy" href={detailPath(id, "strategy")}>{en.strategy}</Link>],
      ]} />
      <details className="method"><summary>{en.evidenceLegend}</summary>
        <ul>{([
          ["observed", en.observedDetail], ["reconstructed", en.reconstructedDetail],
          ["estimated", en.estimatedDetail], ["unknown", en.unknownDetail],
        ] as const).map(([evidence, label]) => <li key={evidence}><EvidenceTag evidence={evidence} /> · {label}</li>)}</ul>
      </details>
    </DetailPanel>
    {/* How does the analysis reconstruct the age-up command, start and arrival? */}
    <DetailPanel title={en.fullAges} wide>
      <DataTable label={en.fullAges} headings={[en.participant, en.age, en.click, en.effectiveStart, en.arrival, en.queueWait, en.speed]}
        rows={match.age_ups.map((row) => [
          name(row.player), ageMessages[row.age], ...([row.order_s, row.effective_start_s, row.arrival_s] as const)
            .map((metric, index) => <Datum key={index} value={numeric(metric) === null ? null : formatTimeWithSeconds(numeric(metric)!)}
              evidence={metric.evidence} />),
          <MetricValue key="wait" metric={row.queue_wait_s} />, <MetricValue key="speed" metric={row.implied_speed} />,
        ])} />
      {negative && <p className="caption">{en.negativeWaitNote}</p>}
    </DetailPanel>
    {/* Where can I inspect every event and filter by age or kind? */}
    <DetailPanel title={en.timeline} wide><Timeline interactive /></DetailPanel>
  </div>;
}

function formatTimeWithSeconds(seconds: number) {
  const milliseconds = Math.round(seconds * 1000);
  return formatTime(milliseconds / 1000) + "." + String(Math.abs(milliseconds) % 1000).padStart(3, "0");
}
