import type { components } from "./api-types.ts";
import { clock } from "./match-events.ts";
import { alternateAmount, en, eventNameMessage, groupedHousesMessage, groupedVillagersMessage } from "./messages/en.ts";

export type BuildEvent = components["schemas"]["BuildEvent"];
export type BuildRow = BuildEvent & { label: string; grouped?: number; lastTime?: number };

const villager = /^Villager x(\d+) \(acum\. (\d+)\)$/;
const quantity = / x\d+(?= \(acum\. \d+\)$|$)/;
const amountText = (total: number, perBuilding: number | null) =>
  perBuilding !== null && perBuilding !== total ? alternateAmount(total, perBuilding) : String(total);

function individual(event: BuildEvent): BuildRow {
  const { what, qty_total, qty_per_building } = event;
  let label = what ?? en.unknownOrder;
  if (qty_total !== null) {
    const count = " x" + amountText(qty_total, qty_per_building);
    label = quantity.test(label) ? label.replace(quantity, count) : label + count;
  }
  return { ...event, label: eventNameMessage(label, event.kind), evidence: qty_total === null || event.evidence === "unknown" ? event.evidence : "reconstructed" };
}

export function buildRows(events: BuildEvent[], groupVillagers: boolean, groupHouses: boolean): BuildRow[] {
  const rows: BuildRow[] = [];
  let villagers: BuildEvent[] = [];
  let houses: BuildEvent[] = [];

  function compact(run: BuildEvent[], isVillager: boolean) {
    if (!run.length) return;
    const first = run[0];
    const last = run[run.length - 1];
    const until = clock(last.t_s);
    let label = groupedHousesMessage(run.length, until);
    if (isVillager) {
      const totals = run.map((r) => r.qty_total ?? Number(villager.exec(r.what ?? "")![1]));
      const total = totals.reduce((sum, count) => sum + count, 0);
      const perBuilding = run.reduce((sum, r, i) => sum + (r.qty_per_building ?? totals[i]), 0);
      const accumulated = villager.exec(last.what ?? "")![2];
      label = groupedVillagersMessage(amountText(total, perBuilding), accumulated, run.length, until);
    }
    rows.push({ ...first, label, evidence: isVillager ? "reconstructed" : first.evidence, grouped: run.length, lastTime: last.t_s });
  }

  for (const event of [...events].sort((a, b) => a.t_s - b.t_s)) {
    if (groupVillagers && event.kind === "train" && villager.test(event.what ?? "")) {
      if (villagers.length && event.t_s - villagers.at(-1)!.t_s > 60) {
        compact(villagers, true);
        villagers = [];
      }
      villagers.push(event);
    } else if (groupHouses && event.kind === "build" && event.what === "House") {
      if (houses.length && event.t_s - houses.at(-1)!.t_s > 60) {
        compact(houses, false);
        houses = [];
      }
      houses.push(event);
    } else {
      rows.push(individual(event));
    }
  }
  compact(villagers, true);
  compact(houses, false);
  return rows.sort((a, b) => a.t_s - b.t_s);
}
