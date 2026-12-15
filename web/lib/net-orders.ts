import type { components } from "./api-types";

type Schema = components["schemas"];
type Group = keyof Pick<Schema["OrderedPoint"], "military" | "villager">;
type Count = Schema["ProductionCount"];

export type NetCounts = {
  ordered: number | null;
  cancelled: number | null;
  ambiguous: number | null;
  removed: number | null;
  net: number | null;
  upperBound: boolean;
};

export const productionCount = (count: Count) => count.evidence === "unknown" ? null : count.value;

export function netByUnit(participant?: Schema["ParticipantUnitOrders"]) {
  const units = new Map<number | string, NetCounts>();
  const aliases = new Map<string, NetCounts[]>();
  for (const unit of participant?.units ?? []) {
    const ambiguous = productionCount(unit.cancelled_ambiguous);
    const upperBound = participant?.net_is_upper_bound === true || (ambiguous ?? 0) > 0;
    const reported = productionCount(unit.net_ordered);
    const counts = {
      ordered: productionCount(unit.ordered), cancelled: productionCount(unit.cancelled), ambiguous,
      removed: productionCount(unit.removed_with_building), upperBound,
      // The API net already subtracts ambiguous assignments. Add them back for the upper bound.
      net: reported === null || ambiguous === null ? null : reported + ambiguous,
    };
    units.set(unit.unit_id, counts);
    if (unit.name != null) {
      const rows = aliases.get(unit.name) ?? [];
      rows.push(counts);
      aliases.set(unit.name, rows);
    }
  }
  for (const [name, rows] of aliases) units.set(name, sumCounts(rows));
  return units;
}

export function lineNet(line: Pick<Schema["ProgressionLine"], "ordered_units">, netByName: ReadonlyMap<number | string, NetCounts>) {
  return sumNet([...new Set(line.ordered_units)].map((name) => netByName.get(name)));
}

function sumCounts(rows: readonly NetCounts[]): NetCounts {
  const sum = (key: Exclude<keyof NetCounts, "upperBound">) => rows.reduce<number | null>((total, row) => {
    const count = row[key];
    return total === null || count === null ? null : total + count;
  }, 0);
  return {
    ordered: sum("ordered"), cancelled: sum("cancelled"), ambiguous: sum("ambiguous"),
    removed: sum("removed"), net: sum("net"), upperBound: rows.some((row) => row.upperBound),
  };
}

export function sumNet(rows: readonly (NetCounts | undefined)[]) {
  if (!rows.length || !rows.every((row): row is NetCounts => row?.net != null)) return null;
  return sumCounts(rows);
}

export function netSeries(
  orderedSeries: Schema["ProductionData"]["ordered"],
  cancellations: Schema["UnitOrderSummary"]["cancellations"],
  units: readonly Schema["ParticipantUnitOrders"][],
  group: Group,
) {
  if (!orderedSeries?.some(({ points }) => points.some((point) => productionCount(point[group].ordered) !== null))
    || cancellations === null) return null;

  return orderedSeries.map(({ player, points }) => {
    const byId = new Map<number, Schema["UnitOrders"]["group"]>();
    const byName = new Map<string, Schema["UnitOrders"]["group"]>();
    for (const unit of units.find((row) => row.player === player)?.units ?? []) {
      byId.set(unit.unit_id, unit.group);
      if (unit.name != null) byName.set(unit.name, unit.group);
    }
    const orders = new Map(points.map((point) => [point.t_ms, productionCount(point[group].ordered)]));
    const cancels = new Map<number, { matched: number; uncertain: boolean }>();
    for (const cancel of cancellations) {
      if (cancel.player !== player && cancel.player !== null) continue;
      const unitGroup = (cancel.unit_id === null ? null : byId.get(cancel.unit_id))
        ?? (cancel.name == null ? null : byName.get(cancel.name));
      const uncertain = cancel.player === null || cancel.status !== "matched" || cancel.multiple_unverified;
      if (unitGroup !== group && (unitGroup != null || !uncertain)) continue;
      const at = cancels.get(cancel.t_ms) ?? { matched: 0, uncertain: false };
      at.matched += uncertain ? 0 : 1;
      at.uncertain ||= uncertain;
      cancels.set(cancel.t_ms, at);
    }
    const times = [...new Set([...orders.keys(), ...cancels.keys()])].sort((a, b) => a - b);
    let gross: number | null = null;
    let cancelled = 0;
    let upperBound = false;
    return {
      player,
      points: times.map((t_ms) => {
        if (orders.has(t_ms)) gross = orders.get(t_ms) ?? null;
        const cancel = cancels.get(t_ms);
        if (cancel) {
          cancelled += cancel.matched;
          upperBound ||= cancel.uncertain;
        }
        return {
          seconds: t_ms / 1000, gross, value: gross === null ? null : Math.max(0, gross - cancelled),
          upperBound, cancellation: cancel !== undefined,
        };
      }),
    };
  });
}
