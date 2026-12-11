import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { components } from "../api-types";
import { counterNameMessage, evidenceMessage, findingMessage, formatDifference, formatTime, habitMessage, limitMessage, possessive, strategyLabelMessage,
  strategyMessage, strategyStatusMessage, typeMessage } from "./en.ts";

type Finding = components["schemas"]["ReviewFinding"];
const fixtures = JSON.parse(readFileSync(new URL("../../e2e/coach-fixtures.json", import.meta.url), "utf8"));
const example = (id: string, params: Finding["params"] = {}): Finding => ({
  id, params, players: [1, 2], type: "fact", evidence: "observed", priority: 1, sources: [], section: null, t_s: null,
});

test("the engine identifiers in the fixtures all have English messages", () => {
  const { messageIds } = fixtures;
  for (const id of messageIds.findings) {
    assert.notEqual(findingMessage(example(id)), findingMessage(example("unknown")), id);
  }
  for (const [key, message] of [
    ["types", typeMessage], ["habits", habitMessage], ["limits", limitMessage], ["labels", strategyLabelMessage],
  ] as const) {
    assert.ok(messageIds[key].length > 0, key);
    for (const id of messageIds[key]) assert.notEqual(message(id), message("unknown"), id);
  }
  for (const evidence of ["observed", "reconstructed", "estimated"]) assert.notEqual(evidenceMessage(evidence), "Unknown");
  for (const status of ["classified", "mixed", "ambiguous", "insufficient_signals", "unsupported"]) {
    assert.match(strategyMessage({ status, labels: [] } as components["schemas"]["StrategyRead"]), /Experimental/);
    assert.notEqual(strategyStatusMessage(status), strategyStatusMessage("unknown"));
  }
});

test("English copy describes observed orders and historical review windows", () => {
  assert.match(findingMessage(example("finding.line_upgrade_not_ordered", { tech_id: 435, line: "knight", line_units: 8 })),
    /no Bloodlines order was recorded alongside 8 Knights ordered/i);
  assert.equal(findingMessage(example("recommendation.review_window", { t_start: 50, t_end: 97 })),
    "Review your recorded orders from 00:50 to 01:37.");
  assert.equal(formatDifference(-1420), "−1,420 less");
  assert.equal(formatDifference(155, "time"), "02:35 later");
  assert.equal(formatDifference(45, "duration"), "00:45 more");
  assert.equal(formatDifference(-45, "duration"), "00:45 less");
  for (const match of Object.values(fixtures) as { review?: { findings: Finding[] } }[]) {
    for (const finding of match.review?.findings ?? []) {
      const phrase = findingMessage(finding);
      assert.doesNotMatch(phrase, /failed|mistake|because you lost|\bby\s+\d+:\d+/i);
      if (finding.type === "recommendation") assert.match(phrase, /^(Review|Practise)\b/);
    }
  }
});

test("counter options use readable interface labels with a fallback", () => {
  assert.equal(counterNameMessage("skirmisher"), "Skirmishers");
  assert.equal(counterNameMessage("upgraded_militia"), "Upgraded militia");
  assert.equal(counterNameMessage("unrecognized"), "Unknown counter option");
});

test("possessive uses second person for the selected player", () => {
  assert.equal(possessive("You"), "your");
  assert.equal(possessive("You", true), "Your");
  assert.equal(possessive("Opponent"), "Opponent’s");
  assert.equal(findingMessage(example("finding.counter_check", { ordered_line: "archer", opposing_line: "militia" }),
    { playerName: (id) => id === 2 ? "You" : "Opponent" }),
    "Opponent ordered Archers during your Militia line window in this age.");
});

test("message catalog never calls villager orders production", async () => {
  const { en } = await import("./en.ts");
  for (const value of Object.values(en)) if (typeof value === "string") {
    assert.doesNotMatch(value, /villager(?:s)?[^.\n]*(?:production|produced|trained)|(?:production|produced|trained)[^.\n]*villager(?:s)?/i);
  }
});

test("Idle TC seconds format as m:ss", () => {
  assert.equal(formatTime(65), "01:05");
  assert.equal(formatTime(0), "00:00");
});
