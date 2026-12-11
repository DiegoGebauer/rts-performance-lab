"use client";

import Link from "next/link";
import { useSelectedLayoutSegment } from "next/navigation";
import { createContext, useContext, useState, type ReactNode } from "react";
import { getMatch, matchPath, rememberProfile, requestMessage, setIdentity, type MatchAnalysis } from "../lib/api";
import { EvidenceMark } from "./metric";
import { EvidenceTag, PlayerKey as ObsidianPlayerKey } from "./obsidian";
import type { PlayerPair } from "../lib/comparison-pair";
import { formatTime } from "../lib/messages/en";

const teamColors = [
  "var(--player-blue)", "var(--player-red)", "var(--player-green)", "var(--player-yellow)",
  "var(--player-cyan)", "var(--player-purple)", "var(--player-gray)", "var(--player-orange)",
];
export const sections = [
  ["", "Match Review"], ["economy", "Economy"], ["military", "Military"],
  ["strategy", "Strategy"], ["performance", "Performance"],
];
const previousSections: Record<string, string> = {
  resumen: "", economia: "economy", militar: "military", actividad: "performance",
  "build-order": "strategy", tecnica: "data", timeline: "data",
};
export function detailPath(id: string, section: string) {
  const path = previousSections[section] ?? section;
  return matchPath(id) + (path ? "/" + path : "");
}
const suppressedLabels: Record<string, string> = {
  civ: "civilizaciones", map: "mapa", game_build: "build del juego",
  "age_ups.order_s": "órdenes de avance", "age_ups.effective_start_s": "inicio efectivo",
  "age_ups.queue_wait_s": "espera en cola", "age_ups.implied_speed": "velocidad implícita",
  production: "producción", idle_tc: "Idle TC", build_order: "build order",
  economy: "economía", "economy.villager_series": "acumulado de aldeanos",
  "economy.house_series": "acumulado de casas", "technical.idle_sensitivity": "sensibilidad de Idle TC",
  military: "militar", timeline: "timeline", comparison: "frente a frente",
};

