import type { components } from "./api-types";

type ProgressionLine = components["schemas"]["ProgressionLine"];
type Unit = components["schemas"]["MilitaryUnit"];
type Upgrade = components["schemas"]["MilitaryTech"];

// Repetir la orden de una mejora no abre un tramo distinto para quien lee; el contrato conserva todos.
export function visibleSegments(line: ProgressionLine) {
  const merged: ProgressionLine["segments"] = [];
  if (line.units_ordered === 0) return merged;
  for (const segment of line.segments) {
    const previous = merged.at(-1);
    if (previous && segment.after_tech_id !== null && previous.after_tech_id === segment.after_tech_id) {
      merged[merged.length - 1] = { ...previous, to_s: segment.to_s,
        units_ordered: previous.units_ordered + segment.units_ordered };
    } else merged.push(segment);
  }
  return merged;
}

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
