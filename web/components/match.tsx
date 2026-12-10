"use client";

import Link from "next/link";
import { useSelectedLayoutSegment } from "next/navigation";
import { createContext, useContext, useState, type ReactNode } from "react";
import { getMatch, matchPath, rememberProfile, requestMessage, setIdentity, type MatchAnalysis } from "../lib/api";
import { presentMetric } from "../lib/evidence";
import { modeLabel } from "../lib/match-labels";
import { EvidenceMark, Metric } from "./metric";
import { CivEmblem } from "./local-icon";

const colors = ["#3f74e0", "#e0483d", "#2fa32f", "#e6c929", "#42dce1", "#ab55cd", "#9a9a9a", "#e98631"];
export const sections = [["", "Informe"], ["resumen", "Resumen"], ["economia", "Economía"], ["militar", "Militar"], ["build-order", "Build order"],
  ["timeline", "Timeline"], ["actividad", "Actividad"], ["tecnica", "Técnica"]];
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
  return ordered.map((p) => ({
    ...p,
    displayName: p.name || p.alias,
    label: p.name || (p.number === me ? "Tú" : duel && me !== undefined ? "Rival" : p.alias),
    color: colors[p.number - 1] ?? "#9a9a9a",
  }));
}

export type Participant = ReturnType<typeof participants>[number];
const MatchContext = createContext<{ id: string; match: MatchAnalysis; players: Participant[] } | null>(null);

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

function ParticipantSeal({ player, compactMissing, civReason }: {
  player: Participant; compactMissing: boolean; civReason?: string;
}) {
  return <div className="participant-seal" style={{ borderColor: player.color }}>
    <CivEmblem civ={playerCiv(player)} color={player.color} />
    <div><div className="civilization"><Metric data={player.civ} fallback={civReason} showMissingReason={!compactMissing} /></div>
      <div className="participant-meta"><PlayerKey player={player} /><span>Rating <Metric data={player.rating} showMissingReason={!compactMissing} /></span></div>
    </div>
  </div>;
}

export function playerCiv(player: Participant) {
  return typeof player.civ.value === "string" && player.civ.evidence !== "unknown" ? player.civ.value : null;
}

export function verdict(match: MatchAnalysis) {
  const { result, identity, coach } = match;
  const outcome = coach.summary[0];
  const winner = match.players.find((p) => p.number === result.winner);
  const winnerText = winner ? `Ganó ${winner.name || winner.alias}` : "Ganador no determinado";
  return {
    title: winner && identity.me !== null ? (result.winner === identity.me ? "Victoria" : "Derrota") : winnerText,
    detail: outcome?.detail || result.note,
    note: winner && identity.me !== null ? "Inferida de una rendición" : null,
  };
}

function MatchHeader({ update }: { update: (match: MatchAnalysis) => void }) {
  const { id, match, players } = useMatch();
  const segment = useSelectedLayoutSegment();
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { result, identity, header } = match;
  const unvalidated = match.compatibility.catalog === "unvalidated";
  const hasMissingFields = [header.map, ...players.flatMap((p) => [p.civ, p.rating])]
    .some((data) => !presentMetric(data).available);
  const suppressedReason = (field: string) => match.compatibility.suppressed.find((item) => item.field === field)?.reason;
  const { title, detail, note } = verdict(match);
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
    {segment !== null && <div className="match-strip" data-duel={header.duel_confirmed}>
      {players[0] && <ParticipantSeal player={players[0]} compactMissing={unvalidated} civReason={suppressedReason("civ")} />}
      <div className="match-center">
        <strong title={result.note ?? undefined} data-evidence={result.evidence}>{title}</strong>
        <small>{detail}</small>{note && <small>{note}</small>}
        <div className="match-meta">
          <Metric data={header.map} fallback={suppressedReason("map")} showMissingReason={!unvalidated} /><span aria-hidden="true">·</span>
          <Metric data={header.duration_s} /><span aria-hidden="true">·</span>
          <Metric data={{ ...header.mode, value: modeLabel(header.mode.value) }} />
          {match.completeness.state === "complete" && <>
            <span aria-hidden="true">·</span>
            <span title={match.completeness.reasons.join(" ")}>{match.completeness.label}</span>
          </>}
        </div>
        {unvalidated && hasMissingFields && <small>Datos no disponibles en esta versión</small>}
      </div>
      {players.slice(1).map((p) => <ParticipantSeal key={p.number} player={p} compactMissing={unvalidated} civReason={suppressedReason("civ")} />)}
    </div>}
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
    <nav className="match-nav" aria-label="Secciones de la partida">
      {sections.map(([path, label]) => <Link key={path} href={matchPath(id) + (path ? "/" + path : "")}
        aria-current={(segment ?? "") === path ? "page" : undefined}>{label}</Link>)}
    </nav>
  </header>;
}

export function MatchScope({ id, initialMatch, children }: { id: string; initialMatch: MatchAnalysis; children: ReactNode }) {
  const [override, setOverride] = useState<{ previous: MatchAnalysis; updated: MatchAnalysis }>();
  const match = override?.previous === initialMatch ? override.updated : initialMatch;
  return <MatchContext.Provider value={{ id, match, players: participants(match) }}>
    <MatchHeader update={(updated) => setOverride({ previous: initialMatch, updated })} />
    {children}
  </MatchContext.Provider>;
}
