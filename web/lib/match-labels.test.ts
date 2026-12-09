import assert from "node:assert/strict";
import { test } from "node:test";
import { modeLabel } from "./match-labels.ts";

test("localiza los modos clasificatorios y conserva los demás valores", () => {
  assert.equal(modeLabel("ranked_1v1"), "1v1 clasificatoria");
  assert.equal(modeLabel("ranked_team"), "Equipos clasificatoria");
  assert.equal(modeLabel("custom"), "custom");
  assert.equal(modeLabel(null), null);
});
