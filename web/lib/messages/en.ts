import type { components } from "../api-types";

const performancePercentFormat = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });

export const performancePercent = (rate: number | null) => rate === null ? "—" : performancePercentFormat.format(rate);
export const performanceMode = (mode: string) => lookup({
  all: "All modes", unknown: "Unknown mode", ranked_1v1: "Ranked 1v1", ranked_team: "Ranked team",
}, mode, "Unknown mode");
export const performanceValue = (value: string, allLabel: string) =>
  value === "all" ? allLabel : value === "unknown" ? "Unknown" : value;

const performanceStrengths = {
  "finding.age_click_gap": "Clicking up ahead of your opponent",
  "finding.age_followthrough": "Following an age-up with a unit, upgrade or Town Center",
  "finding.age_window": "Using the window after advancing",
  "finding.counter_check": "Answering the opposing unit line",
  "finding.line_upgrade_on_time": "Upgrading your unit line on time",
  "finding.villager_production_steady": "Keeping the Town Center busy",
};

export const performanceHabit = (id: string, verdict: string) => verdict === "strength"
  ? lookup(performanceStrengths, id, "Strength seen in your orders")
  : lookup({
  "finding.age_followthrough": "Plan a unit, upgrade or Town Center before clicking up",
  "finding.age_window": "Use the window after advancing to the next age",
  "finding.age_click_gap": "Review the timing of your age-up order",
  "finding.feudal_military_investment_gap": "Review when you commit to Feudal military",
  "finding.line_upgrade_not_ordered": "Match your upgrades to the unit line you order",
  "finding.line_upgrade_late": "Order the upgrade while adding units from that line",
  "finding.coherence_opening": "Military opening follow-up",
  "finding.coherence_transition": "Castle Age follow-up",
  "finding.coherence_economy": "Economic orders after the transition",
  "finding.coherence_pivot": "Opening and Castle Age paths",
  "finding.counter_upgrade_late": "Counter upgrade timing",
  "finding.counter_option": "Prepare a counter to the opposing unit line",
  "finding.counter_late": "Review when you ordered an option against the opposing unit line",
  "finding.early_military_gap": "Scout early and decide when to prepare a defence",
  "finding.villager_production_gap": "Queue Villagers before giving army orders",
  "finding.civ_edge_unused": "Review opportunities to use your civilization bonus",
  "finding.upgrade_denied": "Check upgrade availability before committing to a unit line",
}, id, "Review the orders behind this training opportunity");

type LongitudinalReport = components["schemas"]["PerformanceReport"];

export const performanceMessages = {
  nav: "Performance",
  title: "Player Performance",
  loading: "Loading performance…",
  error: "Performance could not be loaded.",
  retry: "Retry",
  player: "Player",
  playerOption: (key: string) => `Player ${Number(key.slice(1))}`,
  noPlayer: "No identified players",
  mode: "Mode",
  build: "Build",
  map: "Map",
  allBuilds: "All builds",
  allMaps: "All maps",
  winRate: "Win rate",
  wilson: "95% Wilson interval",
  intervalColumn: "95% range",
  stacked: (n: number) => `${n} civs`,
  showAllCivs: (hidden: number, minimum: number) => `Show ${hidden} more civilizations with fewer than ${minimum} games`,
  exploratoryNote: "Exploratory differences come from few games and can easily be chance.",
  games: "Games",
  results: "Results",
  record: (stat: LongitudinalReport["overall"]) => `${stat.wins} W / ${stat.losses} L / ${stat.unknown} unknown`,
  interval: (stat: LongitudinalReport["overall"]) =>
    stat.low === null || stat.high === null ? "No decided games" : `${performancePercent(stat.low)}–${performancePercent(stat.high)}`,
  coverage: (c: LongitudinalReport["coverage"]) =>
    `${c.games} of ${c.library_games} games · ${c.decided} decided · ${c.unknown_result} unknown results · ${c.reviewed} reviewed · ${c.dated} dated · ${c.rated} rated`,
  exclusions: (c: LongitudinalReport["coverage"]) =>
    `${c.unidentified} unidentified · ${c.other_players} from other players · ${c.filtered_out} outside filters · ${c.with_civ} with known civilization`,
  arrivals: (c: LongitudinalReport["coverage"]) =>
    `Opening coverage · ${c.opening_observed} observed · ${c.opening_estimated} estimated · ${c.opening_unknown} unknown`,
  warnings: {
    mixed_patches: "This view mixes builds.",
    mixed_modes: "This view mixes modes.",
    small_sample: "Small sample of decided games.",
    outdated_analyses: "Some recordings need a current analysis.",
    ratings_hidden_mixed_modes: "Rating is hidden when modes are mixed.",
  },
  empty: "No games match these filters.",
  workOn: "What to work on",
  doneWell: "Recurring strengths",
  groupTitle: { difficulty: "Below your other games", strength: "Above your other games", underused: "Worth playing more" },
  frequency: (flagged: number, evaluable: number) => `${flagged} of ${evaluable} games where this could be checked`,
  trend: (recent: string, earlier: string) => `Recent ${recent} · Earlier ${earlier}`,
  noTrend: "Recent comparison needs at least 10 dated, checkable games in each period.",
  whatCouldBeChecked: "What could be checked",
  rule: "Rule",
  checked: "Checked",
  flagged: "Flagged",
  insufficient: "Missing data",
  noOpportunity: "Situation did not occur",
  missingData: (n: number) => `${n} ${n === 1 ? "game" : "games"} could not be checked because data was missing.`,
  noChecks: "No match reviews for these filters.",
  kind: { strength: "Strength", difficulty: "Difficulty", underused: "Underused civilization" },
  confidence: { consistent: "Consistent", exploratory: "Exploratory" },
  dimension: { civ: "Civilization", opening: "Opening", map: "Map", opponent: "Opponent civilization" },
  groupSample: (stat: LongitudinalReport["overall"]) =>
    `${stat.games} games · ${stat.wins + stat.losses} decided`,
  rest: (rate: number, wins: number, losses: number) =>
    `Rest ${performancePercent(rate)} (${wins} W / ${losses} L)`,
  examined: (n: number) => `${n} groups compared. When many groups are compared, some can stand out by chance.`,
  needGames: (missing: number, minimum: number) => missing > 0
    ? `At least ${missing} more decided ${missing === 1 ? "game is" : "games are"} needed. A group and its comparison each need ${minimum}.`
    : `A group and its comparison each need at least ${minimum} decided games with known data. No pattern met the thresholds in this view.`,
  meta: "Civilization meta",
  minimum: "Min. games",
  pickRate: "Pick rate",
  lowSample: (n: number) => `Hollow markers have fewer than ${n} decided games.`,
  quadrants: ["Picked less · wins more", "Picked more · wins more",
    "Picked less · wins less", "Picked more · wins less"],
  noPoints: "No civilizations with a decided game meet this minimum.",
  civTable: "Civilization results",
  civDetails: (civ: string) => `${civ} details`,
  selectCiv: "Select a civilization for its openings, maps, rivals and builds.",
  noPatches: "Not enough patches to compare.",
  noGroupData: "No known values in this view.",
  openings: "Openings",
  maps: "Maps",
  opponents: "Rivals",
  builds: "Builds",
  modes: "Modes",
  breakdowns: "Results by opening, map, rival, build and mode",
  matrix: "Civilization × opening",
  matrixLegend: (n: number) => `Green is above the overall win rate, red is below it. Faded cells have fewer than ${n} decided games.`,
  multiOpening: "A game can have multiple opening labels, so rows can add up to more than the total.",
  matrixSample: (n: number) => `n = ${n}`,
  evolution: "Over time",
  period: "Period",
  week: "ISO week",
  month: "Month",
  rating: "Pre-game rating",
  noPeriods: "Win-rate history needs at least two periods with decided games.",
  noRatings: "Rating history needs at least two dated ratings in one mode.",
  methodology: "Openings classify recorded orders. Observed and estimated refer to Feudal Age arrival. Results are reconstructed from resignation. Win-rate differences describe this sample and cannot establish cause.",
};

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
export function formatSignedTime(seconds: number) {
  const sign = seconds > 0 ? "+" : seconds < 0 ? "−" : "";
  return `${sign}${formatTime(seconds)}`;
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
  hypothesis_window_unstable: "This reading could not be confirmed with the information available when the window closed.",
  rival_knowledge_unknown: "The replay cannot show what you knew about your opponent.",
  outcome_not_used: "This reading excludes the match outcome.",
  resources_unknown: "Available resources are unknown.",
  follow_window_incomplete: "The recorded orders do not cover the full follow-up.",
  coherence_line_unverified: "The unit line could not be verified for this civilization.",
  orders_not_execution: "The replay records orders. Their execution is outside this analysis.",
  orders_net_of_reconstructed_cancellations: "The review deducts queue entries reconstructed as cancelled or removed with their production building from unit orders.",
  civ_specific_rules_not_modelled: "Most civilization-specific bonuses are outside this model.",
  civ_effects_described_only: "Civilization bonuses come from the game description and are not verified in game.",
  civ_effects_partial: "Only part of each civilization description could be interpreted.",
  combat_advantage_not_quantified: "Combat advantages are not quantified: technology effects and the damage rule are not verified for this build.",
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
  age_arrivals_estimated: "Some age arrival messages are missing; those arrival times are estimated from the click.",
};
export const limitMessage = (id: string) => lookup(limits, id, "A limit applies to this analysis.");

