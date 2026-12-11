import assert from "node:assert/strict";
import test from "node:test";
import { buildRows, type BuildEvent } from "./build-order.ts";

function event(t_s: number, kind: BuildEvent["kind"], what: string, qty_total: number | null = null, qty_per_building = qty_total): BuildEvent {
  return { player: 1, t_s, kind, what, qty_total, qty_per_building, age: "Dark Age", evidence: "observed" };
}

test("agrupa por huecos consecutivos de hasta 60 s y conserva las lecturas de cantidad", () => {
  const rows = buildRows([
    event(0, "train", "Villager x2 (acum. 2)", 2, 4),
    event(4, "build", "House"),
    event(20, "build", "Mill"),
    event(60, "train", "Villager x1 (acum. 3)"),
    event(64, "build", "House"),
    event(121, "train", "Villager x1 (acum. 4)"),
  ], true, true);
  assert.equal(rows.length, 4);
  assert.match(rows[0].label, /3 or 5.*3 cumulative.*2 commands/);
  assert.equal(rows[0].evidence, "reconstructed");
  assert.equal(rows[1].grouped, 2);
  assert.equal(rows[2].label, "Mill");
  assert.equal(rows[3].t_s, 121);
});

test("la orden individual conserva cantidades alternativas y marca su reconstrucción", () => {
  const [row] = buildRows([event(700, "train", "Militia x2", 2, 4)], false, false);
  assert.equal(row.label, "Militia x2 or 4");
  assert.equal(row.evidence, "reconstructed");
});
