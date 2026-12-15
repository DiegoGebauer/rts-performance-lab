import type { ReactNode } from "react";
import type { Evidence } from "../metric";
import { CivEmblem, LocalIcon } from "../local-icon";
import { en, evidenceMessage } from "../../lib/messages/en";

export type VisualPlayer = { name: string; color: string; civ?: string | null; muted?: boolean };

export function playerColor(player: VisualPlayer) {
  return player.muted ? "var(--player-gray)" : player.color;
}

const glyphs: Record<Evidence, string> = { observed: "●", reconstructed: "◐", estimated: "◌", unknown: "—" };
export function EvidenceTag({ evidence }: { evidence: Evidence }) {
  return <span className="evidence-tag" data-evidence={evidence}>
    <span aria-hidden="true">{glyphs[evidence]}</span> {evidenceMessage(evidence)}
  </span>;
}

export function Panel({ title, subtitle, evidence, actions, children, secondary = false }: {
  title: ReactNode; subtitle?: ReactNode; evidence?: Evidence; actions?: ReactNode; children: ReactNode; secondary?: boolean;
}) {
  return <section className={secondary ? "obsidian-panel review-secondary" : "obsidian-panel"}>
    <div className="panel-head">
      <div><h2>{title}</h2>{subtitle && <p className="caption">{subtitle}</p>}</div>
      {(actions || evidence) && <div className="panel-actions">
        {actions}{evidence && <EvidenceTag evidence={evidence} />}
      </div>}
    </div>
    {children}
  </section>;
}

export function Methodology({ children }: { children: ReactNode }) {
  return <details className="method"><summary>{en.investmentMethod}</summary>{children}</details>;
}

export function PlayerKey({ player, showCiv = false, identity = false }: {
  player: VisualPlayer; showCiv?: boolean; identity?: boolean;
}) {
  const color = playerColor(player);
  return <span className={identity ? "obsidian-player identity-player" : "obsidian-player"} data-muted={player.muted || undefined}>
    <CivEmblem civ={player.civ ?? null} color={color} size={identity ? 40 : 20} />
    <span>
      <span className="player-name"><i aria-hidden="true" style={{ backgroundColor: color }} />{player.name}</span>
      {showCiv && <small>{player.civ ?? en.unknownCiv}</small>}
    </span>
  </span>;
}

export function UnitIcon({ name }: { name: string | null }) {
  const initials = name?.trim().split(/[\s-]+/u).slice(0, 2).map((word) => word[0]).join("").toUpperCase();
  return <LocalIcon category="units" name={name} size={36} fallback={<span className="unit-initials">{initials || "—"}</span>} />;
}
