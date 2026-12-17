import type { components } from "./api-types";
import { resolvePair, type PlayerPair } from "./comparison-pair.ts";

type Schema = components["schemas"];
type AgeUp = Schema["AgeUp"];
type Tech = Schema["MilitaryTech"];
const ages = ["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"] as const;
type Timing = { orderS: number; age: AgeUp["age"] | null; afterArrivalS: number | null };
type TimingGap = { seconds: number; earlier: number | null };
type TimingRow = {
  tech: string;
  timings: ReadonlyMap<number, Timing>;
  absolute: TimingGap | null;
  relative: TimingGap | null;
};

// Contract gap: sourced from src/rtslab/analysis/production_modifiers.py (OTHER_ECONOMY and WEI_VERIFIED via refdata.tech); expose the category from the engine.
export const ECONOMIC_TECHS = [
  "Crop Rotation", "Two-Man Saw", "Gold Shaft Mining", "Stone Shaft Mining", "Wheelbarrow",
  "Hand Cart", "Gillnets", "Caravan", "Loom", "Guilds", "Banking", "Coinage",
  "Heavy Plow", "Horse Collar", "Gold Mining", "Double-Bit Axe", "Bow Saw", "Stone Mining",
] as const;

export function partitionEconomicTechs<T extends { tech: string }>(rows: readonly T[]) {
  const economic = new Set<string>(ECONOMIC_TECHS);
  return { economic: rows.filter(({ tech }) => economic.has(tech)), other: rows.filter(({ tech }) => !economic.has(tech)) };
}

function observedSeconds(metric: AgeUp["arrival_s"]) {
  return metric.evidence === "observed" && typeof metric.value === "number" &&
    Number.isFinite(metric.value) && metric.value >= 0 ? metric.value : null;
}

function orderTiming(orderS: number, arrivals: readonly AgeUp[]): Timing {
  let age: AgeUp["age"] | null = null;
  let arrivalS: number | null = null;
  let uncertainAge = -1;
  let beforeFeudal = false;
  for (const row of arrivals) {
    const observed = observedSeconds(row.arrival_s);
    const click = observedSeconds(row.order_s);
    if (observed !== null && observed <= orderS) {
      if (age === null || ages.indexOf(row.age) > ages.indexOf(age)) {
        age = row.age;
        arrivalS = observed;
      }
    } else if (observed === null && (click === null || click <= orderS)) {
      uncertainAge = Math.max(uncertainAge, ages.indexOf(row.age));
    } else if (row.age === "Feudal Age") {
      beforeFeudal = true;
    }
  }
  // An advance can be in flight, but only an observed arrival confirms that it ended.
  if (uncertainAge >= 0 && (age === null || uncertainAge > ages.indexOf(age))) {
    return { orderS, age: null, afterArrivalS: null };
  }
  return { orderS, age: age ?? (beforeFeudal ? "Dark Age" : null), afterArrivalS: arrivalS === null ? null : orderS - arrivalS };
}

function gap(a: number | null | undefined, b: number | null | undefined, pair: PlayerPair): TimingGap | null {
  if (a == null || b == null) return null;
  return { seconds: a - b, earlier: a === b ? null : pair[a < b ? 0 : 1] };
}

export function economicTimings<T extends { id: number }>(
  techs: readonly Tech[], ageUps: readonly AgeUp[], players: readonly T[],
  pair: PlayerPair | null, duel: boolean, complete: boolean,
): { columns: readonly T[]; comparison: readonly [T, T] | null; rows: TimingRow[] } {
  const comparison = resolvePair(players, pair, duel);
  const columns = comparison ?? players;
  const rows: TimingRow[] = [];
  if (!complete) return { columns, comparison, rows };

  // Contract gap: expose requires_age and available per civilization from the Knowledge Engine.
  const orders = new Map<string, Map<number, number>>();
  const playerIds = new Set(players.map(({ id }) => id));
  for (const { tech, player, t_s, is_military, evidence } of techs) {
    if (is_military !== false || evidence !== "observed" || !playerIds.has(player) || !Number.isFinite(t_s) || t_s < 0) continue;
    let first = orders.get(tech);
    if (!first) {
      first = new Map();
      orders.set(tech, first);
    }
    first.set(player, Math.min(first.get(player) ?? t_s, t_s));
  }
  const arrivals = new Map(players.map(({ id }) => [id, ageUps.filter(({ player }) => player === id)]));
  for (const [tech, first] of [...orders].sort(([, a], [, b]) =>
    Math.min(...a.values()) - Math.min(...b.values()))) {
    const timings = new Map([...first].map(([id, orderS]) => [id, orderTiming(orderS, arrivals.get(id) ?? [])]));
    const ids: PlayerPair | null = comparison && [comparison[0].id, comparison[1].id];
    const a = ids && timings.get(ids[0]);
    const b = ids && timings.get(ids[1]);
    rows.push({ tech, timings, absolute: ids && gap(a?.orderS, b?.orderS, ids),
      // Times since arrival are comparable only when both orders followed the same age.
      relative: ids && a?.age === b?.age ? gap(a?.afterArrivalS, b?.afterArrivalS, ids) : null });
  }
  return { columns, comparison, rows };
}