function participants(match: MatchAnalysis) {
  const duel = match.header.duel_confirmed && match.players.length === 2;
  const me = match.players.find((p) => p.number === match.identity.me)?.number;
  const ordered = [...match.players].sort((a, b) => Number(b.number === me) - Number(a.number === me) || a.number - b.number);
  return ordered.map((p, index) => ({
    ...p,
    displayName: p.name || p.alias,
    label: p.name || (p.number === me ? "Tú" : duel && me !== undefined ? "Rival" : p.alias),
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

function MatchNotices({ match }: { match: MatchAnalysis }) {
  const { compatibility, completeness } = match;
  const reasons = completeness.state === "complete" ? [] : completeness.reasons;
  const notes = [...new Set([...reasons, ...compatibility.notes,
    ...compatibility.suppressed.map((item) => item.reason), ...match.warnings])]
    .filter((note) => note !== completeness.label);
  const unvalidated = compatibility.catalog === "unvalidated";
  const suppressed = [...new Set(compatibility.suppressed.map(({ field }) => suppressedLabels[field]).filter(Boolean))];
  if (completeness.state === "complete" && !unvalidated && !notes.length) return null;
  return <aside className="notice match-notice" aria-label="Calidad de la grabación">
    {completeness.state !== "complete" && <strong>{completeness.label}</strong>}
    {unvalidated && <strong>Versión sin validar</strong>}
    {notes.map((note) => <p key={note}>{note}</p>)}
    {suppressed.length > 0 && <p>Datos restringidos · {suppressed.join(", ")}</p>}
  </aside>;
}

export function playerCiv(player: Participant) {
  return typeof player.civ.value === "string" && player.civ.evidence !== "unknown" ? player.civ.value : null;
}

function identityName(player: Participant, me: number | null) {
  return player.number === me ? "You" : player.displayName;
}

function MatchIdentity() {
  const { match, players, pair, setPair } = useMatch();
  const { header, identity, result } = match;
  const duel = header.duel_confirmed && players.length === 2;
  const winner = result.state === "determined" && result.evidence !== "unknown"
    ? players.find((p) => p.number === result.winner) : undefined;
  const title = !winner ? "Result unknown" : identity.me === null ? `${winner.displayName} won`
    : winner.number === identity.me ? "Victory" : "Defeat";
  const duration = header.duration_s.evidence !== "unknown" && typeof header.duration_s.value === "number"
    ? formatTime(header.duration_s.value) : "Duration unknown";
  const map = header.map.evidence === "unknown" ? "Map unknown" : header.map.value;
  const mode = header.mode.value === "ranked_1v1" ? "1v1 ranked"
    : header.mode.value === "ranked_team" ? "Ranked team game" : "Mode unknown";
  const resigned = players.filter((p) => result.resigned.includes(p.number));
  const ending = resigned.length ? `${resigned.map((p) => identityName(p, identity.me)).join(", ")} resigned`
    : match.completeness.state === "complete" ? "Game ended" : "Ending unknown";
  const seal = (player: Participant, muted = false) => <ObsidianPlayerKey player={{
    name: !duel && player.number === identity.me ? `${player.displayName} (You)` : identityName(player, identity.me),
    color: player.color, civ: playerCiv(player), muted,
  }} showCiv identity />;

  return <div className="match-identity" lang="en">
    <div className="match-strip" data-duel={duel}>
      {duel && seal(players[0])}
      <div className="match-center">
        <h1 title={result.note ?? undefined}>{title} <EvidenceTag evidence={result.evidence} /></h1>
        <p className="match-meta">{ending} · <span data-evidence={header.duration_s.evidence}>{duration}</span>
          {" · "}<span data-evidence={header.map.evidence}>{map}</span>
          {" · "}<span data-evidence={header.mode.evidence}>{mode}</span></p>
      </div>
      {duel && seal(players[1])}
    </div>
    {!duel && players.length > 0 && <>
      <ul className="participant-list" aria-label="Participants">
        {players.map((player) => <li key={player.number}>{seal(player, !!pair && !pair.includes(player.number))}</li>)}
      </ul>
      {pair && <fieldset className="pair-picker controls">
        <legend>Compare participants</legend>
        {([0, 1] as const).map((side) => <label key={side}>{side === 0 ? "First participant" : "Second participant"}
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
    } catch (cause) {
      setError(requestMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return <header className="match-header">
    <MatchIdentity />
    <MatchNotices match={match} />
    {(identity.state === "unknown" || editing || identity.state === "manual" || recorder) && <div className="identity-bar">
      {identity.state === "unknown" && <strong>No sé cuál eres</strong>}
      {recorder && !editing && <>
        <span>Te identificamos como {recorder.displayName} porque la grabación se guardó desde su partida</span>
        <button className="button button-primary compact" disabled={busy} onClick={() => select(recorder.number, true)}>Sí, soy yo</button>
        <button className="button compact" disabled={busy} onClick={() => setEditing(true)}>No soy yo</button>
      </>}
      {(identity.state === "unknown" || editing) && <>
        {identity.note && identity.state === "unknown" && <span className="muted">{identity.note}</span>}
        {players.map((p) => <button className="button compact" key={p.number} disabled={busy}
          onClick={() => select(p.number)}>Soy {p.displayName}</button>)}
        {identity.state === "manual" && <button className="button compact" disabled={busy} onClick={() => select(null)}>Quitar selección</button>}
        <Link href="/ajustes">Ajustes</Link>
      </>}
      {identity.state === "manual" && <button className="text-button" type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>{editing ? "Cerrar" : "Cambiar"}</button>}
      {error && <span role="alert">{error}</span>}
    </div>}
    <nav className="match-nav" aria-label="Match sections" lang="en">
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
    {children}
  </MatchContext.Provider>;
}
