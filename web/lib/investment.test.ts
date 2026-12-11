import assert from "node:assert/strict";
import test from "node:test";
import {
  ageRows, ages, categories, coveragePercent, defaultParticipant, investmentMessage,
  methodTotals, resourceValue, type Investment, type InvestmentView,
} from "./investment.ts";

const zero = { food: 0, wood: 0, gold: 0, stone: 0 };
const view: InvestmentView = {
  total: zero, by_age: { undetermined: zero }, by_category: {}, by_age_category: {},
  timeline: [], timeline_by_category: {},
};

test("prefers the known identity, then the first participant in match order", () => {
  const players = [{ number: 3 }, { number: 1 }, { number: 2 }];
  assert.equal(defaultParticipant(players, 2), 2);
  assert.equal(defaultParticipant(players, null), 3);
  assert.equal(defaultParticipant(players, 99), 3);
  assert.equal(defaultParticipant([], null), undefined);
});

test("lists categories and ages in display order with English labels", () => {
  assert.deepEqual(categories, [
    ["economic_unit", "Economic units"], ["military_unit", "Military units"],
    ["support_unit", "Support units"], ["unclassified_unit", "Unclassified units"],
    ["building", "Buildings"], ["technology", "Technologies"], ["age_up", "Age-ups"],
  ]);
  assert.deepEqual(ages, [
    ["Dark Age", "Dark Age"], ["Feudal Age", "Feudal Age"], ["Castle Age", "Castle Age"],
    ["Imperial Age", "Imperial Age"], ["undetermined", "Undetermined"],
  ]);
  assert.deepEqual(ageRows(view).map(({ label }) => label), ages.slice(0, 4).map(([, label]) => label));
  const valued = { ...zero, wood: 7 };
  const nonstandard = { ...view, by_age: { undetermined: valued },
    by_age_category: { undetermined: { military_unit: zero }, "Feudal Age": { military_unit: valued } } };
  assert.deepEqual(ageRows(nonstandard).at(-1), { label: "Undetermined", values: valued });
  assert.deepEqual(ageRows(nonstandard, "military_unit")[1], { label: "Feudal Age", values: valued });
  assert.equal(ageRows(nonstandard, "military_unit").length, 4);
});

test("complete category totals include military exactly once and reconcile with nominal total", () => {
  const by_category = {
    economic_unit: { ...zero, food: 20 }, military_unit: { ...zero, gold: 10 },
    support_unit: { ...zero, wood: 3 }, unclassified_unit: zero, building: { ...zero, stone: 4 },
    technology: { ...zero, food: 2 }, age_up: { ...zero, food: 5 },
  };
  assert.equal(categories.filter(([id]) => id === "military_unit").length, 1);
  for (const resource of ["food", "wood", "gold", "stone"] as const) {
    assert.equal(categories.reduce((sum, [id]) => sum + by_category[id][resource], 0),
      Object.values(by_category).reduce((sum, value) => sum + value[resource], 0));
  }
});

test("explains each status and reason", () => {
  const cases: [Investment["status"], Investment["reason"], RegExp][] = [
    ["no_catalog", "not_imported", /Importa el catálogo de esta build/],
    ["no_catalog", "unsupported_build", /carece de un catálogo compatible/],
    ["no_catalog", "invalid", /dañado. Vuelve a importarlo/],
    ["no_catalog", "no_build", /no pudo identificar la build de la grabación/],
    ["unavailable", "incomplete", /grabación está incompleta/],
    ["unavailable", "header_unvalidated", /cabecera.* sin validar/],
    ["unavailable", "no_orders", /Vuelve a subir la partida/],
  ];
  for (const [status, reason, expected] of cases) assert.match(investmentMessage({ status, reason })!, expected);
  assert.equal(investmentMessage({ status: "ready", reason: null }), null);
});

test("formats coverage and distinguishes a known zero from a partial or absent value", () => {
  assert.equal(coveragePercent(2 / 3)?.replace(/\s/g, " "), "66,7 %");
  assert.equal(coveragePercent(0)?.replace(/\s/g, " "), "0 %");
  assert.equal(coveragePercent(null), null);
  assert.equal(resourceValue(0, false), 0);
  assert.equal(resourceValue(0, true), null);
  assert.equal(resourceValue(12, true), 12);
  assert.equal(resourceValue(undefined, false), null);
});

test("presents each methodology scenario as its own resource totals", () => {
  const principal = { ...zero, food: 13 };
  const raw = { ...zero, food: 18, wood: 23 };
  const sensitivity = { ...zero, food: 35 };
  const result = methodTotals({
    principal: { ...view, total: principal }, raw_orders: { ...view, total: raw },
    amount_per_building: { ...view, total: sensitivity },
  });
  assert.deepEqual(result, { raw, sensitivity });
});
