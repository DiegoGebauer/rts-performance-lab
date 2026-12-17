"use client";

import Link from "next/link";
import { ageMessages, formatTime, highlightedReviewWindow, reviewFindingMessage } from "../../lib/messages/en";
import { detailPath, useMatchTime } from "../match";
import { EvidenceTag, Panel } from "./index";
import { MatchMap } from "./map";
import { numeric, useReviewData } from "./match-data";

export function TacticalMap() {
  const { id, match, name, context } = useReviewData();
  const { coach, interval, selected, selectWindow } = useMatchTime();
  const ages = match.age_ups.flatMap(({ arrival_s, age, player }) => {
    const seconds = numeric(arrival_s);
    return arrival_s.evidence === "observed" && seconds !== null ? [{ age, player, seconds }] : [];
  }).sort((a, b) => a.seconds - b.seconds);
  return <div className="obsidian-content" lang="en">
    <Panel title="Coach windows" actions={<Link href={detailPath(id, "")}>Back to review</Link>}>
      {coach.intervals.length > 0 ? <div className="map-coach-windows">
        {coach.intervals.map(({ window, finding }) => <button className="button" type="button" key={window.number}
          aria-label={`Review window ${window.number} · ${reviewFindingMessage(finding, context)} · ${formatTime(window.start)}–${formatTime(window.end)}`}
          aria-pressed={selected?.window.number === window.number} onClick={() => selectWindow(window)}>
          <span className="finding-number">{window.number}</span> {formatTime(window.start)}–{formatTime(window.end)}
        </button>)}
      </div> : <p className="caption">No Coach windows for this match.</p>}
      {interval && <p className="map-coach-selection" role="status">
        {selected && <strong>{reviewFindingMessage(selected.finding, context)} </strong>}
        {highlightedReviewWindow(interval.start, interval.end)}
        {selected && <> <EvidenceTag evidence={selected.window.evidence} /></>}
      </p>}
      {ages.length > 0 && <div className="map-coach-ages">
        <strong>Observed age arrivals</strong>
        <ul>{ages.map(({ age, player, seconds }) => <li key={`${player}:${age}:${seconds}`}>
          {formatTime(seconds)} · {name(player)} · {ageMessages[age]}
        </li>)}</ul>
      </div>}
    </Panel>
    <MatchMap />
  </div>;
}
