import assert from "node:assert/strict";
import test from "node:test";
import type { components } from "./api-types";
import { economicTimings, ECONOMIC_TECHS, partitionEconomicTechs } from "./economic-timings.ts";
import { formatSignedTime } from "./messages/en.ts";

type Schema = components["schemas"];
const players = [{ id: 1 }, { id: 2 }, { id: 3 }];
const metric = (value: number | null, evidence: Schema["Metric"]["evidence"] = "observed") =>
  ({ value, evidence, note: null, unit: "s" });
const advance = (player: number, age: Schema["AgeUp"]["age"], click: number,
  arrival: number | null, evidence: Schema["Metric"]["evidence"] = "observed"): Schema["AgeUp"] => ({
  player, age, order_s: metric(click), arrival_s: metric(arrival, evidence),
  effective_start_s: metric(null, "unknown"), queue_wait_s: metric(null, "unknown"), implied_speed: metric(null, "unknown"),
});
const order = (player: number, tech: string, t_s: number, is_military = false): Schema["MilitaryTech"] =>
  ({ player, tech, t_s, is_military, evidence: "observed" });
const techs = [
  order(1, "Double-Bit Axe", 675), order(2, "Double-Bit Axe", 650), order(1, "Loom", 450),
  order(1, "Double-Bit Axe", 620), order(2, "Wheelbarrow", 560), order(3, "Fletching", 400, true),
];
const arrivals = [
  advance(1, "Castle Age", 820, 980), advance(1, "Feudal Age", 420, 560), advance(2, "Feudal Age", 485, 620),
];

test("uses the earliest observed order, sorts technologies and keeps the age before an advance", () => {
  const { rows } = economicTimings(techs, arrivals, players, null, false, true);
  assert.deepEqual(rows.map(({ tech }) => tech), ["Loom", "Wheelbarrow", "Double-Bit Axe"]);
  assert.deepEqual(rows[0].timings.get(1), { orderS: 450, age: "Dark Age", afterArrivalS: null });
  assert.deepEqual(rows[1].timings.get(2), { orderS: 560, age: "Dark Age", afterArrivalS: null });
  assert.deepEqual(rows[2].timings.get(1), { orderS: 620, age: "Feudal Age", afterArrivalS: 60 });
  assert.equal(rows[2].timings.has(3), false);
  assert.equal(rows[2].absolute, null);
});

test("compares game time and time since observed arrivals for a selected pair or duel", () => {
  const result = economicTimings(techs, arrivals, players, [2, 1], false, true);
  assert.deepEqual(result.columns.map(({ id }) => id), [2, 1]);
  assert.deepEqual(result.rows[2].absolute, { seconds: 30, earlier: 1 });
  assert.deepEqual(result.rows[2].relative, { seconds: -30, earlier: 2 });
  assert.equal(result.rows[0].absolute, null);
  assert.equal(result.rows[0].relative, null);
  const duel = economicTimings(techs, arrivals, players.slice(0, 2), null, true, true);
  assert.deepEqual(duel.rows[2].absolute, { seconds: -30, earlier: 1 });
});

test("keeps absolute times when age arrival is estimated, missing or still in the future", () => {
  for (const arrival of [advance(2, "Feudal Age", 500, 620, "estimated"), advance(2, "Feudal Age", 500, null, "unknown")]) {
    const { rows } = economicTimings(techs, [arrivals[1], arrival], players, [1, 2], false, true);
    assert.deepEqual(rows[2].timings.get(2), { orderS: 650, age: null, afterArrivalS: null });
    assert.equal(rows[2].relative, null);
    assert.deepEqual(rows[2].absolute, { seconds: -30, earlier: 1 });
  }
  const { rows } = economicTimings([order(1, "Wheelbarrow", 900), order(2, "Wheelbarrow", 620)], arrivals, players, [1, 2], false, true);
  assert.deepEqual(rows[0].timings.get(1), { orderS: 900, age: "Feudal Age", afterArrivalS: 340 });
  assert.equal(rows[0].timings.get(2)?.afterArrivalS, 0); // Recorded order at the exact arrival.
  const unknown = economicTimings(techs, [], players, [1, 3], false, true);
  assert.equal(unknown.rows[0].timings.get(1)?.age, null);
  assert.equal(unknown.rows[0].timings.get(1)?.afterArrivalS, null);
  assert.equal(unknown.rows[0].absolute, null);
});

test("shows no rows for incomplete history or when no economic order was recorded", () => {
  assert.deepEqual(economicTimings(techs, arrivals, players, null, false, false).rows, []);
  assert.deepEqual(economicTimings([order(1, "Fletching", 660, true)], arrivals, players, null, false, true).rows, []);
});

test("does not compare time since arrival when the orders followed different ages", () => {
  const mixed = [order(1, "Gold Mining", 700), order(2, "Gold Mining", 600)];
  const ages = [advance(1, "Feudal Age", 420, 560), advance(1, "Castle Age", 640, 680), advance(2, "Feudal Age", 485, 520)];
  const { rows } = economicTimings(mixed, ages, players.slice(0, 2), null, true, true);
  assert.deepEqual(rows[0].absolute, { seconds: 100, earlier: 2 });
  assert.equal(rows[0].relative, null);
});

test("partitions economic and other technology orders without dropping or duplicating rows", () => {
  const rows = [{ tech: "Double-Bit Axe" }, { tech: "Loom" }, { tech: "Fletching" }, { tech: "Unknown Tech" }];
  const split = partitionEconomicTechs(rows);
  assert.deepEqual(split.economic.map(({ tech }) => tech), ["Double-Bit Axe", "Loom"]);
  assert.deepEqual(split.other.map(({ tech }) => tech), ["Fletching", "Unknown Tech"]);
  assert.equal(split.economic.length + split.other.length, rows.length);
  assert.equal(new Set([...split.economic, ...split.other]).size, rows.length);
  assert.ok(ECONOMIC_TECHS.includes("Heavy Plow"));
});

test("formats signed time differences as m:ss", () => {
  assert.equal(formatSignedTime(0), "00:00");
  assert.equal(formatSignedTime(40), "+00:40");
  assert.equal(formatSignedTime(-45), "−00:45");
});
