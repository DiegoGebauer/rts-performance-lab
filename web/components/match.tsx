"use client";

import Link from "next/link";
import { usePathname, useSearchParams, useSelectedLayoutSegment } from "next/navigation";
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { getMatch, matchPath, rememberProfile, setIdentity, type MatchAnalysis } from "../lib/api";
import { coachReview, readReviewTime } from "../lib/coach-review";
import type { ReviewInterval } from "../lib/review-timeline";
import { EvidenceMark } from "./metric";
import { EvidenceTag, PlayerKey as ObsidianPlayerKey } from "./obsidian";
import type { PlayerPair } from "../lib/comparison-pair";
import { en, formatTime, identifyMessage, playerMessage, recorderMessage, resignedMessage, winnerMessage } from "../lib/messages/en";

const teamColors = [
  "var(--player-blue)", "var(--player-red)", "var(--player-green)", "var(--player-yellow)",
  "var(--player-cyan)", "var(--player-purple)", "var(--player-gray)", "var(--player-orange)",
];
export const sections = [
  ["", en.review], ["map", en.tacticalMap], ["economy", en.economy], ["military", en.military],
  ["strategy", en.strategy], ["performance", en.execution],
];
const previousSections: Record<string, string> = {
  resumen: "", economia: "economy", militar: "military", actividad: "performance",
  "build-order": "strategy", tecnica: "data", timeline: "data",
};
export function detailPath(id: string, section: string) {
  const path = previousSections[section] ?? section;
  return matchPath(id) + (path ? "/" + path : "");
}
function participants(match: MatchAnalysis) {
  const duel = match.header.duel_confirmed && match.players.length === 2;
  const me = match.players.find((p) => p.number === match.identity.me)?.number;
  const ordered = [...match.players].sort((a, b) => Number(b.number === me) - Number(a.number === me) || a.number - b.number);
  return ordered.map((p, index) => ({
    ...p,
    displayName: p.name || playerMessage(p.number),
    label: p.name || (p.number === me ? en.you : duel && me !== undefined ? en.opponent : playerMessage(p.number)),
    color: teamColors[duel ? index : p.number - 1] ?? "var(--player-gray)",
  }));
}

export type Participant = ReturnType<typeof participants>[number];
const MatchContext = createContext<{
  id: string; match: MatchAnalysis; players: Participant[];
  pair: PlayerPair | null; setPair: (pair: PlayerPair) => void;
} | null>(null);

export function useMatch() {
  const context = useContext(MatchContext);
  if (!context) throw new Error("Falta el contexto de la partida.");
  return context;
}

export function PlayerKey({ player }: { player: Participant }) {
  return <span className="player-key"><i style={{ backgroundColor: player.color }} />{player.label}</span>;
}

export function EvidenceLegend() {
  return <details className="evidence-legend">
    <summary>Cómo leer la evidencia</summary>
    <div>
      <p><EvidenceMark evidence="observed" /> <strong>Observado.</strong> Registrado en la grabación.</p>
      <p><EvidenceMark evidence="reconstructed" /> <strong>Reconstruido.</strong> Derivado de los comandos.</p>
      <p><EvidenceMark evidence="estimated" /> Depende de supuestos.</p>
      <p><EvidenceMark evidence="unknown" /> El análisis carece del dato.</p>
    </div>
  </details>;
}

function MatchNotices({ match, id }: { match: MatchAnalysis; id: string }) {
  const { compatibility, completeness } = match;
  const unvalidated = compatibility.catalog === "unvalidated";
  if (completeness.state === "complete" && !unvalidated && !match.warnings.length) return null;
  const details = [...new Set([...completeness.reasons, ...compatibility.notes, ...match.warnings])];
  return <aside className="notice match-notice" aria-label={en.quality}>
    {completeness.state !== "complete" && <strong>{en[completeness.state]}</strong>}
    {unvalidated && <strong>{en.unvalidated}</strong>}
    {details.length > 0 && <details className="match-quality-details">
      <summary>{en.quality}</summary>
      <ul>{details.map((detail) => <li key={detail}>{detail}</li>)}</ul>
    </details>}
    <Link href={detailPath(id, "data")}>{en.data}</Link>
  </aside>;
}
export function playerCiv(player: Participant) {
  return typeof player.civ.value === "string" && player.civ.evidence !== "unknown" ? player.civ.value : null;
}