export const productionText = {
  title: "Cancellation details",
  experimental: "Experimental · not verified on this game build",
  empty: "No queue entries were reconstructed as cancelled or removed with a production building for these units.",
  unit: "Unit",
  ordered: "Ordered",
  cancelled: "Cancelled",
  removed: "Removed with building",
  net: "Net ordered",
  estimated: "Estimated produced",
  grossOrders: "Ordered units include orders that were later cancelled.",
  orderView: "Order view",
  grossView: "Gross orders",
  netView: "Net orders · Experimental",
  netCaption: "Net removes orders that were cancelled before completion. Experimental: not verified for this build.",
  reupload: "Upload the recording again to see cancellations and net orders.",
  unavailable: "Cancellation data is unavailable for this match.",
  netUnavailable: "net unavailable",
  grossSegments: "Upgrade-segment counts are gross orders.",
  orderedAndCancelled: (ordered: number | null, cancelled: number | null) =>
    `${ordered === null ? "—" : formatNumber(ordered)} ordered · ${cancelled === null ? "—" : formatNumber(cancelled)} cancelled`,
  removedCount: (removed: number) => `${formatNumber(removed)} removed with building`,
  allCancelled: (ordered: number, removed: boolean) =>
    `${ordered === 1 ? "The only order was" : `All ${formatNumber(ordered)} orders were`} cancelled${removed ? " or removed with a building" : ""}`,
  hidden: (count: number) => `${formatNumber(count)} fully cancelled ${count === 1 ? "entry" : "entries"} hidden`,
  showGross: "Show gross orders",
  grossSeries: "Gross ordered",
  netSeries: "Net ordered (experimental)",
  seriesTitle: "Military order trends",
  cancellationTimes: "Cancellation commands",
  seriesUpperBound: (time: string) => `≤ Net ordered from ${time}`,
  commandTime: (seconds: number) =>
    `${formatTime(seconds)}.${String(Math.round(seconds * 1000) % 1000).padStart(3, "0")}`,
  villagers: (ordered: number | null, net: number | null, upperBound: boolean) =>
    `Villagers: ${ordered === null ? "—" : formatNumber(ordered)} ordered · ${net === null ? "—" : formatNumber(net)} net${upperBound && net !== null ? " (≤)" : ""}`,
  cancellationCount: (commands: number, unmatched: number) =>
    `${formatNumber(commands)} cancel ${commands === 1 ? "command" : "commands"} · ${formatNumber(unmatched)} unmatched`,
  buildingOrders: "The map shows where a building was ordered; completion is unavailable.",
  upperBound: "≤ means at most: some cancellations could not be tied to one queued item for certain, so the real net may be lower.",
  partialDecode: "Some queue commands could not be decoded. Counts reflect the commands that were decoded.",
  entries: "Orders count queue entries. One entry can yield multiple units in the production estimate.",
  commands: (recorded: number, unmatched: number) =>
    `${formatNumber(recorded)} cancel ${recorded === 1 ? "command" : "commands"} recorded; ${formatNumber(unmatched)} could not be matched to a queued item.`,
  netValue: (value: number, upperBound: boolean, ambiguous: number) =>
    upperBound ? `≤ ${formatNumber(value + ambiguous)}` : formatNumber(value),
};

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
  strategicCoherence: "Strategic coherence", coherenceDetails: "Review the evidence",
  coherenceNotEvaluated: "Strategic coherence was not evaluated: the recorded orders were not enough to follow this reading through. That is neither a positive nor a negative result.",
  review: "Match Review", economy: "Economy", military: "Military", strategy: "Strategy",
  macro: "Macro", data: "Data & Methodology", upload: "Upload replay", settings: "Settings",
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
  strengths: "What you did well", improvements: "What to improve",
  practise: "Practice next", strategyRead: "Strategy read", strategicReview: "Strategic review",
  experimental: "Experimental", opening: "Opening", transition: "Transition", plan: "Plan",
  matchTimeline: "Match timeline", keyMoments: "Key moments to review", tacticalMap: "Tactical Map", metric: "Metric",
  noReview: "There are too few signals for a match review.", noFindings: "No headline findings for this match.",
  noStrengths: "Nothing in this recording met the bar for a clear strength.",
  noImprovements: "No improvement met the bar. A recording cannot show every part of play.",
  noIdentityFindings: "Choose which player you are to get personal findings.",
  noStrategyRead: "No clear read",
  insufficientStrategy: "Not enough recorded orders to read openings or plans in this game.",
  villagers: "Villagers ordered", idle: "Idle TC estimated", nominal: "Nominal investment",
  ageArrival: "Age reached", ageClick: "Age clicked", firstLine: "First order of a unit line",
  momentsByPlayer: "Key moments by participant", resigned: "Resigned",
  invested: "Resources invested", baseCosts: "Estimated base cost of recorded orders.",
  resource: "Resource", allResources: "All resources", food: "Food", wood: "Wood", gold: "Gold", stone: "Stone",
  overTime: "Over time", categories: "Where it went", market: "Market orders",
  coverage: "Coverage and sensitivity", investmentMethod: "How this is calculated",
  econOrders: "Construction orders", houses: "Houses ordered", townCenters: "Town Centers ordered",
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
  villagerProduction: "Villager orders", commandsMinute: "Commands per minute",
  idleTcTime: "Idle TC",
  notEapm: "Not eAPM", commandsPerMinUnit: "commands/min",
  whereImprove: "Where to improve", tcDetail: "Town Center detail", tcSeconds: "TC-seconds",
  idleSensitivity: "Idle TC sensitivity", notComparable: "Idle TC estimates in this selection have different coverage or assumptions.",
  actionCounts: "Command totals by action", average: "Average commands per minute", villagersTen: "Villagers ordered by 10:00",
  villagerSeries: "Cumulative villager orders", houseSeries: "Cumulative house orders",
  totalOrders: "Total orders", table: "Table", tcWholeGame: "Town Centers with villager orders (whole game)",
  tcIdentified: "Town Centers identified (from orders)",
  tcWholeGameNote: "The whole-game total counts Town Centers with villager orders. The column by age counts Town Centers identified from orders before the end of that age. These orders do not establish whether a Town Center was built or active.",
  tcOrders: "Town Center construction orders",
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
  "los participantes tienen distinto número de TC": "Participants had identified different numbers of Town Centers by this age.",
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
const lineSingularNames: Record<string, string> = {
  archer: "Archer", knight: "Knight", scout: "Scout", skirmisher: "Skirmisher", spear: "Spear",
  militia: "Militia", camel: "Camel", cavalry_archer: "Cavalry Archer", eagle: "Eagle",
  elephant: "Elephant", monk: "Monk", siege: "Siege", tower: "Tower",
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
  const age = text(params.age, "next age");
  const lineName = line(params.line);
  if (id === "queue_age_action") return `When you click up to ${age}, decide your first ${age} order and queue it as you arrive.`;
  if (id === "use_age_window") return `When you reach ${age} first, commit the lead to one thing before your opponent arrives.`;
  if (id === "match_upgrade_with_line") return `Next time you go ${lineName}, queue ${text(params.tech_name, tech(params.tech_id, context))} once you commit.`;
  if (id === "prepare_counter") {
    const window = typeof params.threat_s === "number" && typeof params.end_s === "number"
      ? `Review ${formatTime(params.threat_s)}–${formatTime(params.end_s)} and compare your orders with the options in your tree.`
      : "Review the orders and the options in your tree.";
    return `${window} For ${line(params.opposing_line)}, consider ${counterOptions(params.options)}.`;
  }
  if (id === "keep_tc_queue") return "Keep a Villager queued at your Town Center through the age-up.";
  if (id === "scout_first_military") return "Scout at the start of Feudal and set up a defence before their first units.";
  if (id === "plan_age_click") return `Choose a Villager count for your ${age} click before the game and check it afterwards.`;
  return "Review the orders behind this finding.";
}

