import { en, formatTime } from "../../lib/messages/en";
import type { ReviewInterval, TrackPlayer } from "../../lib/review-timeline";
import { EvidenceTag, PlayerKey } from "./index";
import type { Evidence } from "../metric";

const kinds = {
  arrival: { glyph: "◆", label: en.ageArrival }, click: { glyph: "◇", label: en.ageClick },
  order: { glyph: "○", label: en.firstUnit }, end: { glyph: "□", label: en.gameEnd },
};
export type LaneEvent = { seconds: number; label: string; kind: keyof typeof kinds; evidence: Evidence; detail?: string };
type Lane = { player: TrackPlayer; events: readonly LaneEvent[] };

export function KeyMomentsList({ lanes, highlight, seek }: {
  lanes: readonly Lane[]; highlight: ReviewInterval | null; seek: (seconds: number) => void;
}) {
  return <>
    <details className="method lanes-description"><summary>{en.momentsByPlayer}</summary>
      <LaneList lanes={lanes} highlight={highlight} seek={seek} />
    </details>
    <div className="lanes-mobile"><h3>{en.momentsByPlayer}</h3><LaneList lanes={lanes} highlight={highlight} seek={seek} /></div>
  </>;
}

function LaneList({ lanes, highlight, seek }: {
  lanes: readonly Lane[]; highlight: ReviewInterval | null; seek: (seconds: number) => void;
}) {
  return lanes.map(({ player, events }) => <div className="lane-list" key={player.id}>
    <h3><PlayerKey player={player} /></h3>
    <ol>{[...events].sort((a, b) => a.seconds - b.seconds).map((event, index) => <li key={index}
      className={highlight && event.seconds >= highlight.start && event.seconds <= highlight.end ? "lane-event-highlight" : undefined}>
      <button type="button" className="text-button" onClick={() => seek(event.seconds)}><time>{formatTime(event.seconds)}</time></button>
      <span aria-hidden="true">{kinds[event.kind].glyph}</span>
      <span>{event.label}<span className="sr-only"> ({kinds[event.kind].label})</span> <EvidenceTag evidence={event.evidence} />
        {event.detail && <> · {event.detail}</>}</span>
    </li>)}</ol>
  </div>);
}
