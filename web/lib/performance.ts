import type { components } from "./api-types";

export type PerformanceReport = components["schemas"]["PerformanceReport"];
export type PerformanceFilters = Partial<Record<keyof PerformanceReport["filters"], string>>;
export type Civilization = PerformanceReport["civs"][number];
export type PerformanceStat = PerformanceReport["overall"];
export type SortColumn = "key" | "games" | "pick_rate" | "win_rate";

export function changeFilter(current: PerformanceReport["filters"], field: keyof PerformanceFilters, value: string) {
  const next: PerformanceFilters = {};
  for (const key of ["player", "mode", "build", "map"] as const) {
    if (key === field) return { ...next, [key]: value };
    const applied = current[key];
    if (applied != null) next[key] = applied;
  }
  return next;
}

export function sortCivilizations(civs: Civilization[], column: SortColumn, descending: boolean) {
  return [...civs].sort((a, b) => {
    if (column === "key") return a.key.localeCompare(b.key) * (descending ? -1 : 1);
    const first = column === "games" ? a.stat.games : column === "win_rate" ? a.stat.win_rate : a.pick_rate;
    const second = column === "games" ? b.stat.games : column === "win_rate" ? b.stat.win_rate : b.pick_rate;
    if (first == null || second == null) return Number(first == null) - Number(second == null) || a.key.localeCompare(b.key);
    return (first - second) * (descending ? -1 : 1) || a.key.localeCompare(b.key);
  });
}

export function matrixTone(stat: PerformanceStat | undefined, global: number | null, minimum: number) {
  if (!stat || stat.win_rate === null || global === null) return "unknown";
  const difference = stat.win_rate - global;
  const direction = difference > 0 ? "higher" : difference < 0 ? "lower" : "equal";
  return stat.wins + stat.losses < minimum ? `${direction}-faint` : direction;
}

export function missingDecisions(report: PerformanceReport) {
  return Math.max(0, 2 * report.thresholds.min_exploratory - report.coverage.decided);
}

// Con muestras pequeñas es normal que varias civilizaciones tengan el mismo historial: comparten punto.
export function stackCivilizations(civs: Civilization[], minimum: number) {
  const points = new Map<string, Civilization & { rate: number; keys: string[] }>();
  for (const civ of civs) {
    const rate = civ.stat.win_rate;
    if (civ.stat.games < minimum || rate === null) continue;
    const position = `${civ.stat.games}|${civ.stat.wins}|${civ.stat.losses}`;
    const stacked = points.get(position);
    if (stacked) stacked.keys.push(civ.key);
    else points.set(position, { ...civ, rate, keys: [civ.key] });
  }
  return [...points.values()];
}