function counterOptions(value: unknown) {
  // Primero las que existían antes: el consejo solo nombra dos.
  const since = (item: Params) => typeof item.available_from_s === "number" ? item.available_from_s : 0;
  const options = records(value).sort((a, b) => since(a) - since(b)).slice(0, 2).map((item) => {
    const needs = typeof item.required_tech_name === "string" ? ` (needs ${item.required_tech_name})` : "";
    const [bonus] = records(item.civ_effects);
    return `${text(item.unit_name, "an available unit")}${needs}${bonus ? `; civ bonus: ${effectMessage(bonus)}` : ""}`;
  });
  return options.join(", ") || "an available answer";
}

const priorOrders = (value: unknown) => records(value).map((order) =>
  `${text(order.unit_name, "an answer")} ×${count(order.amount)} (last at ${time(order.last_t_s)})`).join(", ");

function records(value: unknown): Params[] {
  return Array.isArray(value)
    ? value.filter((item): item is Params => typeof item === "object" && item !== null) : [];
}
const values = (value: unknown): unknown[] => Array.isArray(value) ? value : [];
const names = (value: unknown) => values(value).filter((item): item is string => typeof item === "string").join(", ");

function effectMessage(params: Params) {
  const value = typeof params.value === "number" ? formatNumber(params.value) : null;
  if (value === null) return "a described combat bonus";
  if (params.kind === "hp") return `+${value}% HP`;
  if (params.kind === "attack_speed") return `attacks ${value}% faster`;
  if (params.kind === "move_speed") return `moves ${value}% faster`;
  if (params.kind === "armor") return `+${value} ${params.damage === "melee" ? "melee" : "pierce"} armor`;
  if (params.kind === "attack" || params.kind === "range") return `+${value} ${params.kind}`;
  return "a described combat bonus";
}

const unitLine = (value: unknown) => lookup(lineSingularNames, text(value, ""), "military");
const orderList = (value: unknown) => records(value).map((order) =>
  `${text(order.name, "an order")}${typeof order.amount === "number" && order.amount > 1 ? ` ×${order.amount}` : ""} at ${time(order.t_s)}`,
).join(", ");

const englishList = new Intl.ListFormat("en");
const orderedMeanwhile = (value: unknown) => {
  const p = (value ?? {}) as Params;
  const tcs = typeof p.town_centers === "number" ? p.town_centers : 0;
  return englishList.format([
    ...records(p.units).map((row) => `${text(row.name, "Unit")} ×${count(row.amount)}`),
    ...values(p.techs).filter((name): name is string => typeof name === "string"),
    ...(tcs > 0 ? [`Town Center ×${tcs}`] : []),
  ]);
};
const ageBasis = (p: Params) => p.age_basis === "estimated" ? " This timing uses an estimated age arrival." : "";
const sinceReady = (p: Params) => p.ready_s === p.threat_s
  ? `, ${time(p.delay_s)} later, with a counter already in your tree.`
  : `, ${time(p.delay_s)} after ${time(p.ready_s)}, when a counter became available in your tree.`;
const counterTimingLimit = "The recording gives order times. When you first had information about the opposing army is unknown.";
const threatMessage = (p: Params) => typeof p.threat_s === "number"
  ? `Their ${unitLine(p.opposing_line)} orders in ${text(p.age, "this age")} reached ${count(p.threat_units)} at ${time(p.threat_s)}.` : "";