function identityName(player: Participant, me: number | null) {
  return player.number === me ? en.you : player.displayName;
}

function MatchIdentity() {
  const { match, players, pair, setPair } = useMatch();
  const { header, identity, result } = match;
  const duel = header.duel_confirmed && players.length === 2;
  const winner = result.state === "determined" && result.evidence !== "unknown"
    ? players.find((p) => p.number === result.winner) : undefined;
  const title = !winner ? en.unknownResult : identity.me === null ? winnerMessage(winner.displayName)
    : winner.number === identity.me ? en.victory : en.defeat;
  const duration = header.duration_s.evidence !== "unknown" && typeof header.duration_s.value === "number"
    ? formatTime(header.duration_s.value) : en.unknownDuration;
  const map = header.map.evidence === "unknown" ? en.unknownMap : header.map.value;
  const mode = header.mode.value === "ranked_1v1" ? en.rankedDuel
    : header.mode.value === "ranked_team" ? en.rankedTeam : en.unknownMode;
  const resigned = players.filter((p) => result.resigned.includes(p.number));
  const ending = resigned.length ? resignedMessage(resigned.map((p) => identityName(p, identity.me)).join(", "))
    : match.completeness.state === "complete" ? en.gameEnd : en.unknownEnding;
  const seal = (player: Participant, muted = false) => <ObsidianPlayerKey player={{
    name: !duel && player.number === identity.me ? `${player.displayName} (${en.you})` : identityName(player, identity.me),
    color: player.color, civ: playerCiv(player), muted,
  }} showCiv identity />;

  return <div className="match-identity" lang="en">
    <div className="match-strip" data-duel={duel}>
      {duel && seal(players[0])}
      <div className="match-center">
        <h1>{title}{winner && <> <EvidenceTag evidence={result.evidence} /></>}</h1>
        <p className="match-meta">{ending} · <span data-evidence={header.duration_s.evidence}>{duration}</span>
          {" · "}<span data-evidence={header.map.evidence}>{map}</span>
          {" · "}<span data-evidence={header.mode.evidence}>{mode}</span></p>
      </div>
      {duel && seal(players[1])}
    </div>
    {!duel && players.length > 0 && <>
      <ul className="participant-list" aria-label={en.participants}>
        {players.map((player) => <li key={player.number}>{seal(player, !!pair && !pair.includes(player.number))}</li>)}
      </ul>
      {pair && <fieldset className="pair-picker controls">
        <legend>{en.compare}</legend>
        {([0, 1] as const).map((side) => <label key={side}>{side === 0 ? en.first : en.second}
          <select value={pair[side]} onChange={(event) => {
            const value = Number(event.target.value);
            setPair(side === 0 ? [value, pair[1]] : [pair[0], value]);
          }}>
            {players.map((p) => <option key={p.number} value={p.number} disabled={p.number === pair[1 - side]}>
              {identityName(p, identity.me)}
            </option>)}
          </select>
        </label>)}
      </fieldset>}
    </>}
  </div>;
}

