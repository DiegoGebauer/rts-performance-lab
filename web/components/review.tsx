"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { considerMessage, en, findingEvidence, habitMessage, levelMessage,
  reviewFindingMessage, practiceEmptyMessage, headlineEmptyMessage, matchupMessage, showReviewWindow } from "../lib/messages/en";
import { detailPath } from "./match";
import { EvidenceTag, Panel, PlayerKey } from "./obsidian";
import { Lanes, type LaneEvent, type ReviewInterval } from "./obsidian/lanes";
import { MatchMap } from "./obsidian/map";
import { numeric, useReviewData } from "./obsidian/match-data";
import type { components } from "../lib/api-types";

const levels = ["opening", "transition", "plan"] as const;
const readable = (status: string) => ["classified", "ambiguous", "mixed"].includes(status);

type Finding = components["schemas"]["ReviewFinding"];
type SelectInterval = (interval: ReviewInterval) => void;

function findingInterval(item: Finding): ReviewInterval | null {
  const start = item.params.threat_s ?? item.params.start_s ?? item.params.t_start;
  const end = item.params.end_s ?? item.params.t_end;
  return typeof start === "number" && typeof end === "number" && end >= start ? { start, end } : null;
}

export function Review() {
  const { id, match, visible, context } = useReviewData();
  const [interval, setInterval] = useState<ReviewInterval | null>(null);
  const moments = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!interval) return;
    moments.current?.focus({ preventScroll: true });
    moments.current?.scrollIntoView({ block: "start" });
  }, [interval]);
  const { review, header } = match;
  const findings = review.state === "insufficient" ? [] : review.findings;
  const byPriority = new Map(findings.map((finding) => [finding.priority, finding]));
  const select = (priorities: number[], limit: number) => priorities.flatMap((priority) => {
    const item = byPriority.get(priority);
    return item ? [item] : [];
  }).slice(0, limit);
  const strengths = select(review.strengths, 2);
  const improvements = select(review.improvements, 3);
  const strategic = select(review.strategic, 4);
  const practice = select(review.practice, 2);
  const strategies = visible.map((player) => ({
    player,
    read: match.strategy.participants.find((row) => row.player === player.id)
      ?? review.strategy.find((row) => row.player === player.id),
  })).filter((row) => row.read);
  const allInsufficient = strategies.length > 0 && strategies.every(({ read }) =>
    levels.every((level) => ["insufficient_signals", "unsupported"].includes(read![level].status)));
  // Un hábito se respalda con la evidencia de la mejora que lo origina.
  const sourceOf = (habit: Finding) => improvements.find((item) =>
    item.id === habit.params.finding_id && (!habit.params.age || item.params.age === habit.params.age)
      && (!habit.params.line || item.params.line === habit.params.line)
      && (!habit.params.opposing_line || item.params.opposing_line === habit.params.opposing_line));
  const duration = numeric(header.duration_s);
  const lanes = visible.map((player) => {
    const events: LaneEvent[] = match.age_ups.filter((row) => row.player === player.id).flatMap((age) =>
      ([ ["arrival", age.arrival_s], ["click", age.order_s] ] as const).flatMap(([kind, data]) => {
        const seconds = numeric(data);
        return seconds === null ? [] : [{ seconds, label: `${age.age} ${kind}`, kind, evidence: data.evidence }];
      }));
    for (const first of match.military.units.filter((item) => item.player === player.id)) {
      if (first.unit) events.push({ seconds: first.first_order_s, label: first.unit, kind: "order", evidence: first.evidence });
    }
    if (duration !== null && match.completeness.state === "complete") {
      const resignation = match.timeline.find((event) => event.player === player.id && event.what === "Rendición");
      events.push({ seconds: resignation?.t_s ?? duration, label: resignation ? en.resigned : en.gameEnd,
        kind: "end", evidence: resignation?.evidence ?? header.duration_s.evidence });
    }
    return { player, events };
  });

  return <div className="obsidian-content" lang="en">
    {review.state === "insufficient" && <p role="status" className="empty">{headlineEmptyMessage(review.state)}</p>}
    {review.state !== "insufficient" && <div className="review-columns">
      <Panel title={en.strengths}>
        {strengths.length ? <FindingList items={strengths} context={context} show={setInterval} /> :
          <p className="empty">{match.identity.me === null ? en.noIdentityFindings : en.noStrengths}</p>}
      </Panel>
      <Panel title={en.improvements}>
        {improvements.length ? <FindingList items={improvements} context={context} show={setInterval} /> :
          <p className="empty">{match.identity.me === null ? en.noIdentityFindings : en.noImprovements}</p>}
      </Panel>
    </div>}
    <Panel title={en.strategicReview} actions={<Link href={detailPath(id, "strategy")}>{en.strategy}</Link>}>
      {strategic.length > 0 && <FindingList items={strategic} context={context} show={setInterval} />}
      {review.matchups.length > 0 && <ul className="review-matchups" aria-label="Matchups">
        {review.matchups.map((matchup) => <li key={matchup.opposing_line}>{matchupMessage(matchup)}</li>)}
      </ul>}
      {strategies.length > 0 && <>
        {allInsufficient ? <p className="empty">{en.insufficientStrategy}</p> : <>
          <p className="caption strategy-marker"><strong>{en.experimental}</strong> <EvidenceTag evidence="estimated" /></p>
          <ul className="strategy-summary">{strategies.map(({ player, read }) => {
            const present = levels.filter((level) => readable(read![level].status));
            return <li key={player.id}><PlayerKey player={player} />
              {present.length ? present.map((level) => <span key={level}>
                <small>{en[level]}</small>{levelMessage(read![level])}
              </span>) : <span>{en.noStrategyRead}</span>}
            </li>;
          })}</ul>
        </>}
      </>}
    </Panel>
    {(interval || lanes.some((lane) => lane.events.length > 0)) &&
      <div id="review-key-moments" ref={moments} tabIndex={-1} role="region" aria-label={en.keyMoments}>
        <Panel title={en.keyMoments}>
          <Lanes lanes={lanes} duration={duration ?? 0} highlight={interval} />
        </Panel>
      </div>}
    <Panel title={en.practise}>
      {practice.length > 0 ? <ul className="review-practice">{practice.map((item) => <li key={item.priority}>
        <strong>{habitMessage(String(item.params.habit ?? ""), item.params, context)}</strong>
        <EvidenceTag evidence={item.evidence} />
        <ShowInterval item={item} show={setInterval} />
        {sourceOf(item) && <EvidenceDetails item={sourceOf(item)!} context={context} />}
      </li>)}</ul> : <p className="empty">{practiceEmptyMessage(review.state, match.identity.state)}</p>}
    </Panel>
    <MatchMap seekRequest={interval} />
  </div>;
}

