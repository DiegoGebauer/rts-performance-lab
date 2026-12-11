"use client";

import { findingMessage, limitMessage, typeMessage } from "../lib/messages/en";
import type { components } from "../lib/api-types";
import { CoachReport } from "./coach";
import { playerCiv, useMatch } from "./match";
import { Summary } from "./sections";
import { EvidenceTag, Methodology, Panel } from "./obsidian";
import { ComparisonTable } from "./obsidian/comparisons";
import { Lanes, type LaneEvent } from "./obsidian/lanes";

type Metric = components["schemas"]["Metric"];
const value = (metric?: Metric) => metric?.evidence !== "unknown" && typeof metric?.value === "number"
  ? metric.value : null;

export function Review() {
  const { match, players, pair } = useMatch();
  const { review, header } = match;
  const duel = header.duel_confirmed && players.length === 2;
  const allPlayers = players.map((player, index) => ({
    id: player.number, civ: playerCiv(player), color: player.color,
    name: player.number === match.identity.me ? "You" : duel && match.identity.me !== null && index === 1
      ? "Opponent" : player.displayName,
  }));
  const byPriority = new Map(review.findings.map((finding) => [finding.priority, finding]));
  const selected = (priorities: number[]) => priorities.flatMap((priority) => {
    const item = byPriority.get(priority);
    return item ? [item] : [];
  });
  const headline = selected(review.headline);
  const practice = selected(review.practice);
  const context = { playerName: (id: number) => allPlayers.find((p) => p.id === id)?.name ?? `Player ${id}` };
  const duration = value(header.duration_s);
  const lanes = (pair ?? players.map(({ number }) => number)).flatMap((id) => {
    const player = allPlayers.find((p) => p.id === id);
    if (!player) return [];
    const events: LaneEvent[] = match.age_ups.filter((row) => row.player === id).flatMap((age) =>
      ([["arrival", age.arrival_s], ["click", age.order_s]] as const).flatMap(([kind, data]) => {
        const seconds = value(data);
        return seconds === null ? [] : [{ seconds, label: age.age, kind, evidence: data.evidence }];
      }));
    for (const unit of match.military.units.filter((item) => item.player === id && item.unit)) {
      events.push({ seconds: unit.first_order_s, label: unit.unit!, kind: "order", evidence: unit.evidence });
    }
    if (duration !== null && match.completeness.state === "complete" && match.result.resigned.includes(id)) {
      events.push({ seconds: duration, label: "Resigned", kind: "end", evidence: header.duration_s.evidence });
    }
    return [{ player, events }];
  });
  const productionRows = ([
    ["villager_orders", "Villagers ordered"], ["house_orders", "Houses ordered"],
  ] as const).map(([id, label]) => ({
    id, label,
    evidence: match.production.find((row) => value(row[id]) !== null)?.[id].evidence ?? "unknown" as const,
    values: Object.fromEntries(match.production.map((row) => [row.player, value(row[id])])),
  }));
  const investment = {
    id: "investment", label: "Nominal investment", evidence: match.investment.evidence,
    values: Object.fromEntries(match.investment.participants.map((entry) => {
      const total = entry.coverage.partial ? undefined : entry.views?.principal.total;
      return [entry.player, total ? total.food + total.wood + total.gold + total.stone : null];
    })),
  };

  return <div className="obsidian-content">
    <div className="obsidian-content" lang="en">
      <Panel title="What stood out">
        {headline.length ? <ul className="review-findings">
          {headline.map((item) => <li key={item.priority}>
            <span className="caption">{typeMessage(item.type)}</span>
            <strong>{findingMessage(item, context)}</strong>
            <EvidenceTag evidence={item.evidence} />
          </li>)}
        </ul> : <p className="empty">No headline findings available for this replay.</p>}
        {practice.length > 0 && <section className="practice-next">
          <h3>Practise next</h3>
          <ul>{practice.map((item) => <li key={item.priority}>
            {findingMessage(item, context)} <EvidenceTag evidence={item.evidence} />
          </li>)}</ul>
        </section>}
        {review.limits.length > 0 && <Methodology><ul>
          {review.limits.map((limit) => <li key={limit}>{limitMessage(limit)}</li>)}
        </ul></Methodology>}
      </Panel>
      {lanes.some((lane) => lane.events.length > 0) && <Panel title="Key moments">
        <Lanes lanes={lanes} duration={duration ?? 0} />
      </Panel>}
      <Panel title="At a glance">
        <ComparisonTable players={allPlayers} rows={[...productionRows, investment]} pair={duel ? null : pair} duelConfirmed={duel} label="Metric" />
      </Panel>
    </div>
    <details className="obsidian-panel"><summary lang="en">Report and summary details</summary>
      <CoachReport />
      <Summary />
    </details>
  </div>;
}