function MatchHeader({ update }: { update: (match: MatchAnalysis) => void }) {
  const { id, match, players } = useMatch();
  const segment = useSelectedLayoutSegment();
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { identity } = match;
  const recorder = identity.state === "recorder" ? players.find((p) => p.number === identity.recorder) : undefined;

  async function select(player: number | null, remember = false) {
    setBusy(true);
    setError("");
    try {
      if (remember && player !== null) await rememberProfile(id, player);
      else await setIdentity(id, player);
      update(await getMatch(id));
      setEditing(false);
    } catch {
      setError(en.updateError);
    } finally {
      setBusy(false);
    }
  }

  return <header className="match-header">
    <MatchIdentity />
    <MatchNotices match={match} id={id} />
    {(identity.state === "unknown" || editing || identity.state === "manual" || recorder) && <div className="identity-bar">
      {identity.state === "unknown" && <strong>{en.unknownIdentity}</strong>}
      {recorder && !editing && <>
        <span>{recorderMessage(recorder.displayName)}</span>
        <button className="button button-primary compact" disabled={busy} onClick={() => select(recorder.number, true)}>{en.confirmIdentity}</button>
        <button className="button compact" disabled={busy} onClick={() => setEditing(true)}>{en.editIdentity}</button>
      </>}
      {(identity.state === "unknown" || editing) && <>
        {players.map((p) => <button className="button compact" key={p.number} disabled={busy}
          onClick={() => select(p.number)}>{identifyMessage(p.displayName)}</button>)}
        {identity.state === "manual" && <button className="button compact" disabled={busy} onClick={() => select(null)}>{en.clearIdentity}</button>}
        <Link href="/ajustes">{en.settings}</Link>
      </>}
      {identity.state === "manual" && <button className="text-button" type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>{editing ? en.close : en.change}</button>}
      {error && <span role="alert">{error}</span>}
    </div>}
    <nav className="match-nav" aria-label={en.tabs} lang="en">
      {sections.map(([path, label]) => <Link key={path} href={matchPath(id) + (path ? "/" + path : "")}
        aria-current={(segment ?? "") === path ? "page" : undefined}>{label}</Link>)}
    </nav>
  </header>;
}

export function MatchScope({ id, initialMatch, children }: { id: string; initialMatch: MatchAnalysis; children: ReactNode }) {
  const [override, setOverride] = useState<{ previous: MatchAnalysis; updated: MatchAnalysis }>();
  const match = override?.previous === initialMatch ? override.updated : initialMatch;
  const [selection, setSelection] = useState<{ me: number | null; pair: PlayerPair }>();
  const players = participants(match);
  const defaultPair: PlayerPair | null = players.length >= 2 ? [players[0].number, players[1].number] : null;
  const duel = match.header.duel_confirmed && players.length === 2;
  const pair = !duel && selection?.me === match.identity.me ? selection.pair : defaultPair;
  return <MatchContext.Provider value={{
    id, match, players, pair, setPair: (selected) => setSelection({ me: match.identity.me, pair: selected }),
  }}>
    <MatchHeader update={(updated) => setOverride({ previous: initialMatch, updated })} />
    <MatchTimeScope match={match}>{children}</MatchTimeScope>
  </MatchContext.Provider>;
}

type MatchTime = {
  interval: ReviewInterval | null;
  seconds: number | null;
  seekVersion: number;
};
const MatchTimeContext = createContext<(MatchTime & {
  coach: ReturnType<typeof coachReview>;
  selected: ReturnType<typeof coachReview>["intervals"][number] | undefined;
  selectWindow: (interval: ReviewInterval) => void;
  setSeconds: (seconds: number) => void;
}) | null>(null);

export function useMatchTime() {
  const context = useContext(MatchTimeContext);
  if (!context) throw new Error("Match time requires a match.");
  return context;
}

function MatchTimeScope({ match, children }: { match: MatchAnalysis; children: ReactNode }) {
  const pathname = usePathname();
  const params = useSearchParams();
  const query = params.toString();
  const location = pathname + "?" + query;
  const [previous, setPrevious] = useState<string>();
  const [time, setTime] = useState<MatchTime>({ interval: null, seconds: null, seekVersion: 0 });
  const coach = useMemo(() => coachReview(match.review), [match.review]);
  const setSeconds = useCallback((seconds: number) => {
    setTime((current) => current.seconds === seconds ? current : { ...current, seconds });
  }, [setTime]);
  const duration = match.header.duration_s;
  if (location !== previous) {
    setPrevious(location);
    const requested = readReviewTime(new URLSearchParams(query),
      duration.evidence !== "unknown" && typeof duration.value === "number" ? duration.value : null);
    if (requested.seconds !== null) setTime({
      interval: requested.interval ?? time.interval, seconds: requested.seconds, seekVersion: time.seekVersion + 1,
    });
  }
  return <MatchTimeContext.Provider value={{
    ...time, coach,
    selected: coach.intervals.find(({ window }) => window.start === time.interval?.start && window.end === time.interval?.end),
    selectWindow: (interval) => setTime((current) => ({
      interval, seconds: interval.start, seekVersion: current.seekVersion + 1,
    })),
    setSeconds,
  }}>{children}</MatchTimeContext.Provider>;
}
