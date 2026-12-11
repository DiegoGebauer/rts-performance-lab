import type { components } from "../api-types";

type Read = components["schemas"]["StrategyRead"];
type Finding = components["schemas"]["ReviewFinding"];
type Params = Record<string, unknown>;
type MessageContext = {
  playerName?: (player: number) => string;
  unitName?: (unit: number) => string | undefined;
  techName?: (tech: number) => string | undefined;
};

const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
export const formatNumber = (value: number) => number.format(value);
export function formatTime(seconds: number) {
  const whole = Math.floor(Math.abs(seconds));
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
}

export function formatDifference(value: number, kind: "count" | "time" = "count") {
  if (value === 0) return "Equal";
  if (kind === "time") return `${formatTime(value)} ${value < 0 ? "earlier" : "later"}`;
  return `${value < 0 ? "−" : "+"}${formatNumber(Math.abs(value))} ${value < 0 ? "less" : "more"}`;
}

function lookup(messages: Record<string, string>, id: string, fallback: string) {
  return Object.hasOwn(messages, id) ? messages[id] : fallback;
}

const evidence = { observed: "Observed", reconstructed: "Reconstructed", estimated: "Estimated", unknown: "Unknown" };
export const evidenceMessage = (id: string) => lookup(evidence, id, evidence.unknown);

const types = { fact: "Observed fact", estimate: "Estimate", difference: "Key difference",
  hypothesis: "Strategic hypothesis", recommendation: "Recommendation" };
export const typeMessage = (id: string) => lookup(types, id, "Finding");

const limits = {
  orders_not_execution: "The replay records orders. Their execution is outside this analysis.",
  civ_specific_rules_not_modelled: "Civilization-specific bonuses are outside this model.",
  investment_partial_coverage: "Only orders with known costs contribute to the nominal investment.",
  strategy_unavailable: "Strategy signals are unavailable for this replay.",
  investment_unavailable: "Nominal investment is unavailable for this replay.",
  catalog_unavailable: "The game build has no available catalog for this analysis.",
  invalid_order_amount: "Some recorded orders have an unreadable quantity.",
  unclassified_military_line: "Some military orders could not be assigned to a line.",
  unknown_unit_identity: "Some orders could not be matched to a unit.",
  team_roles_not_modelled: "This analysis describes participants individually.",
  map_class_unknown: "The map type is unknown.",
  unique_unit_by_castle_building: "The Castle production building is used as a signal for unique units.",
};
export const limitMessage = (id: string) => lookup(limits, id, "A limit applies to this analysis.");

const labels = {
  "opening.drush": "Drush", "opening.fast_castle": "Fast Castle", "opening.drush_fc": "Drush FC",
  "opening.maa": "Men-at-Arms", "opening.militia_line": "Militia line", "opening.archers": "Archers",
  "opening.scouts": "Scouts", "opening.skirms_spears": "Skirms + Spears", "opening.trush": "Tower rush",
  "transition.knights": "Knights", "transition.crossbows": "Crossbows", "transition.camels": "Camels",
  "transition.cavalry_archers": "Cavalry Archers", "transition.eagles": "Eagles",
  "transition.elephants": "Elephants", "transition.monks": "Monks", "transition.siege": "Siege",
  "transition.unique_unit": "Unique unit", "transition.boom": "Boom",
  "plan.early_aggression": "Early aggression", "plan.boom": "Boom",
  "plan.all_in": "All-in", "plan.tech_switch": "Tech switch",
};
const statuses = { classified: "Classified", mixed: "Mixed", ambiguous: "Ambiguous",
  insufficient_signals: "Insufficient signals", unsupported: "Unsupported" };
export const strategyLabelMessage = (id: string, unit?: string) =>
  id === "transition.unique_unit" && unit ? unit : lookup(labels, id, "Unknown strategy label");
export const strategyStatusMessage = (id: string) => lookup(statuses, id, "Unknown strategy status");

export function strategyMessage(read: Read | undefined, unitName?: MessageContext["unitName"]) {
  const names = read?.labels.map((label) =>
    strategyLabelMessage(label.id, label.unit_id === undefined ? undefined : unitName?.(label.unit_id))).join(" + ");
  const state = strategyStatusMessage(read?.status ?? "");
  return `Experimental · ${read?.status === "classified" && names ? names : [state, names].filter(Boolean).join(" · ")}`;
}

const lineNames: Record<string, string> = {
  archer: "Archers", knight: "Knights", scout: "Scouts", skirmisher: "Skirms", spear: "Spears",
  militia: "Militia line", camel: "Camels", cavalry_archer: "Cavalry Archers", eagle: "Eagles",
  elephant: "Elephants", monk: "Monks", siege: "Siege", tower: "Towers",
};
const upgradeNames: Record<number, string> = { 199: "Fletching", 435: "Bloodlines" };
const text = (value: unknown, fallback: string) => typeof value === "string" && value ? value : fallback;
const count = (value: unknown) => typeof value === "number" ? formatNumber(value) : "—";
const time = (value: unknown) => typeof value === "number" ? formatTime(value) : "—";
const percent = (value: unknown) => typeof value === "number" ? formatNumber(100 * value) + "%" : "—";
const line = (value: unknown) => lookup(lineNames, text(value, ""), "the recorded unit line");
function tech(value: unknown, context: MessageContext) {
  return typeof value === "number" ? context.techName?.(value) ?? upgradeNames[value] ?? "the upgrade" : "the upgrade";
}

