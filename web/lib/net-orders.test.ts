import assert from "node:assert/strict";
import { test } from "node:test";
import type { components } from "./api-types";
import { lineNet, netByUnit, netSeries } from "./net-orders.ts";

type Schema = components["schemas"];
const count = (value: number | null): Schema["ProductionCount"] =>
  ({ value, evidence: value === null ? "unknown" : "reconstructed" });
const unit = (unit_id: number, name: string, ordered: number, cancelled: number, ambiguous = 0): Schema["UnitOrders"] => ({
  unit_id, name, group: "military", ordered: count(ordered), cancelled: count(cancelled),
  cancelled_ambiguous: count(ambiguous), net_ordered: count(ordered - cancelled),
  removed_with_building: count(0), unqueued: count(0),
});
const participant = (units: Schema["UnitOrders"][], net_is_upper_bound = false): Schema["ParticipantUnitOrders"] => ({
  player: 1, units, net_is_upper_bound, cancel_commands: count(0), unmatched_cancellations: count(0),
});
const cancel = (seq: number, t_ms: number, overrides: Partial<Schema["Cancellation"]> = {}): Schema["Cancellation"] => ({
  seq, t_ms, player: 1, unit_id: 38, order_seq: 1, status: "matched",
  evidence: "observed", match_evidence: "reconstructed", slot_semantics: "unit", multiple_unverified: false,
  ...overrides,
});
const point = (t_ms: number, value: number | null) => ({
  t_ms, military: { ordered: count(value), ordered_max: count(100) },
  villager: { ordered: count(50), ordered_max: count(50) },
});

test("total and partial cancellations are indexed by unit ID and aggregated by name", () => {
  const rows = netByUnit(participant([unit(38, "Knight", 3, 3), unit(283, "Cavalier", 8, 2)]));
  assert.equal(rows.get(38)?.net, 0);
  assert.equal(rows.get("Cavalier")?.net, 6);
  assert.deepEqual(lineNet({ ordered_units: ["Knight", "Cavalier"] }, rows),
    { ordered: 11, cancelled: 5, ambiguous: 0, removed: 0, net: 6, upperBound: false });
  assert.equal(lineNet({ ordered_units: ["Knight", "Paladin"] }, rows), null);
  assert.equal(lineNet({ ordered_units: [] }, rows), null);
});

test("orders with the same name retain distinct IDs and contribute to the same progression line", () => {
  const rows = netByUnit(participant([unit(38, "Knight", 3, 1), unit(1038, "Knight", 1, 0)]));
  assert.equal(rows.get(38)?.net, 2);
  assert.equal(rows.get(1038)?.net, 1);
  assert.equal(lineNet({ ordered_units: ["Knight"] }, rows)?.net, 3);
});

test("ambiguous assignments are added back and unknown totals stay unavailable", () => {
  const rows = netByUnit(participant([
    unit(38, "Knight", 4, 2, 1), { ...unit(283, "Cavalier", 4, 0), net_ordered: count(null) },
  ]));
  assert.equal(rows.get(38)?.net, 3);
  assert.equal(rows.get(38)?.upperBound, true);
  assert.equal(rows.get(283)?.net, null);
  assert.equal(lineNet({ ordered_units: ["Knight", "Cavalier"] }, rows), null);
  assert.equal(netByUnit(participant([])).size, 0);
  assert.equal(netByUnit(participant([unit(38, "Knight", 4, 1)], true)).get(38)?.upperBound, true);
});

test("net series steps down only on matched cancellations, including several at the same instant", () => {
  const orders = [{ player: 1, points: [point(0, 0), point(1000, 2), point(3000, 5), point(3600000, 5)] }];
  const cancellations = [
    cancel(2, 1600), cancel(3, 1600),
    cancel(4, 2500, { status: "ambiguous_slot" }),
    cancel(5, 3000, { status: "no_pending_item", unit_id: null }),
    cancel(6, 3200, { multiple_unverified: true }),
    cancel(7, 3400), cancel(8, 3500, { player: 2 }),
  ];
  const units = [participant([unit(38, "Knight", 5, 3)])];
  const points = netSeries(orders, cancellations, units, "military")?.[0].points;
  assert.deepEqual(points?.map(({ seconds, gross, value, upperBound }) => [seconds, gross, value, upperBound]), [
    [0, 0, 0, false], [1, 2, 2, false], [1.6, 2, 0, false], [2.5, 2, 0, true],
    [3, 5, 3, true], [3.2, 5, 3, true], [3.4, 5, 2, true], [3600, 5, 2, true],
  ]);
  const villagers = netSeries(orders, cancellations, units, "villager")?.[0].points;
  assert.equal(villagers?.find(({ cancellation }) => cancellation)?.seconds, 3);
  assert.equal(villagers?.at(-1)?.value, 50);
});

test("missing series and null samples are never filled with zero", () => {
  const orders = [{ player: 1, points: [point(1000, 0), point(2000, null), point(3000, 1)] }];
  const units = [participant([unit(38, "Knight", 1, 1)])];
  const cancellations = [cancel(1, 1500), cancel(2, 2500)];
  assert.equal(netSeries(null, cancellations, units, "military"), null);
  assert.equal(netSeries([{ player: 1, points: [point(2000, null)] }], [], units, "military"), null);
  assert.deepEqual(netSeries(orders, cancellations, units, "military")?.[0].points.map(({ value }) => value),
    [0, 0, null, null, 0]);
  assert.deepEqual(netSeries(orders, cancellations, [participant([])], "military")?.[0].points.map(({ value }) => value),
    [0, null, 1]);
});
