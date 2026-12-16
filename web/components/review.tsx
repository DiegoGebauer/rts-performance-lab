"use client";

import Link from "next/link";
import { useCallback, useRef, useState } from "react";
import { considerMessage, en, findingEvidence, habitMessage, levelMessage,
  reviewFindingMessage, practiceEmptyMessage, headlineEmptyMessage, matchupMessage, showReviewWindow } from "../lib/messages/en";
import { detailPath } from "./match";
import { EvidenceTag, Panel, PlayerKey } from "./obsidian";
import { ReviewTimeline } from "./obsidian/review-timeline";
import type { ReviewInterval, ReviewWindow } from "../lib/review-timeline";
import { MatchMap } from "./obsidian/map";
import { numeric, useReviewData } from "./obsidian/match-data";
import type { components } from "../lib/api-types";

const levels = ["opening", "transition", "plan"] as const;
const readable = (status: string) => ["classified", "ambiguous", "mixed"].includes(status);

type Finding = components["schemas"]["ReviewFinding"];
type SelectInterval = (window: ReviewWindow, focusTimeline?: boolean) => void;

function findingInterval(item: Finding): ReviewInterval | null {
  const start = item.params.threat_s ?? item.params.start_s ?? item.params.t_start;
  const end = item.params.end_s ?? item.params.t_end;
  return typeof start === "number" && typeof end === "number" && end >= start ? { start, end } : null;
}

export function Review() {
  const { id, match, visible, context } = useReviewData();
  const [interval, setInterval] = useState<ReviewWindow | null>(null);
  const [seekRequest, setSeekRequest] = useState<{ start: number } | null>(null);
  const moments = useRef<HTMLDivElement>(null);
  const instant = useRef<number | null>(null);
  const cursor = useRef<((seconds: number) => void) | null>(null);
  const subscribe = useCallback((listener: (seconds: number) => void) => {
    cursor.current = listener;
    if (instant.current !== null) listener(instant.current);
    return () => { cursor.current = null; };
  }, []);
  const reportTime = useCallback((seconds: number) => {
    instant.current = seconds;
    cursor.current?.(seconds);
  }, []);
  const seek = (seconds: number) => setSeekRequest({ start: seconds });
  const selectWindow: SelectInterval = (window, focusTimeline) => {
    setInterval({ ...window });
    seek(window.start);
    if (focusTimeline) {
      moments.current?.focus({ preventScroll: true });
      moments.current?.scrollIntoView({ block: "nearest" });
    }
  };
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
  const shown = [...improvements, ...strengths, ...practice, ...strategic];
  const additional = findings.filter((item) => findingInterval(item) && !shown.includes(item));
  // Los hallazgos sobre el mismo intervalo comparten número y marca.
  const windows = new Map<number, ReviewWindow>();
  const numbers = new Map<string, number>();
  for (const item of [...shown, ...additional]) {
    const span = findingInterval(item);
    if (!span || windows.has(item.priority)) continue;
    const key = `${span.start}:${span.end}`;
    if (!numbers.has(key)) numbers.set(key, numbers.size + 1);
    windows.set(item.priority, { ...span, priority: item.priority, number: numbers.get(key)!, evidence: item.evidence });
  }
  const selection = interval && windows.has(interval.priority) ? interval : null;
  const findingProps = { context, windows, selection, show: selectWindow };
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
  return <div className="obsidian-content review-page" lang="en">
    {review.state === "insufficient" && <p role="status" className="empty review-wide">{headlineEmptyMessage(review.state)}</p>}
    <div className="review-rail review-columns">
      {review.state !== "insufficient" && <>
        <Panel title={en.improvements} evidence={sharedEvidence(improvements)}>
          {improvements.length ? <FindingList items={improvements} {...findingProps} /> :
            <p className="empty">{match.identity.me === null ? en.noIdentityFindings : en.noImprovements}</p>}
        </Panel>
        <Panel title={en.strengths} evidence={sharedEvidence(strengths)}>
          {strengths.length ? <FindingList items={strengths} {...findingProps} /> :
            <p className="empty">{match.identity.me === null ? en.noIdentityFindings : en.noStrengths}</p>}
        </Panel>
      </>}
      <div className="review-practice-panel"><Panel title={en.practise} evidence={sharedEvidence(practice)}>
        {practice.length > 0 ? <ul className="review-practice">{practice.map((item) => {
          const window = windows.get(item.priority);
          return <li key={item.priority} data-selected={window && selection?.number === window.number}>
            <FindingTitle window={window} selection={selection} show={selectWindow}>
              {habitMessage(String(item.params.habit ?? ""), item.params, context)}
            </FindingTitle>
            <ShowInterval window={window} selection={selection} show={selectWindow} />
            {!sharedEvidence(practice) && <EvidenceTag evidence={item.evidence} />}
            {sourceOf(item) && <EvidenceDetails item={sourceOf(item)!} context={context} />}
          </li>;
        })}</ul> : <p className="empty">{practiceEmptyMessage(review.state, match.identity.state)}</p>}
      </Panel></div>
    </div>
    <div className="review-main">
      <div id="review-key-moments" ref={moments} tabIndex={-1} role="region" aria-label={en.keyMoments}>
        <Panel title={en.keyMoments}>
          <ReviewTimeline match={match} players={visible} duration={duration ?? 0} windows={[...windows.values()]}
            selection={selection} selectWindow={selectWindow} seek={seek} subscribe={subscribe} />
        </Panel>
      </div>
      <Panel title={en.strategicReview} evidence={sharedEvidence([...strategic, ...additional])} actions={<Link href={detailPath(id, "strategy")}>{en.strategy}</Link>}>
        {strategic.length + additional.length > 0 && <FindingList items={[...strategic, ...additional]} {...findingProps} />}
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
    </div>
    <div className="review-wide"><MatchMap seekRequest={seekRequest} onInstant={reportTime} /></div>
  </div>;
}

