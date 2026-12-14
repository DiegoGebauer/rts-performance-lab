import type { components } from "../api-types";

type Read = components["schemas"]["StrategyRead"];
type Finding = components["schemas"]["ReviewFinding"];
type ReviewState = components["schemas"]["Review"]["state"];
type IdentityState = components["schemas"]["Identity"]["state"];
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
export function possessive(name: string, capital = false) {
  if (name === "You") return capital ? "Your" : "your";
  return `${name}’s`;
}

export function formatDifference(value: number, kind: "count" | "time" | "duration" = "count") {
  if (value === 0) return "Equal";
  if (kind === "time") return `${formatTime(value)} ${value < 0 ? "earlier" : "later"}`;
  if (kind === "duration") return `${formatTime(value)} ${value < 0 ? "less" : "more"}`;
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
  idle_tc_not_comparable: "Some Idle TC estimates lack the context needed for a comparison.",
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
  "opening.drush": "Militia ordered in Dark Age", "opening.fast_castle": "Fast Castle",
  "opening.drush_fc": "Militia ordered in Dark Age + Fast Castle",
  "opening.maa": "Men-at-Arms", "opening.militia_line": "Militia line", "opening.archers": "Archers",
  "opening.scouts": "Scouts", "opening.skirms_spears": "Skirms + Spears", "opening.trush": "Tower rush",
  "opening.champi": "Champi", "opening.eagles": "Eagles", "opening.other_military": "Other military orders",
  "transition.knights": "Knights", "transition.crossbows": "Crossbows", "transition.camels": "Camels",
  "transition.cavalry_archers": "Cavalry Archers", "transition.eagles": "Eagles",
  "transition.champi": "Champi",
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

export const en = {
  review: "Match Review", economy: "Economy", military: "Military", strategy: "Strategy",
  performance: "Performance", data: "Data & Methodology", upload: "Upload replay", settings: "Settings",
  tabs: "Match sections", siteLinks: "Site links", you: "You", opponent: "Opponent",
  change: "Change", close: "Close", victory: "Victory", defeat: "Defeat", unknownResult: "Result unknown",
  unknownCiv: "Civilization unknown", unknownMap: "Map unknown", unknownMode: "Mode unknown",
  unknownDuration: "Duration unknown", unknownEnding: "Ending unknown", rankedDuel: "1v1 ranked",
  rankedTeam: "Ranked team game", gameEnd: "Game end", participants: "Participants",
  compare: "Compare participants", first: "First participant", second: "Second participant",
  unknownIdentity: "Choose your participant", confirmIdentity: "Yes, that’s me", editIdentity: "That’s someone else",
  clearIdentity: "Clear selection", updateError: "The local API could not update your selection. Try again.",
  footer: "Independent project. No affiliation with Microsoft, World’s Edge or CaptureAge.",
  description: "Local review of completed Age of Empires II matches.",
  complete: "Complete match", awaiting_end: "Recording incomplete", end_unverified: "Ending unverified",
  unvalidated: "Unvalidated game version", quality: "Recording quality",
  stoodOut: "What stood out", practise: "Practise next", strategyRead: "Strategy read",
  experimental: "Experimental", opening: "Opening", transition: "Transition", plan: "Plan",
  keyMoments: "Key moments", glance: "At a glance", metric: "Metric",
  noReview: "There are too few signals for a match review.", noFindings: "No headline findings for this match.",
  villagers: "Villagers ordered", idle: "Idle TC estimated", nominal: "Nominal investment",
  ageArrival: "Age reached", ageClick: "Age clicked", firstLine: "First order of a unit line",
  momentsByPlayer: "Key moments by participant", resigned: "Resigned",
  invested: "Resources invested", baseCosts: "Estimated base cost of recorded orders.",
  resource: "Resource", allResources: "All resources", food: "Food", wood: "Wood", gold: "Gold", stone: "Stone",
  overTime: "Over time", categories: "Where it went", market: "Market orders",
  coverage: "Coverage and sensitivity", investmentMethod: "How this is calculated",
  econOrders: "Economic and construction orders", houses: "Houses ordered", townCenters: "Town Centers ordered",
  allParticipants: "All participants", perAge: "Investment by age", resourceBreakdown: "Resources by category",
  amountSensitivity: "Alternative quantities and exclusions", resourceSamples: "Chart values",
  orderSamples: "Recorded order totals", orders: "Orders", byBuilding: "Per building scenario",
  bought: "Buy orders", sold: "Sell orders", total: "Total", participant: "Participant", age: "Age",
  time: "Time", empty: "No values available.", catalogMissing: "No catalog is available for this game build.",
  investUnavailable: "Nominal investment is unavailable for this replay.",
  investPartial: "Partial coverage", valuedSubtotal: "Values cover the orders with known costs.",
  knownSubtotal: "Known subtotal",
  raw: "Raw orders", deduplicated: "Orders after duplicate removal", repeatedTech: "Repeated technologies",
  repeatedBuilding: "Repeated buildings", multiBuilding: "Orders sent to multiple buildings",
  valued: "Valued orders", excluded: "Exclusions", unknownIds: "Unknown identifiers",
  amountTotal: "Total quantity scenario", rawScenario: "Raw order scenario",
  modifiers: "Modifiers applied", no: "No", yes: "Yes", status: "Status", window: "Window",
  units: "Units ordered", unit: "Unit", firstUnit: "First order of each unit type", armyLimit: "Orders, not units alive.",
  timings: "Timings", milestone: "Milestone", upgrades: "Military upgrades", militaryInvestment: "Military investment",
  otherUpgrades: "Other upgrades", upgradeOrdered: "Upgrade ordered", noUpgradeOrdered: "No upgrade ordered",
  noLineUnitOrders: "No unit orders recorded",
  progressionNote: "Times mark research orders. Research outcomes are unknown, and orders may have been canceled or rejected. Only upgrades listed in the catalog for the civilization are shown.",
  militarySeries: "Cumulative military orders", counters: "Counters and availability", notOrdered: "not ordered",
  firstMilitary: "First military order", firstCastle: "First military order in Castle Age",
  castleReached: "Castle Age arrival", feudalReached: "Feudal Age arrival", imperialClick: "Imperial Age click",
  requirements: "Requirements", firstOrder: "First order", otherTech: "Other technologies",
  whyRead: "Why this read", supporting: "Supporting signals", opposing: "Signals against",
  signal: "Signal", value: "Value", threshold: "Threshold", rule: "Rule", option: "Option",
  strategyMethod: "See Data & Methodology for the strategy model and its limits.",
  buildOrder: "Build order", buildIntro: "Recorded construction, research and production orders.",
  groupedVillagers: "Group villager orders", groupedHouses: "Group house orders", showFarms: "Show farms and walls",
  orderType: "Order type", allAges: "All ages", allTypes: "All types", loadingOrders: "Loading orders",
  noBuild: "No orders available for this selection.", loadMore: "Load more", retry: "Try again",
  buildError: "Could not load this page of orders.", firstLineOrder: "First line order", ageUpOrder: "Age-up order",
  buildMethod: "Filters apply to loaded rows. Grouping combines successive orders of the same kind within 60 seconds. Quantities may include a per-building alternative.",
  villagerProduction: "Villager orders", activity: "Activity", commandsMinute: "Commands per minute",
  idleTcTime: "TC-time (TC-seconds)",
  notEapm: "Not eAPM", commandsPerMinUnit: "commands/min",
  whereImprove: "Where to improve", tcDetail: "Town Center detail", tcSeconds: "TC-seconds",
  idleSensitivity: "Idle TC sensitivity", notComparable: "Idle TC estimates in this selection have different coverage or assumptions.",
  actionCounts: "Command totals by action", average: "Average commands per minute", villagersTen: "Villagers ordered by 10:00",
  villagerSeries: "Cumulative villager orders", houseSeries: "Cumulative house orders",
  provenance: "Versions and provenance", matchContext: "Match context", compatibility: "Completeness and compatibility",
  limits: "Replay and analysis limits", methodology: "Metric methodology", timeline: "Full event timeline",
  evidenceLegend: "Reading the evidence", fullAges: "Age-up reconstruction", api: "API", contract: "Contract",
  engine: "Engine", parser: "Parser", headerParser: "Header parser", refdata: "Reference data",
  schema: "Result schema", build: "Game build", save: "Save version", header: "Header version",
  s1Algorithm: "Strategy algorithm", s1Rules: "Strategy rules", coachAlgorithm: "Coach algorithm",
  coachRules: "Coach rules", catalog: "Game catalog", messages: "Message catalog", investmentAlgorithm: "Investment algorithm",
  classification: "Investment classification", rating: "Rating", resultSource: "Result source", resultConfidence: "Result reliability",
  suppressed: "Restricted fields", observedEnd: "Postgame duration agrees with the recorded body.",
  noPostgame: "The replay has no confirmed postgame.", unverifiedPostgame: "The postgame does not confirm the recorded duration.",
  inferResign: "Inferred from a resignation in a confirmed duel.", inferDuel: "A confirmed duel is required to infer the result.",
  inferComplete: "The ending must be confirmed to infer the result.",
  inferWinner: "A single resignation and an inferred winner are required.",
  medium: "Medium", queueWait: "Queue wait (s)", effectiveStart: "Effective start",
  arrival: "Arrival", click: "Click", speed: "Implied speed", baseline: "Baseline",
  comparable: "Comparable", alternative: "Alternative", idleInner: "Idle between orders", idleTail: "Idle after last order",
  multiTarget: "Multi-target commands", unknownTc: "Orders with unknown duration", queueCorrection: "Queue correction",
  staleIdle: "This estimate uses an earlier Idle TC algorithm.", unknownOrder: "Unidentified order",
  idleAlgorithm: "Idle TC algorithm", idleIssues: "Idle TC comparability", negativeWait: "Negative waits",
  negativeWaitNote: "One or more arrivals are earlier than the nominal age-up duration.",
  missingRating: "The postgame has no rating for this participant.",
  partialDuration: "The duration may be partial.", unreadablePostgame: "The postgame could not be read.",
  unvaluedBuild: "The save version is unvalidated for catalog-based analysis.",
  timelineText: "Events as text", timelineKeys: "Match timeline in minutes. Use the arrow keys to move between events.",
  minutes: "min", noAgeArrivals: "No age arrivals were detected.",
  noTimelineEvents: "No events available for this selection.",
  eventTypes: "Event types", startDark: "Start in Dark Age", house: "House",
  timelineMethod: "Age arrivals are observed. The Dark Age starting marker is reconstructed.",
  orderMethod: "The replay records commands. A command can be rejected, canceled or blocked.",
  investMethod: "Nominal investment sums base costs at order time. The model excludes civilization bonuses and measures neither gathered resources nor effective spending.",
  idleMethod: "Idle TC estimates nominal queue time without cancellations, rejected commands or civilization bonuses. One TC-second is one second of idle time for one Town Center.",
  ageMethod: "Effective start, queue wait and implied speed use nominal age-up durations. A negative wait flags a mismatch with those durations.",
  activityMethod: "Activity counts recorded commands in complete minutes. Effective APM requires additional information.",
  sensitivityMethod: "The alternative varies the nominal duration of batch orders using exponent 0.8.",
  observedDetail: "Recorded in the replay.", reconstructedDetail: "Derived from recorded commands.",
  estimatedDetail: "Depends on model assumptions.", unknownDetail: "Unavailable in this analysis.",
} as const;

export const messageCatalogVersion = "1";
export const ageMessages = { "Dark Age": "Dark Age", "Feudal Age": "Feudal Age",
  "Castle Age": "Castle Age", "Imperial Age": "Imperial Age", undetermined: "Undetermined" } as const;
export const eventMessages = { age: "Age-up", build: "Construction", research: "Research",
  train: "Production orders", market: "Market", other: "Other" } as const;
export const categoryMessages = { economic_unit: "Economic units", military_unit: "Military units",
  support_unit: "Support units", unclassified_unit: "Unclassified units", building: "Buildings",
  technology: "Technologies", age_up: "Age-ups" } as const;
export const keyUpgradeNames = ["Fletching", "Bloodlines", "Crossbowman", "Bodkin Arrow", "Ballistics",
  "Men-at-Arms", "Light Cavalry", "Elite Skirmisher", "Pikeman", "Bracer", "Cavalier"] as const;

export const playerMessage = (id: number) => `Player ${id}`;
export const winnerMessage = (name: string) => `${name} won`;
export const resignedMessage = (names: string) => `${names} resigned`;
export const recorderMessage = (name: string) => `This replay was recorded from ${possessive(name)} perspective.`;
export const identifyMessage = (name: string) => `I’m ${name}`;
export const versusMessage = (a: string, b: string) => `${a} vs ${b}`;
export const orderCountMessage = (loaded: number, total: number) => `${loaded} of ${total} orders`;
export const militaryLineMessage = (name: string | null, id: number) => name ? `${name} line` : unknownName("unit", id);
export const orderedUpgradeMessage = (name: string) => `${name} ordered`;
export const orderSegmentMessage = (techName: string | null, id: number | null) => id === null
  ? "Ordered before the first upgrade order" : `Ordered after the ${techName ? eventNameMessage(techName) : unknownName("technology", id)} order`;
export const orderSegmentTime = (start: number, end: number | null) => end === null
  ? `From ${formatTime(start)}` : `${formatTime(start)}–${formatTime(end)}`;
export const orderSegmentLimit = "These counts group unit orders by when they were issued relative to upgrade orders. The unit variant produced is unknown.";
export const unorderedUpgradesMessage = (names: string[]) => `Not ordered: ${names.join(", ")}`;
export const upgradeOrderCountMessage = (count: number) => `${formatNumber(count)} orders`;
const progressionReasons: Record<NonNullable<components["schemas"]["Progression"]["reason"]> | "unknown_civ", string> = {
  incomplete: "The recording is incomplete.",
  header_unvalidated: "The recording header is unvalidated.",
  no_orders: "No order detail is available for this match.",
  no_build: "The game build is unknown.",
  unsupported_build: "The game build has no supported catalog.",
  not_imported: "The catalog for this game build is missing.",
  invalid: "The catalog lacks usable line data.",
  unknown_civ: "The participant’s civilization is unknown to the catalog.",
};
export function progressionUnavailableMessage(reason: keyof typeof progressionReasons | null) {
  return reason ? `Line progression unavailable. ${progressionReasons[reason]}` : "Line progression unavailable.";
}
export const availabilityMessage = (unit: number, tech: number | null, unitLabel: string, techLabel?: string) =>
  `${unitLabel} · ${tech === null ? "No upgrade required" : `Requires ${techLabel ?? "an upgrade"}`}`;
const counterNames: Record<string, string> = {
  skirmisher: "Skirmishers", mangonel: "Mangonels", cavalry: "Cavalry", spear: "Spearmen",
  camel: "Camels", pikeman: "Pikemen", monk: "Monks", archer: "Archers",
  upgraded_militia: "Upgraded militia", light_cavalry: "Light cavalry",
};
export const counterNameMessage = (id: unknown) => typeof id === "string"
  ? lookup(counterNames, id, "Unknown counter option") : "Unknown counter option";
const signals: Record<string, string> = {
  opening_champi: "Champi orders in the opening", opening_eagle: "Eagle orders in the opening",
  opening_other_military: "Other military orders in the opening", castle_champi: "Champi orders in Castle Age",
};
export const signalMessage = (signal: string) => lookup(labels, signal, lookup(signals, signal, signal.replaceAll("_", " ")));
export const unitLineMessage = (name: string, grouped: boolean) => grouped ? `${name} line` : name;
export const ageEventMessage = (age: string, kind: "click" | "arrival") => `${age} ${kind === "click" ? "click" : "arrival"}`;
export const clickGapMessage = (age: string, seconds: number) => `${age} click gap · ${formatTime(seconds)}`;
export const groupedVillagersMessage = (amount: string, cumulative: string, count: number, until: string) =>
  `Villagers ordered ×${amount} (${cumulative} cumulative · ${count} ${count === 1 ? "command" : "commands"} through ${until})`;
export const groupedHousesMessage = (count: number, until: string) => `Houses ×${count} through ${until}`;
export const alternateAmount = (total: number, alternate: number) => `${total} or ${alternate}`;
const eventNames: Record<string, string> = {
  "Rendición": en.resigned, "Compra en el mercado": "Market buy", "Venta en el mercado": "Market sell",
  "Borrado": "Deletion", "Campana": "Town Bell",
};
type NameKind = "unit" | "technology" | "building";
export const unknownName = (kind: NameKind, id: number | string | null) =>
  `Unknown ${kind}${id === null ? "" : ` (ID ${id})`}`;
export const eventNameMessage = (name: string, kind?: string) => lookup(eventNames, name, name
  .replace(/\b(unit|tech)_(\d+|None)\b/g, (_, prefix: string, id: string) =>
    unknownName(prefix === "tech" ? "technology" : kind === "build" ? "building" : "unit", id === "None" ? null : id))
  .replace(/^Llegada a (?:Oscura|Feudal|Castillos|Imperial)$/, en.ageArrival)
  .replace(/ \(acum\. (\d+)\)$/, " ($1 cumulative)").replace(/\b o (?=\d)/g, " or "));
export const limitCodes: Record<string, string> = {
  housed: "Population blocks are outside this analysis.",
  resources: "Resource stocks are outside this analysis.",
  population: "Actual population is outside this analysis.",
  army_alive: "Army state is outside this analysis.",
  damage: "Damage is outside this analysis.",
  combat: "Damage, casualties and army state are outside this analysis.",
  casualties: "Casualties are outside this analysis.",
  orders: limits.orders_not_execution,
  idle_tc: en.idleMethod,
};
export const idleIssueMessage = (issue: string) => lookup({
  "faltan datos para comprobar las órdenes de TC de todos los participantes": "Some participants lack Town Center order details.",
  "hay órdenes dirigidas a varios TC": "Some orders target several Town Centers.",
  "hay órdenes de TC de duración desconocida": "Some Town Center orders have unknown duration.",
  "falta el número de TC de algún participante": "A participant’s Town Center count is unavailable.",
  "los participantes tienen distinto número de TC": "Participants have different numbers of Town Centers.",
}, issue, en.notComparable);
export const earlierLaterMessage = (seconds: number, earlier: boolean) =>
  seconds === 0 ? "At the same time" : `${formatNumber(seconds)} s ${earlier ? "earlier" : "later"}`;

export function practiceEmptyMessage(state: ReviewState, identity: IdentityState) {
  if (state === "insufficient") return "Not enough recorded data to evaluate practice items.";
  if (identity !== "manual" && identity !== "profile") return "Confirm which participant you are to get practice items.";
  if (state === "limited") return "No practice item from the available data. Some sources were unavailable, so not every rule was evaluated.";
  return "No finding met the conditions for a practice item.";
}

export function headlineEmptyMessage(state: ReviewState) {
  if (state === "insufficient") return en.noReview;
  if (state === "limited") return "No headline findings from the available data. Not every rule was evaluated.";
  return en.noFindings;
}

export function levelMessage(read: Read | undefined, truncated = false) {
  if (!read) return evidence.unknown;
  if (read.status === "insufficient_signals" && truncated) {
    return "Insufficient signals · recording ended before the window closed";
  }
  const names = read.labels.map((item) => strategyLabelMessage(item.id, item.unit_name ??
    (item.unit_id === undefined ? undefined : unknownName("unit", item.unit_id)))).join(" + ");
  const state = strategyStatusMessage(read.status);
  return read.status === "classified" && names ? names : [state, names].filter(Boolean).join(" · ");
}

export function strategyMessage(read: Read | undefined, unitName?: MessageContext["unitName"]) {
  const names = read?.labels.map((label) =>
    strategyLabelMessage(label.id, label.unit_name ?? (label.unit_id === undefined ? undefined
      : unitName?.(label.unit_id) ?? unknownName("unit", label.unit_id)))).join(" + ");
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
export function tech(value: unknown, context: MessageContext = {}) {
  return typeof value === "number" ? context.techName?.(value) ?? upgradeNames[value] ?? unknownName("technology", value) : "the upgrade";
}

export function habitMessage(id: string, params: Params = {}, context: MessageContext = {}) {
  if (id === "keep_tc_queue") return "Practise keeping your Town Center queue active through the age-up.";
  if (id === "match_upgrade_with_line") return `Review where ${text(params.tech_name, tech(params.tech_id, context))} fits into your ${line(params.line)} plan.`;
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
    `For ${name}, no ${text(p.tech_name, tech(p.tech_id, context))} order was recorded alongside ${count(p.line_units)} ${line(p.line)} ordered in ${text(p.age, "this age")} (worth reviewing).`,
  "finding.counter_check": (p, [first, second], context, finding) => {
    const ordered = typeof p.ordered_root_name === "string" ? p.ordered_root_name
      : typeof p.ordered_root_id === "number" ? context.unitName?.(p.ordered_root_id) : undefined;
    const rival = second === "You" ? "your" : `${second}’s`;
    const ages = Array.isArray(p.ages) ? p.ages.filter((age): age is string => typeof age === "string" && !!age) : [];
    const when = finding.t_s == null ? "" : ` at ${time(finding.t_s)}`;
    if (ages.length > 1) {
      const ageList = new Intl.ListFormat("en").format(ages);
      return `${first} ordered ${ordered ?? line(p.ordered_line)} during ${rival} ${line(p.opposing_line)} windows in ${ageList}${when ? ` (first${when})` : ""}.`;
    }
    return `${first} ordered ${ordered ?? line(p.ordered_line)}${when} during ${rival} ${line(p.opposing_line)} window in ${ages[0] ?? text(p.age, "this age")}.`;
  },
  "finding.villager_production_gap": (p, [name, rival]) => {
    const unit = p.per_tc === true ? "seconds per Town Center" : "TC-seconds";
    const gap = typeof p.gap_s === "number"
      ? ` (${formatNumber(Math.abs(p.gap_s))} ${unit} ${p.gap_s < 0 ? "less" : "more"} than ${rival === "Opponent" ? "your opponent" : rival})` : "";
    return `Estimated Idle TC for ${name} in ${text(p.age, "this age")} was ${count(p.idle_tc_s)} ${unit}${gap}.`;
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

export const mapText = {
  title: "Match map",
  subtitle: "Recorded orders and initial positions. The map does not show unit positions.",
  engines: "Map engines",
  spatial: "Spatial map",
  tactical: "Tactical destinations",
  bothEngines: "Map layers",
  experimental: "Experimental",
  experimentalNote: "These experimental capabilities have not been verified for this build.",
  unavailable: "Unavailable for this match",
  failed: "Not available for this match",
  gated: "This layer is unavailable for this build or match.",
  requestFailed: "The local API could not load this response.",
  retry: "Retry",
  retrying: "Retrying",
  reupload: "Upload the recording again",
  limitations: "Limitations",
  layers: "Layers",
  orientation: "Orientation",
  isometric: "Isometric",
  topDown: "Top-down",
  categories: "Construction categories",
  category: { town_center: "Ordered Town Centers", economic: "Economic", military: "Military",
    fortification: "Fortifications", wall: "Walls", gate: "Gates", farm: "Farms", house: "Houses",
    other: "Other", unknown: "Unknown" },
  density: "Order density",
  showDensity: "Show order density",
  cellSize: "Cell size",
  densityTiles: (size: number) => `${size} × ${size} tiles`,
  densityNote: "Brighter cells have more ordered destinations. Split cells show orders from multiple players. Turn off the Ordered destinations layer to see density alone.",
  players: "Players",
  actions: "Destination actions",
  legend: "Map legend",
  time: "Match time",
  timeNote: "Time filters construction and fortification orders up to the selected instant and destinations within the selected window.",
  window: "Destination window",
  minute: "Last 1 min",
  fiveMinutes: "Last 5 min",
  soFar: "So far",
  zoomIn: "Zoom in",
  zoomOut: "Zoom out",
  zoomReset: "Reset zoom",
  canvasHelp: "Focus the map to use +, −, 0 and the arrow keys. Hold Ctrl or Command and scroll to zoom. Drag to pan when zoomed in. Press Escape to clear selection.",
  initial: "Initial position",
  water: "Probable water",
  waterNote: "Estimated from terrain under initial fish.",
  selection: "Selected map element",
  clear: "Clear selection",
  nameSource: "Name source",
  source: { catalog: "Game catalog", objects: "Catalog object data", refdata: "Reference data", unknown: "Unknown" },
  orders: "Visible orders",
  noOrders: "No orders with a recorded location are visible.",
  range: "Nominal range",
  rangeUnit: "tiles",
  minimumRange: "Nominal minimum range",
  sequence: "Sequence",
  tile: "Tile",
  end: "End tile",
  version: "Engine version",
  configuration: "Configuration",
  noCatalog: "Unavailable", noCatalogByDesign: "Not used by design",
  status: "Status",
  layer: {
    "map.terrain": "Terrain",
    "map.town_centers": "Starting Town Centers",
    "map.constructions": "Construction orders",
    "map.fortifications": "Fortification orders",
    "map.initial_resources": "Initial resources",
    "tactical.destinations": "Ordered destinations",
  },
  layerNote: {
    "map.terrain": "Colors separate terrain types. Shading represents elevation.",
    "map.town_centers": "Reconstructed starting positions.",
    "map.constructions": "Ordered buildings use category symbols. Palisade walls use a thin dashed stroke and other walls use a heavier stroke. Lines trace ordered endpoints.",
    "map.fortifications": "Fortification orders. Dashed rings show nominal catalog range. Effective range is unknown.",
    "map.initial_resources": "Starting positions. Resource depletion is not recorded.",
    "tactical.destinations": "The recorded destination of each order.",
  },
  action: { MOVE: "Move", ORDER: "Order", PATROL: "Patrol", DE_ATTACK_MOVE: "Attack move", ATTACK_GROUND: "Attack ground" },
  resource: { gold: "Gold", stone: "Stone", berries: "Berries", wood: "Wood", herdable: "Herdable",
    huntable: "Huntable", fish: "Fish", relic: "Relic (initial position)" },
  food: "Food",
  townCenter: "Starting Town Center",
  construction: "Construction order",
  fortification: "Fortification order",
  destination: "Ordered destination",
  state: { enabled: "Enabled", experimental: "Experimental", gated: "Unavailable" },
  result: { ok: "Available", not_computed: "Not computed", unsupported: "Unsupported", failed: "Failed", gated: "Unavailable" },
  zoom: (value: number) => `×${value}`,
  building: (id: number | null) => unknownName("building", id),
  ordered: (name: string) => `Ordered ${name}`,
  orderedBy: (name: string) => `Ordered by ${name}`,
  accordingTo: (ms: number) => `According to the order at ${formatTime(ms / 1000)}`,
  atTile: (x: number, y: number) => `${formatNumber(x)}, ${formatNumber(y)}`,
  unlocated: (total: number) => total === 1 ? "1 order has no recorded location." : `${total} orders have no recorded location.`,
  orderCount: (shown: number, total: number) => `Showing ${shown} of ${total} visible orders`,
};

const mapReasons = {
  catalog_changed: "The game catalog has changed since these layers were computed.",
  reupload_required: "These layers have not been computed for this match.",
  engines_disabled: "The map engines are disabled in the local API.",
  incomplete_match: "The recording does not contain a confirmed match ending.",
  not_duel: "This analysis requires a confirmed duel.",
  base_unknown: "The starting base could not be identified.",
  command_stream_unavailable: "The recording’s command stream is unavailable.",
  map_unavailable: "The recording’s map data is unavailable.",
  engine_timeout: "The engine exceeded its time limit.",
  engine_memory: "The engine exceeded its memory limit.",
  engine_output: "The engine did not return usable data.",
  engine_error: "The engine encountered an error.",
} satisfies Record<NonNullable<components["schemas"]["MapResponse"]["reason"]>, string>;

const mapLimits = {
  catalog_unavailable: "A compatible catalog is unavailable.",
  effective_range_unknown: "Effective range is unknown.",
  initial_resources_only: "Resources are shown at the start of the recording.",
  terrain_unavailable: "Terrain data is unavailable.",
  town_centers_unavailable: "Starting Town Center locations are unavailable.",
  constructions_unavailable: "Construction order locations are unavailable.",
  ordered_destinations_only: "Destinations come from recorded orders.",
  entity_labels_reconstructed: "Entity labels are reconstructed.",
  heuristic_association: "Some associations are estimated from the recording.",
  initial_objects_unavailable: "Initial objects are unavailable.",
  initial_objects_unverified_save: "Initial objects are unverified for this recording format.",
  queue_commands_unavailable: "Queue commands are unavailable.",
  queue_action_count_mismatch: "Queue action counts differ.",
  queue_layout_mismatch: "The queue command format differs.",
  production_modifiers_verified_on_other_build: "Production modifiers were verified on a different build.",
  retrospective_bounds: "Bounds are calculated after the match.",
} satisfies Record<components["schemas"]["MapResponse"]["limitations"][number], string>;

export const mapReasonMessage = (code: string | null) =>
  lookup(mapReasons, code ?? "", "The reason is unknown.");
// Tactical se calcula siempre sin catálogo: para él no es una carencia.
const tacticalLimits = {
  ...mapLimits,
  catalog_unavailable: "Tactical destinations run without a game catalog by design.",
};
export const mapLimitationMessage = (code: string, engine: "spatial" | "tactical" = "spatial") =>
  lookup(engine === "tactical" ? tacticalLimits : mapLimits, code, "The engine reports an additional limitation.");
