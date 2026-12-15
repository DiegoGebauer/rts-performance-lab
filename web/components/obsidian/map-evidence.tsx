"use client";

import type { components } from "../../lib/api-types";
import type { TacticalMoment } from "../../lib/map";
import { formatTime, mapText as t } from "../../lib/messages/en";
import { EvidenceTag } from "./index";

type Tactical = components["schemas"]["TacticalData"];
const reason = (code: string) => code in t.tacticalText.reason
  ? t.tacticalText.reason[code as keyof typeof t.tacticalText.reason] : code;
function details(moment: TacticalMoment) {
  switch (moment.kind) {
    case "review": return { start: moment.row.from_ms, end: moment.row.to_ms, players: moment.row.players,
      why: moment.row.reasons.map(reason), contradicting: [] as string[], seqs: moment.row.order_seqs,
      title: t.tacticalText.reviewMoment(moment.row.rank) };
    case "contact": return { start: moment.row.start_ms, end: moment.row.end_ms, players: [moment.row.player],
      why: moment.row.supporting.map((code) => t.tacticalText.support[code]), contradicting: moment.row.contradicting.map((code) =>
        t.tacticalText.contradictingText[code] ?? code), seqs: moment.row.order_seqs, title: t.tacticalText.contactTitle };
    case "window": return { start: moment.row.start_ms, end: moment.row.end_ms,
      players: [moment.row.player, ...(moment.row.related_player === null ? [] : [moment.row.related_player])],
      why: moment.row.supporting.map((code) => (t.tacticalText.windowSupport as Record<string, string>)[code] ?? reason(code)), contradicting: moment.row.contradicting.map((code) =>
        t.tacticalText.contradictingText[code as keyof typeof t.tacticalText.contradictingText] ?? code),
      seqs: moment.row.order_seqs, title: t.tacticalText.windowTitle(t.tacticalText.windowType[moment.row.type]) };
  }
}

export function MapEvidence({ moment, data, name, selectOrder, clear, hiddenPlayers }: {
  moment: TacticalMoment | null; data: Tactical | null; name: (id: number) => string;
  selectOrder: (seq: number) => void; clear: () => void; hiddenPlayers: ReadonlySet<number>;
}) {
  if (!moment) return null;
  const detail = details(moment);
  const { start, end, players, why, contradicting, seqs, title } = detail;
  const orders = (data?.destinations ?? []).filter((order) => seqs.includes(order.seq)).slice(0, 20);
  const rivalOrders = moment.kind === "window" ? (data?.destinations ?? []).filter((order) => moment.row.related_seqs.includes(order.seq)).slice(0, 20) : [];
  return <section className="map-selection map-evidence" aria-live="polite">
    <div className="map-selection-heading"><h3>{title} <EvidenceTag evidence={moment.row.evidence} /></h3>
      <button type="button" className="button" onClick={clear}>{t.clear}</button></div>
    <p>{players.map(name).join(" · ")} · {formatTime(start / 1000)}–{formatTime(end / 1000)}</p>
    {moment.kind === "window" && <p>{t.tacticalText.hypothesis}</p>}
    <h4>{t.tacticalText.why}</h4><ul>{why.map((item) => <li key={item}>{item}</li>)}</ul>
    {contradicting.length > 0 && <><h4>{t.tacticalText.contradicting}</h4><ul>{contradicting.map((item) => <li key={item}>{item}</li>)}</ul></>}
    {moment.kind === "contact" && <p>{t.tacticalText.targets}: {t.tacticalText.identifiedCount(moment.row.targets.length)} · {moment.row.targets.map((target) => t.tacticalText.targetClass[target.target_class]).join(", ") || t.tacticalText.unavailable}</p>}
    <h4>{t.tacticalText.relatedOrders}</h4><ul className="map-order-list-items">
      {orders.map((order) => <li key={order.seq}><button type="button" className="button" onClick={() => selectOrder(order.seq)}>
        {formatTime(order.t_ms / 1000)} · {t.action[order.action]} · {order.target_class ? t.tacticalText.targetClass[order.target_class] : t.tacticalText.unavailable}
        {order.signals.map((signal) => ` · ${t.tacticalText.signal[signal]}`)} <EvidenceTag evidence={order.evidence} />
      </button>{(order.point === null || hiddenPlayers.has(order.player)) && <p>{t.tacticalText.unlocatedOrder}</p>}</li>)}
      {seqs.filter((seq) => !orders.some((order) => order.seq === seq)).map((seq) => <li key={seq}>{t.sequence} {seq}: {t.tacticalText.unlocatedOrder}</li>)}
    </ul>
    {moment.kind === "window" && <><h4>{t.tacticalText.rivalOrders}</h4><ul className="map-order-list-items">
      {rivalOrders.map((order) => <li key={order.seq}><button type="button" className="button" onClick={() => selectOrder(order.seq)}>
        {formatTime(order.t_ms / 1000)} · {t.action[order.action]} · {order.target_class ? t.tacticalText.targetClass[order.target_class] : t.tacticalText.unavailable}
        {order.signals.map((signal) => ` · ${t.tacticalText.signal[signal]}`)} <EvidenceTag evidence={order.evidence} />
      </button>{(order.point === null || hiddenPlayers.has(order.player)) && <p>{t.tacticalText.unlocatedOrder}</p>}</li>)}
    </ul></>}
    <p>{t.tacticalText.fixedNote}</p>
  </section>;
}
