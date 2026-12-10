"use client";

import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";
import { matchPath } from "../lib/api";
import type { components } from "../lib/api-types";
import { clock } from "../lib/match-events";
import { EventIcon } from "./events";
import { CivEmblem, LocalIcon } from "./local-icon";
import { playerCiv, sections, useMatch, verdict, type Participant } from "./match";
import { EvidenceMark, Method } from "./metric";

type Item = components["schemas"]["CoachItem"];
const labels: Record<Item["type"], string> = {
  fact: "Hecho", difference: "Diferencia", verified_error: "Error verificado",
  hypothesis: "Hipótesis", recommendation: "Recomendación",
};

function Entry({ item, children }: { item: Item; children?: ReactNode }) {
  const { id } = useMatch();
  const label = sections.find(([path]) => path === item.section)?.[1];
  const icon = item.icon;
  return <article className="coach-entry" data-type={item.type}>
    <div className="coach-kind">{labels[item.type]} <EvidenceMark evidence={item.evidence} /></div>
    <h3>{icon && <LocalIcon {...icon} fallback={<EventIcon kind={icon.category === "units" ? "train"
      : icon.category === "buildings" ? "build" : "research"} />} />}{item.title}</h3>
    <p>{item.detail}</p>
    {children}
    <Method><p>{item.calculation}</p>
      <Link href={`${matchPath(id)}/${item.section}`}>{label}</Link>
    </Method>
  </article>;
}

function Crest({ player, own }: { player: Participant; own: boolean }) {
  const civ = playerCiv(player);
  return <div className="coach-crest" style={{ "--player-color": player.color } as CSSProperties}>
    <CivEmblem civ={civ} color={player.color} size={76} />
    <strong>{player.displayName}{own && <small className="coach-role">Tú</small>}</strong>
    {civ && <span>{civ}</span>}
  </div>;
}

function Moments({ moments, duration }: { moments: Item[]; duration: number | null }) {
  const dated = moments.flatMap((item) => typeof item.t_s === "number" ? [{ item, time: item.t_s }] : []);
  const percentages = duration && duration > 0 ? dated.map(({ time }) => 100 * Math.max(0, Math.min(1, time / duration))) : [];
  const lanes: number[] = [];
  const marks = percentages.map((pct) => {
    const free = lanes.findIndex((previous) => pct - previous >= 8);
    const lane = free < 0 ? lanes.length : free;
    lanes[lane] = pct;
    return { pct, lane };
  });
  return <section className="coach-section">
    <h2>Momentos para revisar</h2>
    {marks.length > 0 && duration !== null && <div className="coach-timeline" aria-label="Momentos en el tiempo de partida">
      <div className="coach-track" style={{ "--lanes": lanes.length } as CSSProperties}>
        {marks.map(({ pct, lane }, i) => <a key={i} href={`#momento-${i + 1}`} className="coach-mark"
          style={{ "--position": `${pct}%`, "--lane": lane } as CSSProperties}
          aria-label={`${i + 1}. ${dated[i].item.title} en el ${clock(dated[i].time)}`}>{i + 1}</a>)}
      </div>
      <div className="coach-track-labels"><span>0:00</span><span>{clock(duration)}</span></div>
    </div>}
    <ol className="coach-moments">
      {dated.map(({ item, time }, i) => <li key={i} id={`momento-${i + 1}`}>
        <div className="coach-time"><span>{i + 1}</span><time>{clock(time)}</time></div>
        <Entry item={item} />
      </li>)}
    </ol>
  </section>;
}

function Findings({ title, items, empty }: { title: string; items: Item[]; empty?: string }) {
  return <section className="coach-section">
    <h2>{title}</h2>
    {items.map((item, i) => <Entry key={i} item={item} />)}
    {items.length === 0 && empty && <p className="muted">{empty}</p>}
  </section>;
}

export function CoachReport() {
  const { id, match, players } = useMatch();
  const { coach, header } = match;
  const { title, detail, note } = verdict(match);
  const duration = header.duration_s.evidence !== "unknown" && typeof header.duration_s.value === "number" ? header.duration_s.value : null;
  const openings = coach.summary.filter((item) => item.type === "hypothesis");
  const context = coach.summary.slice(1).find((item) => item.type === "fact");
  const summaryDetails = coach.summary.slice(1).filter((item) => item !== context && item.type !== "hypothesis");
  const duel = header.duel_confirmed && players.length === 2;
  const left = duel ? players[0] : undefined;
  const right = duel ? players[1] : undefined;
  const me = match.identity.state === "recorder" ? null : match.identity.me;
  const selected = duel ? undefined : players.find((player) => player.number === me);
  return <div className="coach-report" data-state={coach.state}>
    <section className="coach-verdict" data-duel={duel}>
      {left && <Crest player={left} own={left.number === me} />}
      <div className="coach-verdict-text" data-evidence={match.result.evidence}>
        <h1>{title}</h1>
        {detail && <p>{detail}</p>}
        {note && <small>{note}</small>}
        {coach.summary[0] && <Method><p>{coach.summary[0].calculation}</p>
          <Link href={`${matchPath(id)}/${coach.summary[0].section}`}>Ver detalle</Link>
        </Method>}
      </div>
      {right && <Crest player={right} own={right.number === me} />}
    </section>
    <section className="coach-reading" aria-label="Lectura de la partida">
      {context && <p data-evidence={context.evidence}>{context.detail} <EvidenceMark evidence={context.evidence} /></p>}
      {selected && <p>Juegas como {selected.displayName}.</p>}
      {openings.length > 0 && <p className="coach-openings" data-evidence="estimated">
        <span>Hipótesis de apertura</span> {openings.map((item) => <span key={item.players[0]}>
          {item.icon && <LocalIcon {...item.icon} fallback={<EventIcon kind={item.icon.category === "buildings" ? "build" : "train"} />} />}
          {item.detail}
        </span>)}
      </p>}
      {(context || openings.length > 0) && <Method>
        {context && <p>{context.calculation} <Link href={`${matchPath(id)}/${context.section}`}>Resumen</Link></p>}
        {openings[0] && <p>{openings[0].calculation} <Link href={`${matchPath(id)}/${openings[0].section}`}>Build order</Link></p>}
      </Method>}
      {summaryDetails.map((item, i) => <Entry item={item} key={i} />)}
      {coach.notes.map((note) => <p className="muted" key={note}>{note}</p>)}
    </section>
    {coach.state !== "insufficient" && <>
      <div className="coach-pair">
        <Findings title="Lo que funcionó" items={coach.strengths} empty="Todavía no hay una fortaleza respaldada por el análisis." />
        <Findings title="Para mejorar" items={coach.improvements} empty="El análisis no aporta una mejora concreta." />
      </div>
      {coach.moments.length > 0 && <Moments moments={coach.moments} duration={duration} />}
      {coach.practice.length > 0 && <Findings title="Para la próxima partida" items={coach.practice} />}
      {coach.hypotheses.length > 0 && <Findings title="Hipótesis por explorar" items={coach.hypotheses} />}
    </>}
    <nav className="coach-detail" aria-label="Ir al detalle de la partida">
      {sections.slice(1).map(([section, label]) => <Link key={section} href={`${matchPath(id)}/${section}`}>{label}</Link>)}
    </nav>
  </div>;
}