type Matchup = components["schemas"]["ReviewMatchup"];
const matchupStatus: Record<Matchup["status"], string> = {
  already_ordered: "Already ordered",
  composition: "Covered by your composition",
  answered: "Counter ordered within the window",
  late: "Counter ordered after the window",
  not_ordered: "No counter order",
  too_short: "Game ended before the window elapsed",
  unknown: "Unclear",
};

export function matchupMessage(matchup: Matchup) {
  const prior = matchup.status === "already_ordered" ? ` (${matchup.prior_units} ${matchup.prior_units === 1 ? "unit" : "units"} before)` : "";
  return `${line(matchup.opposing_line)} · ${matchupStatus[matchup.status]}${prior} · Opposing order threshold at ${time(matchup.threat_s)}`
    + (matchup.ready_s !== null && matchup.ready_s !== matchup.threat_s ? ` · Counter available from ${time(matchup.ready_s)}` : "")
    + (matchup.response_s !== null ? ` · First counter order at ${time(matchup.response_s)}` : "")
    + ageBasis(matchup);
}

export const showReviewWindow = (start: number, end: number) => `Show ${formatTime(start)}–${formatTime(end)}`;
export const highlightedReviewWindow = (start: number, end: number) =>
  `Review interval ${formatTime(start)}–${formatTime(end)}`;

// Sujeto de cada frase: «You», «Your opponent» o el nombre del participante.
function people(finding: Finding, context: MessageContext) {
  const raw = (index: number) => {
    const id = finding.players[index];
    return context.playerName?.(id) ?? `Player ${id}`;
  };
  const me = finding.players.findIndex((id) => context.playerName?.(id) === "You");
  const who = (index: number) => raw(index) === "You" ? "You" : raw(index) === "Opponent" ? "Your opponent" : raw(index);
  const lower = (index: number) => who(index).replace(/^You/, "you");
  const whose = (index: number) => raw(index) === "You" ? "Your" : `${who(index)}’s`;
  return { me, who, lower, whose };
}

export function reviewFindingMessage(finding: Finding, context: MessageContext = {}): string {
  if (finding.id.startsWith("finding.coherence_")) return coherenceMessage(finding).summary;
  const p = finding.params;
  const { me, who, lower, whose } = people(finding, context);
  const other = me === 0 ? 1 : 0;
  const age = text(p.age, "this age");
  switch (finding.id) {
    case "finding.age_followthrough": {
      const after = me === 0 ? "you arrived" : "arriving";
      if (finding.verdict === "strength") {
        return `${who(0)} used ${age} right away: ${text(p.first_name, "an order")} ordered ${time(p.delay_s)} after ${after}.`;
      }
      if (typeof p.delay_s !== "number") {
        return `${who(0)} ordered nothing from ${age} in the ${time(p.elapsed_s)} after arriving at ${time(p.arrival_s)}.`;
      }
      const at = typeof p.arrival_s === "number" ? ` at ${time(p.arrival_s + p.delay_s)}` : "";
      return `${whose(0)} first ${age} order came ${time(p.delay_s)} after ${after}: ${text(p.first_name, "an order")}${at}.`;
    }
    case "finding.age_window": {
      const action = p.use === "military" ? orderList(p.orders)
        : p.use === "expansion" ? "Town Centers" : `no ${age} military unit or upgrade`;
      // Sin identidad los parámetros no dicen quién llegó antes: no se afirma.
      if (me < 0) return `${who(0)} and ${who(1)} reached ${age} ${time(p.gap_s)} apart. The first to arrive ordered ${action} in that window.`;
      if (p.user_side === "later") return `Your opponent reached ${age} ${time(p.gap_s)} before you and ordered ${action} in that window.`;
      const lead = `You reached ${age} ${time(p.gap_s)} before your opponent`;
      if (p.use === "military") return `${lead} and used the window: ${action}.`;
      if (p.use === "expansion") return `${lead} and put the window into Town Centers.`;
      const meanwhile = orderedMeanwhile(p.instead);
      const during = typeof p.start_s === "number" && typeof p.end_s === "number"
        ? `from ${time(p.start_s)} to ${time(p.end_s)}` : "in that window";
      return `${lead} and ordered ${action} ${during}.`
        + (meanwhile ? ` During that window you ordered ${meanwhile}.` : "");
    }
    case "finding.age_click_gap": {
      const clicks = values(p.click_s);
      const counts = values(p.villagers_at_click);
      const own = me < 0 ? 0 : me;
      const rival = 1 - own;
      const side = Number(clicks[own]) < Number(clicks[rival]) ? "before" : "after";
      const lead = `${who(own)} clicked ${age} ${time(p.gap_s)} ${side} ${lower(rival)}`;
      const known = typeof counts[own] === "number" && typeof counts[rival] === "number";
      const pair = known ? `(${count(counts[own])} vs ${count(counts[rival])})` : "";
      if (finding.verdict === "strength") return `${lead} with at least as many Villagers ordered ${pair}.`;
      if (finding.verdict === "improvement") return `${lead} without ordering more Villagers ${pair}.`;
      return `${lead}${known ? ` ${pair.slice(0, -1)} Villagers ordered)` : ""}.`;
    }
    case "finding.line_upgrade_not_ordered":
      return `${who(0)} ordered ${count(p.line_units)} ${unitLine(p.line)} units in ${age} and never ordered ${records(p.missing).map((item) => text(item.tech_name, "an upgrade")).join(", ") || "the upgrade"}.`;
    case "finding.line_upgrade_on_time":
      return `${who(0)} backed ${me === 0 ? "your" : "their"} ${line(p.line)} with ${text(p.tech_name, "an upgrade")}, ordered ${time(p.after_arrival_s)} after reaching ${age}.`;
    case "finding.line_upgrade_late": {
      const otherTechs = names(p.techs_meanwhile);
      return `You ordered ${text(p.tech_name, "the upgrade")} at ${time(p.ordered_s)}, ${time(p.delay_s)} after it became relevant at ${time(p.relevant_s)}. You ordered ${count(p.units_meanwhile)} more ${unitLine(p.line)} units in that interval.`
        + (otherTechs ? ` Other technologies ordered then: ${otherTechs}.` : "") + ageBasis(p);
    }
    case "finding.counter_upgrade_late": {
      const tech = text(p.tech_name, "the upgrade");
      const foe = unitLine(p.opposing_line);
      const counter = unitLine(p.line);
      return `Counter upgrade timing is worth reviewing. The opposing ${foe} orders reached the threat threshold at ${time(p.pressure_s)}. ${who(0)} had ordered ${count(p.line_units)} ${counter} units by ${time(p.relevant_s)}, when ${tech} was available in the tech tree and relevant to those orders. ${who(0)} ordered ${tech} at ${time(p.ordered_s)}, ${time(p.delay_s)} later.`
        + ageBasis(p)
        + ` Review ${time(p.start_s)}–${time(p.end_s)}. Consider ordering ${tech} once it is available in the tech tree and both the opposing ${foe} orders and your ${counter} orders reach their thresholds.`;
    }
    case "finding.counter_check": {
      if (finding.verdict === "strength" && typeof p.response_s === "number") {
        return `${threatMessage(p)} Your first ${text(p.response_unit_name, "counter")} order came at ${time(p.response_s)}${sinceReady(p)}${ageBasis(p)}`;
      }
      // players: quien responde y quien recibe la respuesta.
      const unit = text(p.ordered_root_name, "a unit");
      const threat = unitLine(p.opposing_line);
      const ages = values(p.ages).filter((item): item is string => typeof item === "string");
      const at = finding.t_s == null ? "" : ` at ${time(finding.t_s)}`;
      const when = ages.length > 1
        ? ` in ${new Intl.ListFormat("en").format(ages)}${at ? ` (first${at})` : ""}` : `${at} in ${ages[0] ?? age}`;
      if (me === 0) return `You ordered ${unit}${when} while your opponent was ordering ${threat} units: a recognised answer.`;
      return `${who(0)} ordered ${unit}${when} while ${lower(1)} ${me === 1 ? "were" : "was"} ordering ${threat} units.`;
    }
    case "finding.counter_option": {
      const lead = `${who(1)} ordered ${count(p.opposing_units)} ${unitLine(p.opposing_line)} units in ${age}`;
      const prior = records(p.prior_orders).map((order) => `${text(order.unit_name, "an answer")} ×${count(order.amount)}`).join(", ");
      const meanwhile = orderedMeanwhile(p.instead);
      if (prior && typeof p.threat_s === "number") {
        return `${threatMessage(p)} You had already ordered ${prior}.${ageBasis(p)}`;
      }
      if (typeof p.ready_s === "number") {
        return `${threatMessage(p)} One or more counter options were available in your tree by ${time(p.ready_s)}. No counter order followed. Review your orders through ${time(p.end_s)}.`
          + (meanwhile ? ` In that window you ordered ${meanwhile}.` : "") + ageBasis(p);
      }
      return prior ? `${lead}. Before that, ${lower(0)} had already ordered ${prior}.`
        : `${lead} and ${lower(0)} ordered none of the usual answers.`;
    }
    case "finding.counter_late": {
      const meanwhile = orderedMeanwhile(p.instead);
      return `${threatMessage(p)} Your first ${text(p.response_unit_name, "counter")} order came at ${time(p.response_s)}${sinceReady(p)}`
        + (meanwhile ? ` Meanwhile you ordered ${meanwhile}.` : "") + ageBasis(p);
    }
    case "finding.early_military_gap": {
      const own = me < 0 ? 0 : me;
      const rival = 1 - own;
      const times = values(p.first_s);
      const units = values(p.first_name);
      const side = Number(times[own]) > Number(times[rival]) ? "after" : "before";
      const unit = (index: number) => `${text(units[index], "a unit")} at ${time(times[index])}`;
      return `${whose(own)} first military unit (${unit(own)}) came ${time(p.gap_s)} ${side} ${me < 0 ? whose(rival) : "your opponent’s"} (${unit(rival)}).`;
    }
    case "finding.villager_production_gap": {
      const amount = p.per_tc === true ? "seconds per Town Center" : "TC-seconds";
      const more = typeof p.gap_s === "number" && p.gap_s > 0 && finding.players.length > 1
        ? `, ${formatNumber(p.gap_s)} more than ${me === other ? "you" : lower(1)}` : "";
      return `${whose(0)} Town Center was idle for an estimated ${count(p.idle_tc_s)} ${amount} in ${age}${more}.`;
    }
    case "finding.villager_production_steady": {
      const idle = (p.idle_tc_s ?? {}) as Params;
      return `${who(0)} kept the Town Center busy through Dark and Feudal (estimated idle ${count(idle["Dark Age"])} s and ${count(idle["Feudal Age"])} s).`;
    }
    case "finding.civ_edge":
      return `${whose(0)} ${text(p.target_text, "units")}: ${effectMessage(p)} in ${age} from the civilization bonus; ${count(p.units)} ordered.`;
    case "finding.civ_edge_unused":
      return `${whose(0)} civilization also gives ${text(p.target_text, "units")} ${effectMessage(p)} from ${age}; none were ordered this game.`;
    case "finding.upgrade_denied":
      return `${whose(0)} civilization does not get ${names(p.tech_names) || "some upgrades"}, which matters for ${me === 0 ? "your" : "their"} ${line(p.line)} plan.`;
    case "finding.feudal_military_investment_gap": {
      const amounts = values(p.military_amount);
      const shares = values(p.military_share);
      const entry = (index: number) => `${lower(index)} ${count(amounts[index])}${typeof shares[index] === "number" ? ` (${percent(shares[index])} of the total)` : ""}`;
      return `Nominal Feudal military investment: ${entry(0)}, ${entry(1)}.`;
    }
    default:
      return catalogMessage(finding, context);
  }
}

