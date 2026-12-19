import { readFileSync } from "node:fs";
import { mapIds } from "./map-fixtures.mjs";

const ids = Object.fromEntries(Object.entries({
  complete: "a", awaiting: "b", unvalidated: "c", noAges: "d", unconfirmed: "e",
  incompatibleIdle: "f", unknown: "1", noMilitary: "2", outdated: "3", loading: "4", staleIdle: "5", missing: "0",
}).map(([name, pattern]) => [name, pattern.repeat(32)]));
export { ids };
const coachCases = JSON.parse(readFileSync("e2e/coach-fixtures.json", "utf8"));
delete coachCases.messageIds;
export const coachIds = Object.fromEntries(Object.keys(coachCases).map((name, i) => [
  name, name === "progression" ? `c2${"0".repeat(30)}` : `c1${i.toString(16).padStart(30, "0")}`,
]));
export const fixtureBuildOrders = new Map();

const metric = (value, evidence = "observed", unit = null, note = null) => ({ value, evidence, unit, note });
const missing = (note) => metric(null, "unknown", null, note);
const seconds = (value, evidence) => metric(value, evidence, "s");
const idleNote = "Estimación, no medición: supone colas nominales sin cancelaciones, rechazos por recursos o población, ni bonos de civilización. Las comparaciones con otra versión del juego mostraron diferencias; su magnitud y sentido en este build no están validados.";
const ordersNote = "Órdenes emitidas, no unidades producidas.";
const amountsNote = "Dos lecturas sin verificar del campo amount: total y por edificio.";
const noAgeNote = "No se detectaron llegadas a edades.";
const noCatalog = "La versión de guardado no está validada para usar el catálogo.";
const duration = 2412;
const participants = [1, 2];
const ages = ["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"];
const arrivalTimes = { 1: [0, 575, 1121, 1910], 2: [0, 603, 1042, 2040] };
const ageAt = (player, t) => ages[arrivalTimes[player].findLastIndex((s) => s <= t)];
const ageUps = participants.flatMap((player) => ages.slice(1).map((age, i) => {
  const arrival = arrivalTimes[player][i + 1];
  const nominal = [130, 160, 190][i];
  return { player, age, arrival_s: seconds(arrival), order_s: seconds(arrival - nominal - 4),
    queue_wait_s: seconds(4, "reconstructed"), effective_start_s: seconds(arrival - nominal, "reconstructed"),
    implied_speed: metric(1, "reconstructed") };
}));

function event(player, t_s, what, kind, qty_total = null, qty_per_building = qty_total) {
  return { player, t_s, what, kind, qty_total, qty_per_building, age: ageAt(player, t_s),
    evidence: qty_total === qty_per_building ? "observed" : "reconstructed" };
}

export const fullBuild = participants.flatMap((player) => {
  let cumulative = 0;
  const villagers = Array.from({ length: 107 - 4 * player }, (_, i) => {
    const qty = i > 42 && i % 6 === 0 ? 2 : 1;
    cumulative += qty;
    return event(player, 3 * player + i * (22 + (i > 60 ? .2 : 0)), `Villager x${qty} (acum. ${cumulative})`,
      "train", qty, i > 50 && i % 8 === 0 ? qty * 2 : qty);
  });
  const buildings = [[20, "House"], [54, "House"], [111, "Lumber Camp"], [167, "Mill"], [303, "Palisade Wall"],
    [353, "Barracks"], [478, "Farm"], [560, "Farm"], [669, "Blacksmith"], [825, "House"], [1095, "Farm"],
    [1191, "Town Center"], [1227, "House"], [1424, "Monastery"], [1490, "House"], [1528, "House"],
    [1755, "Castle"], [1864, "House"], [2007, "Farm"], [2139, "House"], [2351, "House"]].map(([t, name]) =>
    event(player, t + player * 11, name, "build"));
  const production = Array.from({ length: 34 }, (_, i) => {
    const names = player === 1 ? ["Scout Cavalry", "Knight", "Battering Ram"] : ["Archer", "Skirmisher", "Spearman"];
    const qty = 1 + (i % 4);
    return event(player, 589 + player * 25 + i * 51, `${names[i % names.length]} x${qty}`, "train", qty, i > 13 && i % 2 ? qty * 2 : qty);
  });
  const techNames = player === 1 ? ["Loom", "Scale Barding Armor", "Forging", "Bloodlines", "Cavalier"]
    : ["Loom", "Fletching", "Crossbowman", "Bodkin Arrow", "Bracer"];
  const techs = techNames.map((tech, i) => event(player, i === 0 ? 457 + 3 * player : 625 + i * 336 + player * 27, tech, "research"));
  const advancements = ageUps.filter((r) => r.player === player).map((r) => event(player, r.order_s.value, r.age, "age"));
  return [...villagers, ...buildings, ...production, ...techs, ...advancements];
}).sort((a, b) => a.t_s - b.t_s);

