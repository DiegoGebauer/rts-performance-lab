import assert from "node:assert/strict";
import { test } from "node:test";
import { placeLaneLabels } from "./lane-layout.ts";

test("places labels in three non-overlapping rows and anchors near the right edge", () => {
  const events = [
    { x: 400, text: "A" }, { x: 410, text: "B" }, { x: 420, text: "C" },
    { x: 430, text: "D" }, { x: 950, text: "long label" },
  ];
  const placed = placeLaneLabels(events, 1000);
  assert.deepEqual(placed.slice(0, 4).map((label) => label?.row), [0, 1, 2, undefined]);
  assert.equal(placed[4]?.anchor, "end");
  assert.ok(placed[4]!.x - placed[4]!.width >= 0);
});

test("omits a label that cannot fit inside the plot", () => {
  assert.deepEqual(placeLaneLabels([{ x: 10, text: "long label" }], 40), [null]);
});