export function considerMessage(finding: Finding, context: MessageContext = {}) {
  const p = finding.params;
  const { me, who } = people(finding, context);
  if (finding.id === "finding.civ_edge") {
    if (who(0) !== "Your opponent") return undefined;
    const base = "Account for this bonus before taking an even fight.";
    return p.opposes_your_line_damage === true
      ? `${base} It reduces the kind of damage your main line mostly deals (described bonus; the size of the effect is not estimated).` : base;
  }
  // Solo hay alternativa cuando el motor pide mejorar y el jugador es el usuario.
  if (finding.verdict !== "improvement" || me < 0) return undefined;
  const age = text(p.age, "that age");
  switch (finding.id) {
    case "finding.age_followthrough": return `Decide what ${age} is for before you click up: an upgrade, a new unit or another Town Center.`;
    case "finding.age_window": {
      const base = `Turn an age lead into something: a ${age} unit or upgrade, or an extra Town Center if you are booming.`;
      return records(p.tree_options).length > 0 ? `${base} Options in your tree: ${counterOptions(p.tree_options)}.` : base;
    }
    case "finding.age_click_gap": return "Check what delayed the click: the openings were in the same family.";
    case "finding.line_upgrade_not_ordered": {
      const [first] = records(p.missing);
      return `Research ${text(first?.tech_name, "the first upgrade")} once you commit to ${line(p.line)}, before adding more of them.`;
    }
    case "finding.counter_option":
    case "finding.counter_late": return `Options in your civilization’s tree: ${counterOptions(p.options)}.`;
    case "finding.line_upgrade_late":
      return `Review ${time(p.start_s)}–${time(p.end_s)} and decide where to place the ${text(p.tech_name, "upgrade")} order while adding ${line(p.line)}.`;
    case "finding.early_military_gap": return "Scout early in Feudal and decide whether you need a defence before their units arrive.";
    case "finding.villager_production_gap": return "Queue Villagers first, then give army orders.";
    default: return undefined;
  }
}