function orders(filter, evidence, note) {
  return { evidence, note, points: participants.flatMap((player) => {
    let total = 0;
    let perBuilding = 0;
    const points = fullBuild.filter((event) => event.player === player && filter(event)).map((event) => {
      total += event.qty_total ?? 1;
      perBuilding += event.qty_per_building ?? 1;
      return { player, minute: event.t_s / 60, total, per_building: perBuilding === total ? null : perBuilding };
    });
    return [{ player, minute: 0, total: 0, per_building: null }, ...points, { ...points.at(-1), minute: duration / 60 }];
  }) };
}

const isVillager = (row) => row.kind === "train" && row.what.startsWith("Villager");
const isMilitary = (row) => row.kind === "train" && !isVillager(row);
const militaryOrders = fullBuild.filter(isMilitary);
const villages = orders(isVillager, "reconstructed", `${ordersNote} ${amountsNote}`);
const houses = orders((row) => row.what === "House", "observed", ordersNote);
const militarySeries = orders(isMilitary, "reconstructed", `${ordersNote} ${amountsNote}`);
const militaryUnits = participants.flatMap((player) => {
  const rows = militaryOrders.filter((row) => row.player === player);
  const groups = Object.groupBy(rows, (row) => row.what.replace(/ x\d+$/, ""));
  return Object.entries(groups).map(([unit, events]) => ({
    player, unit, ordered_total: events.reduce((n, r) => n + r.qty_total, 0),
    ordered_per_building: events.reduce((n, r) => n + r.qty_per_building, 0),
    first_order_s: events[0].t_s, evidence: "reconstructed",
  }));
});
const marketEvents = participants.flatMap((player) => Array.from({ length: player + 2 }, (_, i) =>
  event(player, 841 + i * 375 + 12 * player, i % 2 ? "Venta en el mercado" : "Compra en el mercado", "market")));
const ageSpanish = ["Oscura", "Feudal", "Castillos", "Imperial"];
const arrived = ageUps.map((r) => event(r.player, r.arrival_s.value, `Llegada a ${ageSpanish[ages.indexOf(r.age)]}`, "age"));
const timeline = [...fullBuild.filter((r) => !isVillager(r)), ...marketEvents, ...arrived, event(2, duration, "Rendición", "other")]
  .map(({ qty_total, qty_per_building, ...row }) => ({
    ...row, what: qty_total !== qty_per_building ? row.what.replace(/ x\d+$/, ` x${qty_total} o ${qty_per_building}`) : row.what,
  })).sort((a, b) => a.t_s - b.t_s);
const idle = participants.flatMap((player) => ages.map((age, i) => ({
  player, age, idle_s: metric([12, 31, 122, 43][i] + (player - 1) * 17, "estimated", "TC-s"),
  n_tcs: metric(2, "reconstructed"), n_tcs_identified: metric(i < 2 ? 1 : 2, "reconstructed"),
  tc_equivalent: metric([1, 1, 1.5, 2][i], "reconstructed"),
  comparable: true, issues: [], note: idleNote, algorithm_version: 4, stale: false,
})));
const commands = participants.flatMap((player) => Array.from({ length: 40 }, (_, minute) => ({
  player, minute, commands: Math.round(29 + minute * .19 + 12 * Math.sin(minute * 1.07 + player) + minute % 7 * 2), evidence: "observed",
})));
const byType = participants.flatMap((player) => {
  const total = commands.filter((r) => r.player === player).reduce((sum, r) => sum + r.commands, 0);
  return [["MOVE", total - 340], ["QUEUE", 255], ["BUILD", 85]].map(([action, n]) => ({ player, action, n, evidence: "observed" }));
});
const cpm = Object.fromEntries(participants.map((player) => [player, metric(
  Math.round(byType.filter((r) => r.player === player).reduce((sum, r) => sum + r.n, 0) / (duration / 60) * 10) / 10,
  "observed", "comandos/min", "Comandos registrados por minuto. No es eAPM.",
)]));
const comparisonRow = (key, label, make, evidence = "observed") => ({
  key, label, evidence, values: participants.map((player) => ({ player, metric: make(player) })),
});
function orderMetric(series, player, minute = Infinity) {
  const point = series.points.filter((r) => r.player === player && r.minute <= minute).at(-1);
  const value = point.per_building === null ? point.total : `${point.total} o ${point.per_building}`;
  return metric(value, series.evidence, null, series.note);
}

