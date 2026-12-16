import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { changeFilter, matrixTone, missingDecisions, sortCivilizations, stackCivilizations,
  type PerformanceReport } from "./performance.ts";

const fixture = JSON.parse(readFileSync(new URL("../e2e/performance-fixture.json", import.meta.url), "utf8"));
const report: PerformanceReport = fixture.reports[""];

test("changing a filter keeps its parents and lets the API resolve downstream defaults", () => {
  assert.deepEqual(changeFilter(report.filters, "player", "p2"), { player: "p2" });
  assert.deepEqual(changeFilter(report.filters, "mode", "all"), { player: "p1", mode: "all" });
  assert.deepEqual(changeFilter(report.filters, "build", "all"), { player: "p1", mode: "ranked_1v1", build: "all" });
  assert.deepEqual(changeFilter(report.filters, "map", "Arena"),
    { player: "p1", mode: "ranked_1v1", build: "188329", map: "Arena" });
});

test("civilizations sort without mutating the response and put missing rates last", () => {
  const unclassified = { ...report.civs[0], key: "Unclassified", stat: { ...report.overall, win_rate: null } };
  const rows = [unclassified, ...report.civs];
  assert.equal(sortCivilizations(rows, "win_rate", true).at(-1)?.key, unclassified.key);
  assert.equal(sortCivilizations(rows, "win_rate", false).at(-1)?.key, unclassified.key);
  assert.equal(sortCivilizations(report.civs, "key", false)[0].key, "Britons");
  assert.equal(sortCivilizations(report.civs, "games", true)[0].key, "Franks");
  assert.equal(rows[0], unclassified);
});

test("matrix mutes sparse cells and leaves missing values unknown", () => {
  const britons = report.civs.find(({ key }) => key === "Britons");
  const portuguese = report.civs.find(({ key }) => key === "Portuguese");
  assert.equal(matrixTone(undefined, 0.5, 5), "unknown");
  assert.equal(matrixTone(britons?.stat, null, 5), "unknown");
  assert.equal(matrixTone(britons?.stat, report.overall.win_rate, 5), "higher");
  assert.equal(matrixTone(portuguese?.stat, report.overall.win_rate, 5), "higher-faint");
  assert.equal(missingDecisions(report), 0);
  assert.equal(missingDecisions(fixture.empty), 10);
});

test("civilizations with the same record share one point", () => {
  const civ = (key: string, wins: number, losses: number) => ({
    key, pick_rate: (wins + losses) / 12, openings: [], maps: [], opponents: [], builds: [],
    stat: { games: wins + losses, wins, losses, unknown: 0, win_rate: wins / (wins + losses), low: 0, high: 1 },
  });
  const points = stackCivilizations([civ("Celts", 1, 2), civ("Huns", 1, 2), civ("Wei", 2, 1), civ("Goths", 1, 0)], 3);
  assert.deepEqual(points.map((point) => point.keys), [["Celts", "Huns"], ["Wei"]]);
});
