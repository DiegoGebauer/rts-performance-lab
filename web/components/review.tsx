"use client";

import Link from "next/link";
import { useRef } from "react";
import { coherenceMessage, considerMessage, en, findingEvidence, habitMessage, levelMessage,
  reviewFindingMessage, practiceEmptyMessage, headlineEmptyMessage, matchupMessage, performanceHabit, showReviewWindow } from "../lib/messages/en";
import { detailPath, useMatchTime } from "./match";
import { EvidenceTag, Panel, PlayerKey } from "./obsidian";
import { ReviewTimeline } from "./obsidian/review-timeline";
import type { ReviewWindow } from "../lib/review-timeline";
import { coherenceNotEvaluated, groupReviewChecks, type ReviewFinding as Finding, type ReviewSelection } from "../lib/coach-review";
import { numeric, useReviewData } from "./obsidian/match-data";
import { hasIdleTc } from "../lib/data-coverage";

const levels = ["opening", "transition", "plan"] as const;
const readable = (status: string) => ["classified", "ambiguous", "mixed"].includes(status);

type SelectInterval = (window: ReviewWindow, focusTimeline?: boolean) => void;

export function Review() {
  const { id, match, visible, context } = useReviewData();
  const { coach, interval, seconds, selected, setSeconds, selectWindow } = useMatchTime();
  const { improvements, strengths, strategic, coherence, practice, moments, windows, intervals } = coach;
  const timeline = useRef<HTMLDivElement>(null);
  const show: SelectInterval = (window, focusTimeline) => {
    selectWindow(window);
    if (focusTimeline) {
      timeline.current?.focus({ preventScroll: true });
      timeline.current?.scrollIntoView({ block: "nearest" });
    }
  };
  const { review, header } = match;
  const selection: ReviewSelection | null = interval && (selected?.window ?? { ...interval, evidence: "unknown" });
  const findingProps = { context, windows, selection, show, mapPath: detailPath(id, "map") };
  const keyMoments = moments.length > 0 && <Panel title={en.keyMoments}>
    <FindingList items={moments.slice(0, 4)} {...findingProps} neutral />
    {moments.length > 4 && <details className="method"><summary>Show {moments.length - 4} more</summary>
      <FindingList items={moments.slice(4)} {...findingProps} neutral />
    </details>}
  </Panel>;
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
  const notEvaluated = strategies.length > 0 && !allInsufficient && coherenceNotEvaluated(review.checks);
  const showImprovements = review.state !== "insufficient" || (match.identity.me !== null && !!review.checks?.length);
  return <div className="obsidian-content review-page" lang="en">
    {review.state === "insufficient" && <p role="status" className="empty review-wide">{headlineEmptyMessage(review.state)}</p>}
    <div className="review-rail review-columns">
      {!improvements.length && keyMoments}
      {showImprovements &&
        <Panel title={en.improvements} evidence={sharedEvidence(improvements)}>
          {improvements.length ? <FindingList items={improvements} {...findingProps} /> : review.state !== "insufficient" &&
            <p className="empty">{match.identity.me === null ? en.noIdentityFindings : en.noImprovements}</p>}
          {match.identity.me !== null && <CoachCoverage checks={review.checks} />}
        </Panel>}
      {improvements.length > 0 && keyMoments}
      {review.state !== "insufficient" &&
        <Panel title={en.strengths} evidence={sharedEvidence(strengths)}>
          {strengths.length ? <FindingList items={strengths} {...findingProps} /> :
            <p className="empty">{match.identity.me === null ? en.noIdentityFindings : en.noStrengths}</p>}
        </Panel>}
      <div className="review-practice-panel"><Panel title={en.practise} evidence={sharedEvidence(practice)}>
        {practice.length > 0 ? <ul className="review-practice">{practice.map((item) => {
          const window = windows.get(item.priority);
          return <li key={item.priority} data-selected={window && selection?.number === window.number}>
            <FindingTitle window={window} {...findingProps}>
              {habitMessage(String(item.params.habit ?? ""), item.params, context)}
            </FindingTitle>
            <ShowInterval window={window} {...findingProps} />
            {!sharedEvidence(practice) && <EvidenceTag evidence={item.evidence} />}
            {sourceOf(item) && <EvidenceDetails item={sourceOf(item)!} context={context} />}
          </li>;
        })}</ul> : <p className="empty">{practiceEmptyMessage(review.state, match.identity.state)}</p>}
      </Panel></div>
    </div>
    <div className="review-main">
      <div id="review-match-timeline" ref={timeline} tabIndex={-1} role="region" aria-label={en.matchTimeline}>
        <Panel title={en.matchTimeline}>
          <ReviewTimeline match={match} players={visible} duration={duration ?? 0} windows={intervals.map(({ window }) => window)}
            selection={selection} selectWindow={show} seek={setSeconds} mapTime={seconds} />
        </Panel>
      </div>
      {coherence.length > 0 && <Panel title={en.strategicCoherence} evidence="estimated">
        <p className="caption">{en.experimental}</p>
        <FindingList items={coherence} {...findingProps} neutral />
      </Panel>}
      {(strategic.length > 0 || review.matchups.length > 0 || strategies.length > 0) &&
      <Panel title={en.strategicReview} evidence={sharedEvidence(strategic)} actions={<Link href={detailPath(id, "strategy")}>{en.strategy}</Link>}>
        {strategic.length > 0 && <FindingList items={strategic} {...findingProps} />}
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
          {notEvaluated && <p className="caption" role="note">{en.coherenceNotEvaluated}</p>}
        </>}
      </Panel>}
    </div>
    <p className="review-wide caption"><Link href={detailPath(id, "data") + "#data-coverage"}>
      {hasIdleTc(match) ? "Core KPI coverage: 1 of 6 estimated" : "Core KPI coverage: 0 of 6"}
    </Link></p>
  </div>;
}