const comparison = [
  ...["Feudal", "Castillos", "Imperial"].map((age, i) => comparisonRow(
    ["age_arrival_feudal", "age_arrival_castle", "age_arrival_imperial"][i], `Llegada a ${age}`, (p) => seconds(arrivalTimes[p][i + 1]),
  )),
  comparisonRow("first_military_order", "Primera orden militar", (p) => seconds(militaryOrders.find((r) => r.player === p).t_s)),
  comparisonRow("villagers_by_10", "Aldeanos pedidos hasta el minuto 10", (p) => orderMetric(villages, p, 10), "reconstructed"),
  comparisonRow("military_orders", "Unidades militares pedidas", (p) => orderMetric(militarySeries, p), "reconstructed"),
  comparisonRow("houses_ordered", "Casas ordenadas", (p) => orderMetric(houses, p)),
  comparisonRow("commands_per_min", "Comandos/min (no es eAPM)", (p) => cpm[p]),
];
const limitations = [
  { code: "housed", text: "El replay no registra bloqueos de población." },
  { code: "resources", text: "La grabación no contiene saldos de recursos." },
  { code: "combat", text: "Daño, bajas y ejército vivo no están disponibles." },
  { code: "idle_tc", text: idleNote },
];
const unknownIdentity = { state: "unknown", me: null, note: "Configura tu Profile ID o elige tu participante." };
const unknownResult = { state: "unknown", winner: null, resigned: [], source: "no determinado",
  reliability: "unknown", evidence: "unknown", note: "El final de la partida no está confirmado." };

const unavailableInvestment = (reason) => ({
  status: "unavailable", reason, measure: "nominal_base_ordered", evidence: "estimated",
  label: "Nominal Investment — Estimated", provenance: null, participants: [],
});
const unavailableProgression = (reason) => ({
  status: "unavailable", reason, algorithm_version: 2, catalog_id: null, participants: [],
});

const complete = {
  contract_version: "9",
  review: { state: "limited", findings: [], strengths: [], improvements: [], strategic: [], practice: [], limits: ["orders_not_execution"],
    strategy: [], checks: [], matchups: [], thresholds: {}, review_algorithm_version: 11, review_rules_version: 10 },
  strategy: { experimental: true, algorithm_version: 4, rules_version: 4, catalog_id: null,
    thresholds: {}, context: { map_name: null, map_class: "unknown", game_type: "1v1" }, participants: [], limits: [] },
  investment: unavailableInvestment("no_orders"),
  progression: unavailableProgression("no_orders"),
  completeness: { state: "complete", label: "Grabación completa", reasons: [] },
  compatibility: { catalog: "validated", notes: [], suppressed: [] },
  header: {
    mode: metric("ranked_1v1", "reconstructed"), map: metric("Arabia"), duration_s: seconds(duration),
    game_build: metric(188329), game_version: metric("VER 9.4"), save_version: metric(68.9),
    header_validated: true, duel_confirmed: true,
  },
  players: [
    { number: 1, alias: "Jugador 1", civ: metric("Franks"), rating: metric(1450) },
    { number: 2, alias: "Jugador 2", civ: metric("Britons"), rating: metric(1474) },
  ],
  identity: { state: "profile", me: 1, note: null },
  result: { state: "determined", winner: 1, resigned: [2], evidence: "reconstructed", source: "RESIGN (inferido)",
    reliability: "medium", note: "Resultado inferido de una rendición." },
  age_ups: ageUps, age_ups_status: "available", age_ups_note: null,
  production: participants.map((p) => ({ player: p, villager_orders: orderMetric(villages, p), house_orders: orderMetric(houses, p), by_age: null })),
  idle_tc: idle,
  comparison,
  economy: { villager_series: villages, house_series: houses, market: Object.fromEntries(participants.map((n) => [
    n, { buys: metric(marketEvents.filter((r) => r.player === n && r.what.startsWith("Compra")).length),
      sells: metric(marketEvents.filter((r) => r.player === n && r.what.startsWith("Venta")).length) },
  ])) },
  military: { units: militaryUnits, series: militarySeries, techs: fullBuild.filter((row) => row.kind === "research")
    .map((r) => ({ player: r.player, t_s: r.t_s, tech: r.what, is_military: r.what !== "Loom", evidence: "observed" })) },
  build_order_totals: Object.fromEntries(participants.map((p) => [p, fullBuild.filter((r) => r.player === p).length])),
  timeline,
  activity: { per_minute: commands, commands_per_min: cpm, by_type: byType },
  limitations,
  technical: { parser: "fixture-parser", header_parser: "fixture-header", refdata: "fixture-catalog", result_schema: 2, engine: "fixture-engine",
    idle_sensitivity: idle.map((row) => ({ player: row.player, age: row.age, batch_exponent: .8, evidence: "estimated", algorithm_version: row.algorithm_version,
      idle_s: row.idle_s.value + 3, idle_inner_s: row.idle_s.value, idle_tail_s: 3, speed: 1,
      n_tcs: row.n_tcs.value, n_tcs_identified: row.n_tcs_identified.value, multi_target_orders: 0, unknown_tc_orders: 0, queue_resync_phantom_s: 0 })) },

  warnings: [],
};
const emptySeries = { points: [], evidence: "observed", note: ordersNote };
const noAges = { ...complete, age_ups: [], age_ups_status: "none_detected", age_ups_note: noAgeNote,
  comparison: comparison.filter((r) => !r.key.startsWith("age_arrival_")),
  timeline: timeline.filter((r) => r.kind !== "age") };