const ESTIMATE_LIMIT = "Estimate from recorded queues, not a measurement.";
const ESTIMATED_WINDOW_LIMIT = "Estimate from recorded queues, over an age window whose arrival time is also estimated.";
const CIVILIZATION_LIMIT = "The bonus comes from the civilization description and is not verified in game.";
const COUNTER_LIMIT = "Counters are general guidance. The recording does not show fights.";

export function findingEvidence(finding: Finding, context: MessageContext = {}) {
  const p = finding.params;
  const { who, whose, me } = people(finding, context);
  const age = text(p.age, "this age");
  const rows: (string | false)[] = [];
  let limitation = "Orders show intent, not units produced.";
  switch (finding.id) {
    case "finding.age_timing":
      if (p.arrival_basis === "estimated") limitation = "The arrival time is an estimate from the click and the nominal research time.";
      break;
    case "finding.age_followthrough":
      rows.push(`Arrived in ${age} at ${time(p.arrival_s)}.`,
        typeof p.delay_s === "number" && typeof p.arrival_s === "number"
          ? `First ${age} order: ${text(p.first_name, "an order")} at ${time(p.arrival_s + p.delay_s)}.`
          : `No ${age} order in the ${time(p.elapsed_s)} that followed.`);
      break;
    case "finding.age_window":
      rows.push(`${age} window: ${time(p.start_s)} to ${time(p.end_s)} (${time(p.gap_s)} between arrivals).`,
        records(p.orders).length ? `Ordered in the window: ${orderList(p.orders)}.` : `No ${age} military unit or upgrade was ordered.`);
      if (orderedMeanwhile(p.instead)) rows.push(`Recorded in that window: ${orderedMeanwhile(p.instead)}.`);
      break;
    case "finding.age_click_gap":
      values(p.click_s).forEach((click, index) => {
        const villagers = values(p.villagers_at_click)[index];
        rows.push(`${who(index)} clicked at ${time(click)}${typeof villagers === "number" ? ` with ${count(villagers)} Villagers ordered` : ""}.`);
      });
      limitation = "Civilization bonuses to Villager production are not accounted for.";
      break;
    case "finding.line_upgrade_not_ordered":
      rows.push(`${count(p.line_units)} ${unitLine(p.line)} units ordered in ${age}, which started at ${time(p.start_s)}.`,
        ...records(p.missing).map((item) => `${text(item.tech_name, "An upgrade")} (from ${text(item.unlock_age, "an earlier age")}) does not appear in the recorded orders.`));
      break;
    case "finding.line_upgrade_on_time":
      rows.push(`${text(p.tech_name, "The upgrade")} ordered at ${time(p.ordered_s)}.`, `${count(p.line_units)} ${unitLine(p.line)} units ordered.`);
      break;
    case "finding.line_upgrade_late":
      rows.push(`Relevant from ${time(p.relevant_s)} based on unit orders, age and technology prerequisites.${ageBasis(p)}`,
        `${count(p.units_meanwhile)} more units from this line ordered before ${text(p.tech_name, "the upgrade")} at ${time(p.ordered_s)}.`);
      limitation = "The recording timestamps the upgrade order. Its completion time is unknown.";
      break;
    case "finding.counter_upgrade_late":
      rows.push(`Opposing ${unitLine(p.opposing_line)} orders reached the threat threshold at ${time(p.pressure_s)}.`,
        `${count(p.line_units)} ${unitLine(p.line)} units ordered by ${time(p.relevant_s)}.${ageBasis(p)}`,
        `${text(p.tech_name, "The upgrade")} ordered at ${time(p.ordered_s)}.`);
      limitation = "This review hypothesis uses recorded orders and tech tree availability.";
      break;
    case "finding.counter_check":
      if (typeof p.response_s === "number") {
        rows.push(threatMessage(p), `Counted from ${time(p.ready_s)}.${ageBasis(p)}`);
        limitation = counterTimingLimit;
      } else {
        rows.push(`${text(p.ordered_root_name, "The answer")} first ordered at ${time(finding.t_s)}.`,
          `Ages: ${names(p.ages) || age}.`);
        limitation = COUNTER_LIMIT;
      }
      break;
    case "finding.counter_late":
    case "finding.counter_option": {
      // Una opción que llegó después del inicio del tramo dice desde cuándo existía.
      const options = records(p.options).map((item) => {
        const late = typeof item.available_from_s === "number" && typeof p.start_s === "number" && item.available_from_s > p.start_s;
        return `${text(item.unit_name, "an answer")}${late ? ` (available from ${time(item.available_from_s)})` : ""}`;
      });
      const prior = priorOrders(p.prior_orders);
      rows.push(threatMessage(p), `Options in the tree: ${options.join(", ")}.`,
        !!prior && `Ordered before the opposing line reached the threshold: ${prior}.`,
        typeof p.ready_s === "number" && `Counted from ${time(p.ready_s)}.${ageBasis(p)}`);
      limitation = counterTimingLimit;
      break;
    }
    case "finding.early_military_gap":
      values(p.first_s).forEach((first, index) => rows.push(
        `${whose(index)} first military order: ${text(values(p.first_name)[index], "a unit")} at ${time(first)}.`));
      break;
    case "finding.villager_production_gap":
      rows.push(`Estimated Idle TC in ${age}: ${count(p.idle_tc_s)} ${p.per_tc === true ? "seconds per Town Center" : "TC-seconds"}.`,
        typeof p.opponent_idle_tc_s === "number" && `${me === 1 ? "Your" : "Other participant’s"} estimate: ${count(p.opponent_idle_tc_s)}.`);
      limitation = p.age_boundary === "estimated" ? ESTIMATED_WINDOW_LIMIT : ESTIMATE_LIMIT;
      break;
    case "finding.villager_production_steady": {
      const idle = (p.idle_tc_s ?? {}) as Params;
      rows.push(`Estimated Idle TC in Dark Age: ${count(idle["Dark Age"])} s.`, `Estimated Idle TC in Feudal Age: ${count(idle["Feudal Age"])} s.`);
      limitation = p.age_boundary === "estimated" ? ESTIMATED_WINDOW_LIMIT : ESTIMATE_LIMIT;
      break;
    }
    case "finding.civ_edge":
      rows.push(`Civilization bonus: ${text(p.target_text, "units")}, ${effectMessage(p)}.`,
        `Ordered while it applied: ${count(p.units)} (${names(p.unit_names)}).`);
      limitation = CIVILIZATION_LIMIT;
      break;
    case "finding.civ_edge_unused":
      rows.push(`Units with the bonus that were reachable in ${age}: ${names(p.unit_names)}.`,
        `Other military units ordered: ${count(p.other_units)}.`);
      limitation = CIVILIZATION_LIMIT;
      break;
    case "finding.upgrade_denied":
      rows.push(`${count(p.line_units)} ${unitLine(p.line)} units ordered.`, `Not in the technology tree: ${names(p.tech_names)}.`);
      limitation = "Availability comes from the game data catalog.";
      break;
    case "finding.feudal_military_investment_gap":
      values(p.military_amount).forEach((amount, index) => rows.push(`${who(index)}: ${count(amount)} nominal military resources in Feudal Age.`));
      limitation = "Nominal cost of orders: cancellations and civilization discounts are not visible.";
      break;
  }
  const sources: string[] = finding.sources.map((source) => source === "catalog" ? "game data catalog"
    : source === "metrics" ? "recorded orders" : "estimate");
  if (finding.evidence === "estimated" && finding.sources.includes("metrics") && finding.id.startsWith("finding.villager")) sources.push("estimate");
  if (finding.id.startsWith("finding.civ_")) sources.push("civilization description, not verified in game");
  return { values: rows.filter((row): row is string => !!row), sources: [...new Set(sources)], limitation };
}

