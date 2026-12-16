import { strict as assert } from "node:assert";
import { test } from "node:test";
import { chipWidth, groupTimelineEvents, orderLabel, summarizeOrders, timelineRows, timelineTicks, timeScale } from "./review-timeline.ts";

test("time scale uses pixels, pads edges and clamps the domain", () => {
  const scale = timeScale(120, 400);
  assert.equal(scale.position(60), 200);
  assert.equal(scale.seconds(200), 60);
  assert.equal(scale.position(-1), 20);
  assert.equal(scale.position(121), 380);
  assert.equal(scale.seconds(0), 0);
  assert.equal(scale.seconds(400), 120);
});

test("groups nearby events in sorted order and separates them at higher zoom", () => {
  const events = [{ seconds: 14 }, { seconds: 10 }, { seconds: 9 }, { seconds: 97 }];
  const fit = groupTimelineEvents(events, timeScale(100, 400).position);
  assert.deepEqual(fit.map((group) => group.events.map((event) => event.seconds)), [[9, 10, 14], [97]]);
  const zoom = groupTimelineEvents(events, timeScale(100, 1600).position);
  assert.deepEqual(zoom.map((group) => group.events.map((event) => event.seconds)), [[9, 10], [14], [97]]);
  assert.equal(groupTimelineEvents([{ seconds: 0 }, { seconds: 24 }], (x) => x).length, 2);
});

test("the ruler shows finer time intervals on wider tapes", () => {
  assert.deepEqual(timelineTicks(120, 300), [0, 60, 120]);
  assert.deepEqual(timelineTicks(120, 800), [0, 15, 30, 45, 60, 75, 90, 105, 120]);
  assert.deepEqual(timelineTicks(1, 80), [0]);
});

test("orders preserve both quantity interpretations and leave absent quantities unknown", () => {
  assert.deepEqual(orderLabel("Knight x2 o 4"), { name: "Knight", quantity: "2 or 4" });
  assert.deepEqual(orderLabel("Knight x3"), { name: "Knight", quantity: "3" });
  assert.deepEqual(orderLabel("Knight"), { name: "Knight", quantity: undefined });
  assert.deepEqual(orderLabel(null), { name: null, quantity: undefined });
});

test("an unknown or estimated arrival creates neither an arrival marker nor a band boundary", () => {
  const clock = (value: number | null, evidence: "observed" | "estimated" | "unknown" = "observed") =>
    ({ value, evidence, note: null, unit: "s" });
  const pending = clock(null, "unknown");
  const [ages] = timelineRows({
    age_ups: [
      { player: 1, age: "Feudal Age", order_s: clock(420), arrival_s: clock(550, "estimated"),
        effective_start_s: pending, implied_speed: pending, queue_wait_s: pending },
      { player: 1, age: "Castle Age", order_s: clock(900), arrival_s: clock(1060),
        effective_start_s: pending, implied_speed: pending, queue_wait_s: pending },
    ],
    timeline: [],
    military: { units: [], techs: [], series: { points: [], note: "Orders", evidence: "reconstructed" } },
  }, 1);
  assert.deepEqual(ages.events.map(({ kind, seconds, detail }) => [kind, seconds, detail]), [
    ["click", 420, "Arrival unknown"], ["click", 900, undefined], ["arrival", 1060, "160 s from order (reconstructed)"],
  ]);
});

test("six military tracks retain every unit when the least ordered types share one track", () => {
  const units = Array.from({ length: 8 }, (_, index) => ({
    player: 1, unit: `Unit ${index + 1}`, first_order_s: 120 + index,
    ordered_total: index + 1, ordered_per_building: index + 1, evidence: "reconstructed" as const,
  }));
  const rows = timelineRows({
    age_ups: [], timeline: [],
    military: { units, techs: [], series: { points: [], note: "Orders", evidence: "reconstructed" } },
  }, 1).filter((row) => row.layer === "military");
  assert.equal(rows.length, 6);
  assert.equal(rows.at(-1)?.name, "Other units");
  assert.deepEqual(rows.at(-1)?.events.map(({ name }) => name), ["Unit 3", "Unit 2", "Unit 1"]);
});

const order = (name: string, quantity: string | undefined, seconds = 0) =>
  ({ name, quantity, seconds, kind: "unit" as const, evidence: "observed" as const });

test("a group adds ordered quantities per unit and keeps both readings", () => {
  assert.deepEqual(summarizeOrders([order("Knight", "2"), order("Archer", "1"), order("Knight", "2 or 4")]), [
    { name: "Knight", orders: 2, quantity: "4 or 6" }, { name: "Archer", orders: 1, quantity: "1" },
  ]);
  assert.deepEqual(summarizeOrders([order("Knight", "2"), order("Knight", undefined)]),
    [{ name: "Knight", orders: 2, quantity: undefined }]);
});

test("chips grow with their label and the last one stays inside the tape", () => {
  assert.ok(chipWidth([order("Knight", "14 or 22")]) > chipWidth([order("Knight", "1")]));
  const events = [{ seconds: 0 }, { seconds: 100 }, { seconds: 190 }];
  const groups = groupTimelineEvents(events, (x) => x, () => 50, 200);
  assert.deepEqual(groups.map((group) => [group.x, group.events.length]), [[0, 1], [100, 1], [150, 1]]);
  const merged = groupTimelineEvents([{ seconds: 120 }, { seconds: 185 }], (x) => x, () => 50, 200);
  assert.deepEqual(merged.map((group) => [group.x, group.events.length]), [[120, 2]]);
});