const noMilitary = { ...complete, military: { units: [], series: emptySeries, techs: [] },
  comparison: comparison.filter((r) => !r.key.includes("military")),
  timeline: timeline.filter((r) => r.kind !== "train") };
const partial = {
  ...noAges, review: { ...complete.review, state: "insufficient" }, header: { ...complete.header, duration_s: missing("No se dispone de duración final.") }, result: unknownResult,
  investment: unavailableInvestment("incomplete"),
  progression: unavailableProgression("incomplete"),
  economy: { villager_series: emptySeries, house_series: emptySeries, market: null },
  military: { units: [], series: emptySeries, techs: [] }, idle_tc: [], production: [], comparison: [], timeline: [],
  build_order_totals: {}, activity: { per_minute: [], commands_per_min: {}, by_type: [] },
  technical: { ...complete.technical, idle_sensitivity: [] },
};
export const fixtures = new Map([
  [ids.complete, complete],
  [ids.loading, complete],
  [ids.unknown, { ...complete, identity: unknownIdentity }],
  [ids.noAges, noAges],
  [ids.noMilitary, noMilitary],
  [ids.awaiting, { ...partial, completeness: { state: "awaiting_end", label: "Grabación incompleta", reasons: ["Aún no se encontró el postgame."] } }],
  [ids.unconfirmed, { ...partial, completeness: { state: "end_unverified", label: "Final no confirmado", reasons: ["Falta evidencia de cierre."] } }],
  [ids.unvalidated, {
    ...partial, result: complete.result, compatibility: { catalog: "unvalidated", notes: [noCatalog],
      suppressed: ["civ", "map", "game_build", "production", "idle_tc", "build_order", "economy", "military"].map((field) => ({ field, reason: noCatalog })) },
    header: { ...complete.header, header_validated: false, map: missing("Mapa no disponible para esta versión."), game_build: missing(null) },
    investment: unavailableInvestment("header_unvalidated"),
    progression: unavailableProgression("header_unvalidated"),
    players: complete.players.map((p) => ({ ...p, civ: missing(null), rating: missing("El postgame no incluye rating.") })),
    warnings: [noCatalog],
  }],
  [ids.incompatibleIdle, { ...complete, idle_tc: idle.map((r) => ({
    ...r, comparable: false, issues: [r.player === 1 ? "hay órdenes dirigidas a varios TC" : "hay órdenes de TC de duración desconocida"],
  })) }],
  [ids.staleIdle, { ...complete,
    idle_tc: idle.map((row) => ({ ...row, algorithm_version: 3, stale: true, n_tcs_identified: missing(null), tc_equivalent: missing(null) })),
    technical: { ...complete.technical, idle_sensitivity: [
      ...complete.technical.idle_sensitivity.map((row) => ({ ...row, algorithm_version: 3, n_tcs_identified: null })),
      { ...complete.technical.idle_sensitivity[0], idle_s: 999 },
    ] },
  }],
]);