type Render = (params: Params, names: string[], context: MessageContext, finding: Finding) => string;
const messages: Record<string, Render> = {
  "finding.strategy_read": (p, [name], context) =>
    `${name} · Opening: ${strategyMessage(p.opening as Read, context.unitName)}. Transition: ${strategyMessage(p.transition as Read, context.unitName)}. Plan: ${strategyMessage(p.plan as Read, context.unitName)}.`,
  "finding.age_timing": (p, [name]) => {
    const age = text(p.age, "the next age");
    const events = [typeof p.click_s === "number" && `clicked ${age} at ${time(p.click_s)}`,
      typeof p.arrival_s === "number" && `reached ${age} at ${time(p.arrival_s)}`].filter(Boolean);
    if (!events.length) return "Age timing unavailable.";
    const [low, high] = values(p.arrival_est_s);
    const estimate = p.arrival_basis === "estimated" && typeof low === "number" && typeof high === "number"
      ? ` No arrival message: estimated arrival between ${time(low)} and ${time(high)}.` : "";
    return `${name} ${events.join(" and ")}.${estimate}`;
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
      "finding.counter_late": "your counter and other orders",
      "finding.counter_option": "your orders and the counter options in your tree",
      "finding.line_upgrade_late": "your unit and upgrade orders",
      "finding.counter_upgrade_late": "your counter unit and upgrade orders",
    }, text(p.finding_id, ""), "your recorded orders");
    const window = typeof p.t_start === "number" && typeof p.t_end === "number" ? ` from ${time(p.t_start)} to ${time(p.t_end)}` : "";
    return `Review ${subject}${window}.`;
  },
  "recommendation.practice_habit": (p, _names, context) => habitMessage(text(p.habit, ""), p, context),
};

export function findingMessage(finding: Finding, context: MessageContext = {}) {
  return Object.hasOwn(messages, finding.id) ? catalogMessage(finding, context) : reviewFindingMessage(finding, context);
}

function catalogMessage(finding: Finding, context: MessageContext) {
  const names = finding.players.map((id) => context.playerName?.(id) ?? `Player ${id}`);
  const render = Object.hasOwn(messages, finding.id) ? messages[finding.id] : undefined;
  return render?.(finding.params, names, context, finding) ?? "Details are unavailable for this finding.";
}

export const economicTimingText = {
  title: "Economic technology timings",
  otherTitle: "Other technology orders",
  otherEmpty: "No other non-military technology orders recorded.",
  otherNote: "These technologies are not classified as economic. Technologies outside the economic list are not confirmed to be non-economic.",
  firstOrder: "First recorded order for each player.",
  technology: "Technology",
  noOrder: "No order recorded",
  empty: "No economic technology orders recorded.",
  incomplete: "Economic technology timings require a complete and verified order history.",
  availability: "Technology availability by civilization and required ages are outside the recorded data. A missing order may mean it was never placed or the civilization lacks the technology.",
  difference: "Order timing difference",
  absolute: "Game time",
  relative: "Time since age arrival",
  ageUnknown: "Age at order unknown",
  ageArrival: (seconds: number, age: string) => `${formatSignedTime(seconds)} after reaching ${age}`,
  gap: formatSignedTime,
  earlier: (name: string) => `${name} ordered first`,
  earlierRelative: (name: string) => `${name} ordered sooner after reaching the age`,
  tie: "Same order time",
  relativeTie: "Same time since age arrival",
};

