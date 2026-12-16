import type { components } from "./api-types";

type Schema = components["schemas"];
type Evidence = Schema["TimelineEvent"]["evidence"];
type Age = Schema["AgeUp"]["age"];
type Match = Schema["MatchAnalysis"];

export type ReviewInterval = { start: number; end: number };
export type ReviewWindow = ReviewInterval & { number: number; priority: number; evidence: Evidence };
export type TrackEvent = {
  seconds: number; name: string; kind: "click" | "arrival" | "unit" | "tech" | "end";
  evidence: Evidence; quantity?: string; military?: boolean; detail?: string;
};
export type TrackRow = {
  name: string; layer: "ages" | "military" | "technologies"; events: TrackEvent[];
  totals?: Schema["MilitaryUnit"][];
};
export type TrackPlayer = {
  id: number; name: string; civ?: string | null; color: string;
};

export const ageRoman: Record<Age, string> = {
  "Dark Age": "I", "Feudal Age": "II", "Castle Age": "III", "Imperial Age": "IV",
};

export function timeScale(duration: number, width: number) {
  const span = Math.max(1, duration);
  const usable = Math.max(1, width - 40);
  return {
    position: (seconds: number) => 20 + Math.min(span, Math.max(0, seconds)) / span * usable,
    seconds: (position: number) => Math.min(span, Math.max(0, (position - 20) / usable * span)),
  };
}

export function timelineTicks(duration: number, width: number) {
  const target = duration * 72 / Math.max(1, width - 40);
  const step = [1, 2, 5, 10, 15, 30, 60, 120, 180, 300, 600, 900, 1800, 3600]
    .find((value) => value >= target) ?? Math.ceil(target / 3600) * 3600;
  return Array.from({ length: Math.floor(duration / step) + 1 }, (_, index) => index * step);
}

export function groupTimelineEvents<T extends { seconds: number }>(
  events: readonly T[], position: (seconds: number) => number,
  size: (group: readonly T[]) => number = () => 24, limit = Infinity,
) {
  const groups: { x: number; events: T[] }[] = [];
  for (const event of [...events].sort((a, b) => a.seconds - b.seconds)) {
    const last = groups.at(-1);
    const x = position(event.seconds);
    if (last && x - last.x < size(last.events)) last.events.push(event);
    else groups.push({ x, events: [event] });
  }
  // La última ficha no puede salirse de la cinta: se desplaza y, si pisaría a la anterior, se une a ella.
  while (groups.length) {
    const last = groups.at(-1)!;
    const edge = limit - size(last.events);
    if (last.x <= edge) break;
    const previous = groups.at(-2);
    if (!previous || edge - previous.x >= size(previous.events)) {
      last.x = edge;
      break;
    }
    previous.events.push(...last.events);
    groups.pop();
  }
  return groups;
}

// Cantidades ordenadas por nombre, con las dos lecturas de `amount`. Si falta alguna no se da total.
export function summarizeOrders(events: readonly Pick<TrackEvent, "name" | "quantity">[]) {
  const names = new Map<string, { orders: number; low: number; high: number; unknown: boolean }>();
  for (const event of events) {
    const item = names.get(event.name) ?? { orders: 0, low: 0, high: 0, unknown: false };
    const values = event.quantity?.split(" or ").map(Number);
    item.orders++;
    if (values) {
      item.low += values[0];
      item.high += values.at(-1)!;
    } else item.unknown = true;
    names.set(event.name, item);
  }
  return [...names].map(([name, { orders, low, high, unknown }]) => ({
    name, orders, quantity: unknown ? undefined : low === high ? `${low}` : `${low} or ${high}`,
  }));
}

export const chipNames = (kind: TrackEvent["kind"]) => kind === "tech" ? 3 : 2;

// Ancho estimado en px de una ficha (icono y cantidad), para agrupar sin que dos se pisen.
export function chipWidth(events: readonly Pick<TrackEvent, "name" | "quantity" | "kind" | "military">[]) {
  const items = summarizeOrders(events);
  const shown = items.slice(0, chipNames(events[0].kind));
  const texts = shown.map((item) => events[0].kind === "tech" ? 0 : 2 + 7 * `×${item.quantity ?? "?"}`.length);
  return 8 + texts.reduce((total, text) => total + 18 + text, 0) + 4 * (shown.length - 1)
    + (items.length > shown.length ? 22 : 0) + (events.some((event) => event.military) ? 4 : 0);
}

export function orderLabel(what: string | null) {
  const match = /^(.+?) x(\d+(?: o \d+)?)(?: \(acum\. \d+\))?$/.exec(what ?? "");
  return match ? { name: match[1], quantity: match[2].replace(" o ", " or ") } : { name: what, quantity: undefined };
}

export function timelineRows(match: Pick<Match, "age_ups" | "timeline" | "military">, player: number): TrackRow[] {
  const ages = match.age_ups.filter((row) => row.player === player).flatMap((row): TrackEvent[] => {
    const order = row.order_s.evidence === "unknown" || row.order_s.evidence === "estimated" ? null : row.order_s.value;
    const arrival = row.arrival_s.evidence === "observed" ? row.arrival_s.value : null;
    const events: TrackEvent[] = [];
    if (typeof order === "number") events.push({
      seconds: order, name: row.age, kind: "click", evidence: row.order_s.evidence,
      detail: typeof arrival === "number" ? undefined : "Arrival unknown",
    });
    if (typeof arrival === "number") events.push({
      seconds: arrival, name: row.age, kind: "arrival", evidence: "observed",
      detail: typeof order === "number" ? `${Number((arrival - order).toFixed(3))} s from order (reconstructed)` : undefined,
    });
    return events;
  });
  const timeline = match.timeline.filter((row) => row.player === player && row.evidence !== "estimated");
  const techs: TrackEvent[] = [];
  const unitEvents = new Map<string | null, TrackEvent[]>();
  for (const row of timeline) {
    if (row.kind === "research") {
      techs.push({ seconds: row.t_s, name: row.what ?? "Unknown research", kind: "tech", evidence: row.evidence,
        military: match.military.techs.some((tech) => tech.player === player && tech.t_s === row.t_s
          && tech.tech === row.what && tech.is_military) });
    }
    if (row.kind === "train") {
      const { name, quantity } = orderLabel(row.what);
      const events = unitEvents.get(name) ?? [];
      events.push({ seconds: row.t_s, name: name ?? "Unknown unit", quantity, kind: "unit", evidence: row.evidence });
      unitEvents.set(name, events);
    }
  }

  const units = match.military.units.filter((unit) => unit.player === player)
    .sort((a, b) => b.ordered_total - a.ordered_total || (a.unit ?? "").localeCompare(b.unit ?? ""));
  const groups = units.length > 6 ? [...units.slice(0, 5).map((unit) => [unit]), units.slice(5)] : units.map((unit) => [unit]);
  const military = groups.map((totals): TrackRow => ({
    name: totals.length > 1 ? "Other units" : totals[0].unit ?? "Unknown unit",
    layer: "military", totals,
    events: totals.flatMap((unit): TrackEvent[] => {
      const first = {
        seconds: unit.first_order_s, name: unit.unit ?? "Unknown unit", kind: "unit" as const, evidence: unit.evidence,
      };
      const events = unitEvents.get(unit.unit) ?? [];
      return events.some((event) => event.seconds === first.seconds) ? events : [first, ...events];
    }),
  }));
  return [{ name: "Ages", layer: "ages", events: ages }, ...military,
    { name: "Technologies", layer: "technologies", events: techs }];
}