for (const [name, { build_order_rows, ...snapshot }] of Object.entries(coachCases)) {
  const source = name === "unvalidated" ? fixtures.get(ids.unvalidated) : complete;
  fixtures.set(coachIds[name], { ...source, ...snapshot });
  if (build_order_rows) fixtureBuildOrders.set(coachIds[name], build_order_rows);
}

for (const id of Object.values(mapIds)) fixtures.set(id, complete);

export const productionId = "6".repeat(32);
export const productionGross = [
  { player: 1, samples: [[0, 0, 0], [63000, 0, 5], [630000, 2, 5],
    [900000, 3, 5], [1400000, 7, 5], [1600000, 18, 5], [3600000, 18, 5]] },
  { player: 2, samples: [[0, 0, 0], [720000, 2, 0], [1500000, 8, 0], [3600000, 8, 0]] },
];
const productionLines = [
  [38, "Knight", ["Knight"], 4],
  [4, "Archer", ["Archer"], 2],
  [93, "Spearman", ["Spearman"], 1],
  [74, "Militia", ["Militia", "Man-at-Arms"], 7],
].map(([root_unit_id, name, ordered_units, units_ordered]) => ({
  root_unit_id, name, ordered_units, units_ordered, evidence: "reconstructed", variant_breakdown: "not_estimated",
  steps: name === "Spearman" ? [{ unit_id: 358, unit: "Pikeman", tech_id: 197, tech: "Pikeman",
    ordered_s: [1200], position: 1, age: "Castle Age", evidence: "observed" }] : [],
  segments: [{ after_tech: null, after_tech_id: null, from_s: 0, to_s: null, units_ordered }],
}));
fixtures.set(productionId, {
  ...complete,
  header: { ...complete.header, duration_s: seconds(3600, "observed") },
  military: {
    ...complete.military,
    series: { ...complete.military.series, points: productionGross.flatMap(({ player, samples }) =>
      samples.map(([t_ms, total]) => ({ player, minute: t_ms / 60000, total, per_building: total }))) },
    units: [...productionLines.flatMap(({ ordered_units, units_ordered }) =>
      ordered_units.map((unit, index) => ({
        player: 1, unit, ordered_total: index === 0 ? units_ordered - ordered_units.length + 1 : 1,
        ordered_per_building: units_ordered, first_order_s: 600 + index, evidence: "reconstructed",
      }))),
    { player: 1, unit: "Galley", ordered_total: 4, ordered_per_building: 4, first_order_s: 1600, evidence: "reconstructed" },
    { player: 2, unit: "Scout Cavalry", ordered_total: 8, ordered_per_building: 8, first_order_s: 720, evidence: "reconstructed" }],
  },
  progression: { ...complete.progression, status: "ready", reason: null, participants: [
    { player: 1, status: "ready", lines: productionLines },
    { player: 2, status: "ready", lines: [] },
  ] },
});

// A context-only review with more intervals than fit in the rail.
export const manyMomentsId = "f2".repeat(16);
const contextMatch = fixtures.get(coachIds.strategySignals);
const timedContext = contextMatch.review.findings.find(({ priority }) => priority === 4);
const extraMoments = [840, 360, 720, 480, 960].map((start_s, index) => ({
  ...timedContext, priority: 30 + index,
  params: { ...timedContext.params, t_start: start_s, t_end: start_s + 60 },
}));
fixtures.set(manyMomentsId, {
  ...contextMatch,
  review: { ...contextMatch.review, findings: [...contextMatch.review.findings, ...extraMoments] },
});

// SI-2: Reviews sintéticos producidos por el motor (scripts/make_coherence_fixtures.py).
const coherenceCases = JSON.parse(readFileSync("e2e/coherence-fixtures.json", "utf8"));
// The c1, c2 and c3 prefixes belong to the coach, progression and map fixtures: reusing one silently replaced them.
export const coherenceIds = Object.fromEntries(Object.keys(coherenceCases).map((name, i) => [
  name, `c4${i.toString(16).padStart(30, "0")}`,
]));
for (const [name, { review, strategy }] of Object.entries(coherenceCases)) {
  if (fixtures.has(coherenceIds[name])) throw new Error(`Fixture id collision: ${coherenceIds[name]}`);
  fixtures.set(coherenceIds[name], { ...fixtures.get(coachIds.timedCounter), review, strategy });
}
