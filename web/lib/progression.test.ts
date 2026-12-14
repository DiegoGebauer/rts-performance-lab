import assert from "node:assert/strict";
import test from "node:test";
import type { components } from "./api-types";
import {
  en, militaryLineMessage, orderedUpgradeMessage, orderSegmentMessage, progressionUnavailableMessage,
  unorderedUpgradesMessage, upgradeOrderCountMessage,
} from "./messages/en.ts";
import { groupComposition, otherUpgrades } from "./progression.ts";

type Line = components["schemas"]["ProgressionLine"];
const militia: Line = {
  root_unit_id: 74, name: "Militia", evidence: "reconstructed", units_ordered: 5,
  ordered_units: ["Militia", "Man-at-Arms"],
  segments: [], variant_breakdown: "not_estimated",
  steps: [{ position: 1, unit_id: 75, unit: "Man-at-Arms", tech_id: 222, tech: "Man-at-Arms",
    age: "Feudal Age", ordered_s: [640, 680], evidence: "observed" }],
};
const scout: Line = {
  root_unit_id: 448, name: "Scout Cavalry", evidence: "reconstructed", units_ordered: 0, ordered_units: [], steps: [],
  segments: [], variant_breakdown: "not_estimated",
};
const unit = (name: string | null, ordered_total: number) => ({
  player: 1, unit: name, ordered_total, ordered_per_building: ordered_total, first_order_s: 300,
  evidence: "reconstructed" as const,
});
const upgrade = (tech: string, t_s: number, player = 1) => ({
  player, tech, t_s, is_military: true, evidence: "observed" as const,
});

test("one row per line uses the API total, preserves line order and keeps standalone units", () => {
  const units = [unit("Militia", 3), unit("Man-at-Arms", 2), unit("Archer", 4), unit(null, 1)];
  const grouped = groupComposition(units, [scout, militia]);
  assert.deepEqual(grouped.lines.map((line) => line.units_ordered), [0, 5]);
  assert.deepEqual(grouped.standalone, units.slice(2));
  assert.deepEqual(groupComposition(units, []), { lines: [], standalone: units });
});

test("other upgrades exclude all exact matches for the selected player only", () => {
  const techs = [upgrade("Man-at-Arms", 640), upgrade("Man-at-Arms", 680),
    upgrade("Man-at-Arms", 640, 2), upgrade("Man-at-Arms", 700), upgrade("Fletching", 640)];
  assert.deepEqual(otherUpgrades(techs, 1, [militia]), techs.slice(3));
  assert.deepEqual(otherUpgrades(techs, 2, []), [techs[2]]);
});

test("line messages describe orders and explain every unavailable state", () => {
  assert.equal(militaryLineMessage("Militia", 74), "Militia line");
  assert.equal(militaryLineMessage(null, 74), "Unknown unit (ID 74)");
  assert.equal(orderedUpgradeMessage("Long Swordsman"), "Long Swordsman ordered");
  assert.equal(orderSegmentMessage("Long Swordsman", 207), "Ordered after the Long Swordsman order");
  assert.equal(orderSegmentMessage("tech_1402", 1402), "Ordered after the Unknown technology (ID 1402) order");
  assert.equal(unorderedUpgradesMessage(["Long Swordsman", "Champion"]), "Not ordered: Long Swordsman, Champion");
  assert.equal(upgradeOrderCountMessage(2), "2 orders");
  assert.match(en.progressionNote, /canceled or rejected.*catalog/);
  assert.doesNotMatch([en.progressionNote, en.upgradeOrdered, en.noUpgradeOrdered].join(" "), /upgraded|researched|completed|produced|trained/i);
  const reasons = [null, "unknown_civ", "incomplete", "header_unvalidated", "no_orders", "no_build",
    "unsupported_build", "not_imported", "invalid"] as const;
  assert.equal(new Set(reasons.map(progressionUnavailableMessage)).size, reasons.length);
});