export function habitMessage(id: string, params: Params = {}, context: MessageContext = {}) {
  if (id === "keep_tc_queue") return "Practise keeping your Town Center queue active through the age-up.";
  if (id === "match_upgrade_with_line") return `Review where ${tech(params.tech_id, context)} fits into your ${line(params.line)} plan.`;
  return "Review the orders behind this finding.";
}

type Render = (params: Params, names: string[], context: MessageContext, finding: Finding) => string;
const messages: Record<string, Render> = {
  "finding.strategy_read": (p, [name], context) =>
    `${name} · Opening: ${strategyMessage(p.opening as Read, context.unitName)}. Transition: ${strategyMessage(p.transition as Read, context.unitName)}. Plan: ${strategyMessage(p.plan as Read, context.unitName)}.`,
  "finding.age_timing": (p, [name]) => {
    const age = text(p.age, "the next age");
    const events = [typeof p.click_s === "number" && `clicked ${age} at ${time(p.click_s)}`,
      typeof p.arrival_s === "number" && `reached ${age} at ${time(p.arrival_s)}`].filter(Boolean);
    return events.length ? `${name} ${events.join(" and ")}.` : "Age timing unavailable.";
  },
  "finding.age_click_gap": (p, [first, second]) => {
    const [a, b] = Array.isArray(p.click_s) ? p.click_s : [];
    const age = text(p.age, "the next age");
    if (typeof a !== "number" || typeof b !== "number") return `${age} click difference unavailable.`;
    return second === "You"
      ? `You clicked ${age} ${formatDifference(b - a, "time")} than your opponent (${time(b)} vs ${time(a)}) with the same opening family.`
      : `${first} clicked ${age} ${formatDifference(a - b, "time")} than ${second === "Opponent" ? "your opponent" : second} (${time(a)} vs ${time(b)}) with the same opening family.`;
  },
  "finding.feudal_military_investment_gap": (p, [first, second]) => {
    const [a, b] = Array.isArray(p.military_amount) ? p.military_amount : [];
    const [sa, sb] = Array.isArray(p.military_share) ? p.military_share : [];
    const share = typeof sa === "number" && typeof sb === "number"
      ? ` (${percent(sa)} and ${percent(sb)} of their respective totals)` : "";
    return `Nominal Feudal military investment was ${count(a)} for ${first} and ${count(b)} for ${second}${share}.`;
  },
  "finding.line_upgrade_not_ordered": (p, [name], context) =>
    `For ${name}, no ${tech(p.tech_id, context)} order was recorded alongside ${count(p.line_units)} ${line(p.line)} ordered in ${text(p.age, "this age")} (worth reviewing).`,
  "finding.counter_check": (p, [first, second], context, finding) => {
    const ordered = typeof p.ordered_root_id === "number" ? context.unitName?.(p.ordered_root_id) : undefined;
    return `${first} ordered ${ordered ?? line(p.ordered_line)}${finding.t_s == null ? "" : " at " + time(finding.t_s)} during ${second}’s ${line(p.opposing_line)} window in ${text(p.age, "this age")}.`;
  },
  "finding.villager_production_gap": (p, [name, rival]) => {
    const gap = typeof p.gap_s === "number"
      ? ` (${formatNumber(Math.abs(p.gap_s))} TC-seconds ${p.gap_s < 0 ? "less" : "more"} than ${rival === "Opponent" ? "your opponent" : rival})` : "";
    return `Estimated Idle TC for ${name} in ${text(p.age, "this age")} was ${count(p.idle_tc_s)} TC-seconds${gap}.`;
  },
  "finding.investment_overview": (p, [first, second]) => {
    const [a, b] = Array.isArray(p.amount) ? p.amount : [];
    const resource = text(p.resource, "resource");
    return `${resource[0].toUpperCase() + resource.slice(1)} had the largest nominal investment gap. ${first}: ${count(a)}. ${second}: ${count(b)}.`;
  },
  "recommendation.review_window": (p) => {
    const subject = lookup({
      "finding.age_click_gap": "your age-up orders",
      "finding.feudal_military_investment_gap": "your Feudal military orders",
      "finding.villager_production_gap": "your Town Center queue",
    }, text(p.finding_id, ""), "your recorded orders");
    const window = typeof p.t_start === "number" && typeof p.t_end === "number" ? ` from ${time(p.t_start)} to ${time(p.t_end)}` : "";
    return `Review ${subject}${window}.`;
  },
  "recommendation.practice_habit": (p, _names, context) => habitMessage(text(p.habit, ""), p, context),
};

export function findingMessage(finding: Finding, context: MessageContext = {}) {
  const names = finding.players.map((id) => context.playerName?.(id) ?? `Player ${id}`);
  const render = Object.hasOwn(messages, finding.id) ? messages[finding.id] : undefined;
  return render?.(finding.params, names, context, finding) ?? "Details are unavailable for this finding.";
}
