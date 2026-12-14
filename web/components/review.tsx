"use client";

import Link from "next/link";
import { ageEventMessage, clickGapMessage, en, eventNameMessage, findingMessage, headlineEmptyMessage, levelMessage,
  practiceEmptyMessage, typeMessage } from "../lib/messages/en";
import { resourceValue } from "../lib/investment";
import { detailPath } from "./match";
import { EvidenceTag, Panel, PlayerKey } from "./obsidian";
import { ComparisonTable, type ComparisonRow } from "./obsidian/comparisons";
import { Lanes, type LaneEvent } from "./obsidian/lanes";
import { MatchMap } from "./obsidian/map";
import { currentIdle, metricValue, numeric, totalResources, useReviewData } from "./obsidian/match-data";

const levels = ["opening", "transition", "plan"] as const;

export function Review() {
  const { id, match, all, visible, pair, duel, context } = useReviewData();
  const { review, header } = match;
  const findings = review.state === "insufficient" ? [] : review.findings;
  const byPriority = new Map(findings.map((finding) => [finding.priority, finding]));
  const selected = (priorities: number[], limit: number) => priorities.flatMap((priority) => {
    const item = byPriority.get(priority);
    return item ? [item] : [];
  }).slice(0, limit);
  const headline = selected(review.headline, 3);
  const practice = selected(review.practice, 2);
  const gap = findings.find((item) => item.id === "finding.age_click_gap" &&
    item.players.every((player) => visible.some(({ id }) => id === player)));
  const clicks = gap?.params.click_s;
  const gapLabel = Array.isArray(clicks) && typeof clicks[0] === "number" && typeof clicks[1] === "number"
    && typeof gap?.params.age === "string" ? clickGapMessage(gap.params.age, Math.abs(clicks[0] - clicks[1])) : null;
  const strategies = visible.flatMap((player) => {
    const strategy = match.strategy.participants.find((row) => row.player === player.id);
    const read = strategy ?? review.strategy.find((row) => row.player === player.id);
    return read ? [{ player, read, signals: strategy?.signals }] : [];
  });
  const duration = numeric(header.duration_s);
  const lanes = visible.map((player) => {
    const events: LaneEvent[] = match.age_ups.filter((row) => row.player === player.id).flatMap((age) =>
      ([["arrival", age.arrival_s], ["click", age.order_s]] as const).flatMap(([kind, data]) => {
        const seconds = numeric(data);
        return seconds === null ? [] : [{ seconds, label: ageEventMessage(age.age, kind), kind, evidence: data.evidence }];
      }));
    for (const first of match.military.units.filter((item) => item.player === player.id)) {
      if (first.unit) events.push({ seconds: first.first_order_s, label: eventNameMessage(first.unit), kind: "order", evidence: first.evidence });
    }
    if (duration !== null && match.completeness.state === "complete") {
      const resignation = match.timeline.find((event) => event.player === player.id && event.what === "Rendición");
      events.push({ seconds: resignation?.t_s ?? duration, label: resignation ? en.resigned : en.gameEnd,
        kind: "end", evidence: resignation?.evidence ?? header.duration_s.evidence });
    }
    return { player, events };
  });
  const idle = currentIdle(match.idle_tc);
  const partialInvestment = match.investment.participants.filter(({ coverage }) => coverage.partial);
  const visiblePartial = partialInvestment.some(({ player }) => visible.some(({ id }) => id === player));
  const rows: ComparisonRow[] = [{
    id: "villager_orders", label: en.villagers,
    evidence: match.production.find((row) => metricValue(row.villager_orders) !== null)?.villager_orders.evidence ?? "unknown",
    values: Object.fromEntries(match.production.map((row) => [row.player, metricValue(row.villager_orders)])),
  }, {
    id: "idle", label: en.idle, evidence: idle.length ? "estimated" : "unknown", format: "duration",
    comparable: idle.filter((row) => visible.some((p) => p.id === row.player)).every((row) => row.comparable),
    values: Object.fromEntries(all.map((player) => {
      const ages = idle.filter((row) => row.player === player.id && (row.age === "Dark Age" || match.age_ups.some(
        (event) => event.player === player.id && event.age === row.age && numeric(event.arrival_s) !== null)));
      const values = ages.map((row) => numeric(row.idle_s));
      return [player.id, values.length && values.every((value) => value !== null)
        ? values.reduce<number>((sum, value) => sum + value!, 0) : null];
    })),
  }, {
    id: "investment", label: en.nominal,
    evidence: match.investment.status === "ready" ? match.investment.evidence : "unknown",
    comparable: !visiblePartial,
    annotations: Object.fromEntries(partialInvestment.filter(({ views }) => views).map(({ player }) => [player, en.knownSubtotal])),
    values: Object.fromEntries(match.investment.participants.map((entry) => [
      entry.player, resourceValue(entry.views ? totalResources(entry.views.principal.total) : undefined, entry.coverage.partial),
    ])),
  }];

  return <div className="obsidian-content" lang="en">
    {/* Which findings merit a second look? */}
    <Panel title={en.stoodOut}>
      {headline.length ? <ul className="review-findings">
        {headline.map((item) => <li key={item.priority}>
          <span className="caption">{typeMessage(item.type)}</span>
          <strong>{findingMessage(item, context)}</strong>
          <EvidenceTag evidence={item.evidence} />
        </li>)}
      </ul> : <p className="empty">{headlineEmptyMessage(review.state)}</p>}
      {/* What can I practise next? */}
      <section className="practice-next">
        <h3>{en.practise}</h3>
        {practice.length > 0 ? <ul>{practice.map((item) => <li key={item.priority}>
          {findingMessage(item, context)} <EvidenceTag evidence={item.evidence} />
        </li>)}</ul> : <p className="empty">{practiceEmptyMessage(review.state, match.identity.state)}</p>}
      </section>
    </Panel>
    {/* What opening, transition and plan do each participant’s orders suggest? */}
    {strategies.length > 0 && <Panel title={en.strategyRead}
      actions={<Link href={detailPath(id, "strategy")}>{en.strategy}</Link>}>
      <p className="caption strategy-marker"><strong>{en.experimental}</strong> <EvidenceTag evidence="estimated" /></p>
      <ul className="strategy-summary">{strategies.map(({ player, read, signals }) => <li key={player.id}>
        <PlayerKey player={player} />{levels.map((level) => <span key={level}>
          <small>{en[level]}</small>{levelMessage(read[level], signals?.[`${level}_window_truncated`] === true)}
        </span>)}
      </li>)}</ul>
    </Panel>}
    {/* Where can I find the major orders and milestones in the recording? */}
    {lanes.some((lane) => lane.events.length > 0) && <Panel title={en.keyMoments}>
      <Lanes lanes={lanes} duration={duration ?? 0} />
      {gap && gapLabel && <p className="key-gap">{gapLabel} <EvidenceTag evidence={gap.evidence} /></p>}
    </Panel>}
    {/* How do the three headline macro quantities compare? */}
    <Panel title={en.glance}>
      <ComparisonTable players={all} rows={rows} pair={duel ? null : pair} duelConfirmed={duel} label={en.metric} />
      {visiblePartial && <p className="caption">{en.valuedSubtotal}</p>}
    </Panel>
    <MatchMap />
  </div>;
}