type WindowControls = { selection: ReviewWindow | null; show: SelectInterval };

function ShowInterval({ window, selection, show }: WindowControls & { window?: ReviewWindow }) {
  return window && <button className="button review-window-button" type="button" aria-controls="review-key-moments"
    aria-pressed={selection?.number === window.number} onClick={() => show(window, true)}>
    {showReviewWindow(window.start, window.end)}
  </button>;
}

function FindingTitle({ window, selection, show, children }: WindowControls & {
  window?: ReviewWindow; children: string;
}) {
  return window ? <button type="button" className="finding-title" aria-controls="review-key-moments"
    aria-pressed={selection?.number === window.number} onClick={() => show(window)}>
    <span className="finding-number">{window.number}</span> {children}
  </button> : <strong>{children}</strong>;
}

function FindingList({ items, context, windows, ...controls }: WindowControls & {
  items: Finding[]; context: Parameters<typeof reviewFindingMessage>[1]; windows: Map<number, ReviewWindow>;
}) {
  const common = sharedEvidence(items);
  return <ul className="review-findings">{items.map((item) => {
    const window = windows.get(item.priority);
    const consider = considerMessage(item, context);
    return <li key={item.priority} data-selected={window && controls.selection?.number === window.number}>
      <FindingTitle window={window} {...controls}>{reviewFindingMessage(item, context)}</FindingTitle>
      {consider && <p className="consider">Consider: {consider}</p>}
      <ShowInterval window={window} {...controls} />
      {!common && <EvidenceTag evidence={item.evidence} />}
      <EvidenceDetails item={item} context={context} />
    </li>;
  })}</ul>;
}

function sharedEvidence(items: readonly Finding[]) {
  return items.every((item) => item.evidence === items[0]?.evidence) ? items[0]?.evidence : undefined;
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