export const mapText = {
  actionKey: "Order destination key",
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
  gated: "A Capability Gate blocks these layers until they are verified for this match’s game version.",
  blockedLayers: "Layers blocked by a Capability Gate",
  localPreview: "Local experimental preview",
  loading: "Loading map layers…",
  notComputed: "These layers have not been computed for this match.",
  unsupported: "These layers are unsupported for this match.",
  noLayers: "No map layers are available for this match.",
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
  buildingOrderNote: "The map shows where a building was ordered; completion is unavailable.",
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
    "tactical.contact": "Contact candidates",
    "tactical.review_suggestions": "Review moments",
    "tactical.windows": "Hypotheses",
    "tactical.building_links": "Building links",
  },
  layerNote: {
    "map.terrain": "Colors separate terrain types. Shading represents elevation.",
    "map.town_centers": "Reconstructed starting positions.",
    "map.constructions": "Ordered buildings use category symbols. Palisade walls use a thin dashed stroke and other walls use a heavier stroke. Lines trace ordered endpoints.",
    "map.fortifications": "Fortification orders. Dashed rings show nominal catalog range. Effective range is unknown.",
    "map.initial_resources": "Starting positions. Resource depletion is not recorded.",
    "tactical.destinations": "The recorded destination of each order.",
    "tactical.contact": "Contact candidate (order pattern).",
    "tactical.review_suggestions": "Review this moment.",
    "tactical.windows": "Hypothesis · not validated.",
    "tactical.building_links": "Orders related by target id or estimated proximity.",
  },
  tacticalText: {
    timeline: "Moments", review: "Review moments", contact: "Contact candidates", hypotheses: "Hypotheses",
    reviewMoment: (rank: number) => `Review this moment #${rank}`, contactTitle: "Contact candidate (order pattern)",
    windowTitle: (kind: string) => `${kind} window · Hypothesis`, hypothesis: "Hypothesis · not validated",
    notValidated: "Not validated", why: "Why", contradicting: "Contradicting evidence", targets: "Identified targets",
    relatedOrders: "Related orders", rivalOrders: "Rival orders nearby", unavailable: "Unavailable",
    fixedNote: "These are orders, not observed fights. The recording does not show unit positions, damage or losses.",
    buildingLinks: "Rival orders related to this building", targeted: "Targeted by id", proximity: "Destination within 10 tiles",
    proximityOnly: "Proximity only · estimated", noId: "Orders cannot be tied to this building by target id.",
    linkUnavailable: "Building links unavailable", momentsCount: (count: number) => `Moments · ${count}`,
    clusterLabel: (count: number) => `${count} moments`, clusterMembers: "Moments in this time range", filter: "Filter by type", allTypes: "All types", showMore: "Show more",
    startingTownCenter: "Starting Town Center", reviewPin: (rank: number) => `Review moment ${rank}`,
    townCenterLegend: "Double square at overview and intermediate zoom", reviewLegend: "Flag pins identify individual moments",
    play: "Play", pause: "Pause", replaySpeed: "Replay speed", backThirty: "−30 s", forwardThirty: "+30 s", previousReview: "Previous review moment", nextReview: "Next review moment", expandMap: "Expand map", exitExpandedMap: "Exit expanded map", replayNote: "Replay shows when orders were recorded. Units are not tracked.",
    unlocatedOrder: "This order is not shown on the map because it has no recorded location or its player is hidden.",
    range: (from: string, to: string) => `${from}–${to}`, order: "Order", identifiedCount: (count: number) => `${count} identified IDs`,
    reason: {
      first_identified_target: "A target id was identified for the first time.", new_target_category: "A new target category was identified.",
      resumed_after_pause: "Orders resumed after a pause.", target_area_shift: "The destination area changed.",
      group_joined: "Another group joined the orders.", approach_without_target: "Orders moved closer without an identified target.",
      rival_orders_nearby: "Rival orders were nearby.", fortification_ordered: "A fortification order was recorded.",
      production_change_nearby: "A production change was recorded nearby.",
    },
    windowType: { early_aggression: "Early movement", defensive_response: "Response", counter_activity: "Counter activity",
      reinforcement: "Reinforcement", target_shift: "Target shift", withdrawal: "Withdrawal", multi_front: "Multiple areas" },
    targetClass: { enemy_building: "Rival building", enemy_villager: "Rival villager", enemy_military: "Rival military",
      enemy_unknown: "Unknown rival target", own: "Own", gaia: "Neutral", unknown: "Unknown" },
    signal: { hostile_target: "Rival target", near_enemy_building: "Near rival building", near_enemy_economy: "Near rival economy", in_enemy_zone: "In rival area" },
    support: { hostile_target: "A rival target id was present in the orders.", near_enemy_building: "The destination was near a rival building.",
      near_enemy_economy: "The destination was near a rival economic area.", in_enemy_zone: "The destination was in a rival area." },
    windowSupport: { before_castle_research_order: "The orders began before the rival's Castle Age research click.", same_group_home_destinations: "The same group later received destinations near its starting area.", nearby_rival_orders: "The rival ordered something nearby shortly after.", new_military_ids_in_active_episode: "New military unit ids joined the active orders.", rival_episode_in_attacker_half: "The rival gave orders in the half of the map nearer this player.", same_group_distant_episodes: "The same group received a distant destination soon after.", overlapping_distant_episodes: "Distant orders overlapped in time." },
    contradictingText: { ordered_destinations_back_home: "Destinations returned toward the starting area.",
      all_selected_classes_unknown: "Selected classes are unknown.", no_identified_hostile_target: "No rival target was identified in these orders." },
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

const coherenceFields = (value: unknown): Params =>
  value && typeof value === "object" && !Array.isArray(value) ? value as Params : {};

export function coherenceMessage(finding: Finding) {
  const hypothesis = coherenceFields(finding.params.hypothesis);
  const follow = coherenceFields(finding.params.follow);
  const observed = coherenceFields(follow.observed);
  const label = strategyLabelMessage(text(hypothesis.label, ""));
  const militaryClass = (value: unknown) => value === "champi" ? "Champi"
    : value === "other_military" ? "other military units" : line(value);
  const source = militaryClass(observed.origin);
  const target = militaryClass(observed.destination);
  const economy = finding.id === "finding.coherence_economy";
  const boom = hypothesis.label === "transition.boom";
  const outcome = text(follow.outcome, "");
  const change = `Orders shifted from ${source} to ${target}.`;
  const summary = lookup({
    continued: economy ? boom ? "Expansion orders continued." : "Villager and military orders continued."
      : `The record shows more orders for ${source}.`,
    shifted: change, changed: change,
    ceased: economy ? boom ? "No further Villager or Town Center orders appear in this window."
      : "Military orders continued without Villager orders." : `No military orders follow the ${label} reading in this window.`,
    same_line: `Both windows show orders from the same line (${source}).`,
    new_line: change,
    economic_path: `Town Center orders suggest a possible boom after ${label}.`,
  }, outcome, "There is too little evidence to compare these windows.");
  const commitment = economy && !boom && outcome === "ceased";
  const alternatives = values(finding.params.alternatives).map((id) => lookup({
    deliberate_pivot: "a deliberate pivot",
    economy_focus: "a focus on your economy",
    military_commit: "a military commitment (possibly an all-in)",
    saturated_economy: "an already saturated economy",
  }, text(id, ""), "")).filter(Boolean);
  const why = alternatives.length
    ? `These orders may reflect ${alternatives.join(" or ")}. The record cannot confirm your intent.`
    : "Compare the timing of these orders with your intended approach.";
  const consider = commitment ? "Consider whether you meant to pause Villager orders during this commitment."
    : economy ? "Consider how the timing of your Villager and Town Center orders fits your expansion goals."
    : "Consider whether you wanted to keep the same line or switch to another one.";
  const span = `${time(follow.from_s)}–${time(follow.to_s)}`;
  const counts = economy ? ` Villagers ordered · ${count(observed.villagers)}. Town Centers ordered · ${count(observed.town_centers)}.` : "";
  const evidenceSide = (side: "support" | "against") => {
    const items = values(finding.params[side]).map(coherenceFields);
    const signals = items.filter((item) => typeof item.signal === "string").map((item) =>
      `${signalMessage(String(item.signal))} · ${String(item.value)}${typeof item.t_s === "number" ? " at " + time(item.t_s) : ""} (${evidenceMessage(text(item.evidence, ""))})`);
    const lines = [...new Set(items.filter((item) => item.phase === "follow" && item.military_class)
      .map((item) => militaryClass(item.military_class)))];
    const label = side === "support" ? "Evidence for" : "Evidence against";
    const orders = side === "support" ? "Follow-up orders" : "Orders outside the earlier line";
    if (lines.length) signals.push(`${orders} · ${lines.join(", ")}`);
    for (const kind of ["unit", "building"]) {
      if (items.some((item) => item.phase === "follow" && !item.military_class && item.kind === kind)) {
        signals.push(kind === "unit" ? "Villager orders" : "Town Center orders");
      }
    }
    return `${label} · ${signals.join(" · ") || "None recorded"}.`;
  };
  const notes = values(finding.params.limits).map((id) => limitMessage(text(id, "")));
  const evidence = [evidenceSide("support"), evidenceSide("against"),
    `Military units ordered in the follow-up · ${count(observed.military)}.`, notes.join(" ")];
  const parts = [
    ["Strategic interpretation", `At ${time(hypothesis.known_at_s)}, your orders suggested ${label} (${strategyStatusMessage(text(hypothesis.status, ""))}).`],
    ["What happened next", `${span} · ${summary}${counts}`],
    ["Why it matters", why],
    ["What you could consider", consider],
    ["Evidence", evidence.filter(Boolean).join("\n")],
  ];
  return { summary, parts };
}
