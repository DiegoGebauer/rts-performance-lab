import type { components } from "./api-types";

type ProgressionLine = components["schemas"]["ProgressionLine"];
type Unit = components["schemas"]["MilitaryUnit"];
type Upgrade = components["schemas"]["MilitaryTech"];

export function groupComposition(units: Unit[], lines: ProgressionLine[]) {
  const grouped = new Set(lines.flatMap((line) => line.ordered_units));
  return { lines, standalone: units.filter((row) => row.unit === null || !grouped.has(row.unit)) };
}

export function otherUpgrades(upgrades: Upgrade[], player: number, lines: ProgressionLine[]) {
  const displayed = new Map<string, Set<number>>();
  for (const { steps } of lines) {
    for (const { tech, ordered_s } of steps) {
      const times = displayed.get(tech) ?? new Set<number>();
      for (const time of ordered_s) times.add(time);
      displayed.set(tech, times);
    }
  }
  return upgrades.filter((row) => row.player === player && !displayed.get(row.tech)?.has(row.t_s));
}