function ShowInterval({ item, show }: { item: Finding; show: SelectInterval }) {
  const interval = findingInterval(item);
  return interval && <button className="button review-window-button" type="button" aria-controls="review-key-moments"
    onClick={() => show({ ...interval })}>{showReviewWindow(interval.start, interval.end)}</button>;
}

function FindingList({ items, context, show }: {
  items: Finding[]; context: Parameters<typeof reviewFindingMessage>[1]; show: SelectInterval;
}) {
  return <ul className="review-findings">{items.map((item) => <li key={item.priority}>
    <strong>{reviewFindingMessage(item, context)}</strong>
    {considerMessage(item, context) && <p className="consider">Consider: {considerMessage(item, context)}</p>}
    <EvidenceTag evidence={item.evidence} />
    <ShowInterval item={item} show={show} />
    <EvidenceDetails item={item} context={context} />
  </li>)}</ul>;
}

function EvidenceDetails({ item, context }: {
  item: components["schemas"]["ReviewFinding"]; context: Parameters<typeof findingEvidence>[1];
}) {
  const detail = findingEvidence(item, context);
  return <details className="finding-evidence"><summary>Evidence</summary>
    <ul>{detail.values.map((value) => <li key={value}>{value}</li>)}</ul>
    <p>Source: {detail.sources.join("; ") || "recorded orders"}.</p>
    <p>{detail.limitation}</p>
  </details>;
}
