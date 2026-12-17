import { coachIds, fixtures, fullBuild, ids } from "./fixtures.mjs";

export const showcaseId = "7".repeat(32);

const base = fixtures.get(ids.complete);
const context = fixtures.get(coachIds.timedCounter);
const costed = fixtures.get(coachIds.investReady);
const { strategy } = fixtures.get(coachIds.strategyComparable);
const extraUnits = [
  [1, "Spearman", 604], [1, "Skirmisher", 1010], [1, "Monk", 1194],
  [2, "Scout Cavalry", 645], [2, "Knight", 1097], [2, "Mangonel", 1276],
];
const additionalOrders = extraUnits.flatMap(([player, unit, first]) =>
  [0, 9, 41, 206, 477, 788].map((offset, index) => ({
    player, t_s: first + offset, kind: "train", what: `${unit} x${index % 3 + 1}`,
    age: base.age_ups.filter((row) => row.player === player && row.arrival_s.value <= first + offset)
      .at(-1)?.age ?? "Dark Age",
    evidence: "observed", qty_total: index % 3 + 1, qty_per_building: index % 3 + 1,
  })));

// The two earliest Archer orders establish the threshold used by the Coach fixture.
const orders = fullBuild.map((row) => {
  if (row.player !== 2 || !row.what.startsWith("Archer ") || row.t_s > 792) return row;
  return { ...row, t_s: row.t_s === 792 ? 750 : row.t_s, what: "Archer x3", qty_total: 3, qty_per_building: 3 };
});
export const showcaseBuild = [...orders, ...additionalOrders].sort((a, b) => a.t_s - b.t_s);

const militaryRows = showcaseBuild.filter(({ kind, what }) => kind === "train" && !what.startsWith("Villager"));
const unitsFrom = (orderRows) => base.players.flatMap(({ number: player }) => {
  const groups = Object.groupBy(orderRows.filter((row) => row.player === player), (row) => row.what.replace(/ x\d+$/, ""));
  return Object.entries(groups).map(([unit, rows]) => ({
    player, unit, first_order_s: rows[0].t_s, evidence: "reconstructed",
    ordered_total: rows.reduce((sum, row) => sum + row.qty_total, 0),
    ordered_per_building: rows.reduce((sum, row) => sum + row.qty_per_building, 0),
  }));
});
const militaryUnits = unitsFrom(militaryRows);
const toTimeline = ({ player, t_s, kind, what, age, evidence, qty_total, qty_per_building }) => ({
  player, t_s, kind, age, evidence,
  what: qty_total === qty_per_building ? what : what.replace(/ x\d+$/, ` x${qty_total} o ${qty_per_building}`),
});
const militarySeries = base.players.flatMap(({ number: player }) => {
  let total = 0;
  let alternate = 0;
  const points = militaryRows.filter((row) => row.player === player).map((row) => {
    total += row.qty_total;
    alternate += row.qty_per_building;
    return { player, minute: row.t_s / 60, total, per_building: alternate === total ? null : alternate };
  });
  return [{ player, minute: 0, total: 0, per_building: null }, ...points,
    { ...points.at(-1), minute: base.header.duration_s.value / 60 }];
});

// Segunda ventana de revisión inventada, coherente con las órdenes de arriba.
const knights = militaryRows.filter((row) => row.player === 1 && row.what.startsWith("Knight ")
  && row.t_s > 1121 && row.t_s < 1660).reduce((sum, row) => sum + row.qty_total, 0);
const lateUpgrade = {
  ...context.review.findings.find((finding) => finding.priority === 8),
  id: "finding.line_upgrade_late", priority: 90, evidence: "observed",
  params: { line: "knight", tech_name: "Bloodlines", relevant_s: 1121, ordered_s: 1660, delay_s: 539,
    units_meanwhile: knights, techs_meanwhile: ["Forging"], start_s: 1121, end_s: 1660, age_basis: "observed" },
};

export const showcaseMatch = {
  ...base,
  players: base.players.map((player, i) => ({ ...player, alias: ["Lark", "Rowan"][i] })),
  strategy: { ...strategy, participants: strategy.participants.map((row) => row.player !== 2 ? row
    : { ...row, opening: { ...row.opening, labels: [{ id: "opening.archers", rule_id: "opening.archers" }], evidence: [] } }) },
  investment: costed.investment,
  production: costed.production,
  economy: costed.economy,
  review: {
    ...context.review,
    findings: [...context.review.findings, lateUpgrade],
    improvements: [8, 90, ...context.review.improvements.filter((priority) => priority !== 8)],
    practice: [9, ...context.review.practice.filter((priority) => priority !== 9)],
  },
  comparison: base.comparison.map((row) => {
    if (row.key !== "first_military_order" && row.key !== "military_orders") return row;
    return { ...row, values: row.values.map((entry) => {
      const first = militaryRows.find((order) => order.player === entry.player);
      const total = militarySeries.findLast((point) => point.player === entry.player);
      const value = row.key === "first_military_order" ? first.t_s
        : total.per_building === null ? total.total : `${total.total} o ${total.per_building}`;
      return { ...entry, metric: { ...entry.metric, value } };
    }) };
  }),
  timeline: [...base.timeline.filter((row) => row.kind !== "train"),
    ...militaryRows.map(toTimeline),
    { player: 1, t_s: 300, kind: "build", what: "Town Center", age: "Dark Age", evidence: "observed" },
    { player: 1, t_s: 1200, kind: "build", what: "Town Center", age: "Castle Age", evidence: "observed" },
    { player: 2, t_s: 800, kind: "build", what: "Town Center", age: "Feudal Age", evidence: "observed" },
  ].sort((a, b) => a.t_s - b.t_s),
  military: { ...base.military, units: militaryUnits, series: { ...base.military.series, points: militarySeries },
    techs: [...base.military.techs, ...[
      [1, 700, "Double-Bit Axe"], [2, 660, "Double-Bit Axe"], [1, 615, "Double-Bit Axe"],
      [1, 760, "Horse Collar"], [2, 1280, "Wheelbarrow"], [1, 900, "Fletching"],
    ].map(([player, t_s, tech]) => ({ player, t_s, tech, is_military: false, evidence: "observed" }))],
  },
  build_order_totals: Object.fromEntries(base.players.map(({ number }) =>
    [number, showcaseBuild.filter((row) => row.player === number).length])),
};

// Órdenes muy seguidas, como en una partida larga: las fichas deben agrupar sin pisarse.
export const denseId = "d9".repeat(16);
const denseRows = militaryRows.flatMap((row) => [0, 7, 15, 24].map((offset) => ({ ...row, t_s: row.t_s + offset })))
  .filter((row) => row.t_s <= base.header.duration_s.value).sort((a, b) => a.t_s - b.t_s);
export const denseMatch = {
  ...showcaseMatch,
  timeline: [...base.timeline.filter((row) => row.kind !== "train"), ...denseRows.map(toTimeline)]
    .sort((a, b) => a.t_s - b.t_s),
  military: { ...showcaseMatch.military, units: unitsFrom(denseRows) },
};