type WindowControls = { selection: ReviewSelection | null; show: SelectInterval; mapPath: string };

function ShowInterval({ window, selection, show, mapPath }: WindowControls & { window?: ReviewWindow }) {
  return window && <div className="review-window-actions">
    <button className="button review-window-button" type="button" aria-controls="review-match-timeline"
      aria-pressed={selection?.number === window.number} onClick={() => show(window, true)}>
      {showReviewWindow(window.start, window.end)}
    </button>
    <Link href={`${mapPath}?from=${window.start}&to=${window.end}`} onNavigate={() => show(window)}>View on map</Link>
  </div>;
}

function FindingTitle({ window, selection, show, children }: WindowControls & {
  window?: ReviewWindow; children: string;
}) {
  return window ? <button type="button" className="finding-title" aria-controls="review-match-timeline"
    aria-pressed={selection?.number === window.number} onClick={() => show(window)}>
    <span className="finding-number">{window.number}</span> {children}
  </button> : <strong>{children}</strong>;
}

function FindingList({ items, context, windows, neutral = false, ...controls }: WindowControls & {
  items: Finding[]; neutral?: boolean; context: Parameters<typeof reviewFindingMessage>[1]; windows: Map<number, ReviewWindow>;
}) {
  const common = sharedEvidence(items);
  return <ul className="review-findings">{items.map((item) => {
    const window = windows.get(item.priority);
    const consider = neutral ? undefined : considerMessage(item, context);
    return <li key={item.priority} data-selected={window && controls.selection?.number === window.number}>
      <FindingTitle window={window} {...controls}>{reviewFindingMessage(item, context)}</FindingTitle>
      {consider && <p className="consider">Consider: {consider}</p>}
      <ShowInterval window={window} {...controls} />
      {(neutral || !common) && <EvidenceTag evidence={item.evidence} />}
      <EvidenceDetails item={item} context={context} />
    </li>;
  })}</ul>;
}

function sharedEvidence(items: readonly Finding[]) {
  return items.every((item) => item.evidence === items[0]?.evidence) ? items[0]?.evidence : undefined;
}

function EvidenceDetails({ item, context }: {
  item: Finding; context: Parameters<typeof findingEvidence>[1];
}) {
  if (item.theme === "coherence") {
    const { parts } = coherenceMessage(item);
    return <details className="finding-evidence"><summary>{en.coherenceDetails}</summary>
      {parts.map(([title, body]) => <p key={title} className="whitespace-pre-line"><strong>{title}</strong><br />{body}</p>)}
    </details>;
  }
  const detail = findingEvidence(item, context);
  return <details className="finding-evidence"><summary>Evidence</summary>
    <ul>{detail.values.map((value) => <li key={value}>{value}</li>)}</ul>
    <p>Source: {detail.sources.join("; ") || "recorded orders"}.</p>
    <p>{detail.limitation}</p>
  </details>;
}

const checkLabels = {
  flagged: "flagged", clear: "clear", insufficient: "insufficient data", no_opportunity: "no opportunity",
};

function CoachCoverage({ checks }: { checks?: Parameters<typeof groupReviewChecks>[0] }) {
  if (!checks?.length) return null;
  const groups = groupReviewChecks(checks);
  const statuses = Object.keys(groups) as (keyof typeof groups)[];
  return <details className="method coach-coverage">
    <summary>Coach coverage · {statuses.map((status) => `${groups[status].length} ${checkLabels[status]}`).join(" · ")}</summary>
    <p className="caption">Clear means the Coach ran the check. It found no issue on an improvement check or no qualifying strength on a strength check. Each check covers a specific part of play.</p>
    {statuses.filter((status) => groups[status].length > 0).map((status) => <div key={status}>
      <h3>{checkLabels[status]}</h3>
      <ul>{groups[status].map((check) => <li key={`${check.id}:${check.verdict}`}>
        {performanceHabit(check.id, check.verdict)}
      </li>)}</ul>
    </div>)}
  </details>;
}
