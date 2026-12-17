import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { components } from "../api-types";
import { performanceHabit, performanceMessages, performanceMode, performancePercent } from "./en.ts";
import { considerMessage, counterNameMessage, evidenceMessage, findingMessage, findingEvidence, formatDifference, formatTime, habitMessage,
  headlineEmptyMessage, levelMessage, limitMessage, possessive, practiceEmptyMessage, signalMessage, strategyLabelMessage,
  matchupMessage, productionText, reviewFindingMessage, strategyMessage, strategyStatusMessage, typeMessage } from "./en.ts";

type Finding = components["schemas"]["ReviewFinding"];

test("performance copy preserves uncertainty and keeps rule identifiers out of labels", () => {
  assert.equal(performancePercent(null), "—");
  assert.equal(performancePercent(0), "0%");
  assert.equal(performanceMode("ranked_team"), "Ranked team");
  assert.match(performanceHabit("finding.villager_production_gap", "improvement"), /Queue Villagers/);
  assert.match(performanceHabit("finding.villager_production_steady", "strength"), /busy/);
  assert.doesNotMatch(performanceHabit("finding.future", "improvement"), /finding\./);
  assert.doesNotMatch(performanceHabit("finding.future", "strength"), /finding\.|training/);
  assert.equal(performanceMessages.confidence.exploratory, "Exploratory");
  assert.match(performanceMessages.methodology, /Feudal Age arrival.*reconstructed from resignation.*cannot establish cause/);
});

test("production copy separates cancellation commands, net entries and production estimates", () => {
  assert.equal(productionText.commands(3, 1), "3 cancel commands recorded; 1 could not be matched to a queued item.");
  assert.equal(productionText.commands(1, 0), "1 cancel command recorded; 0 could not be matched to a queued item.");
  assert.equal(productionText.experimental, "Experimental · not verified on this game build");
  assert.equal(productionText.netValue(2, true, 1), "≤ 3");
  assert.equal(productionText.netValue(2, false, 0), "2");
  assert.match(limitMessage("orders_net_of_reconstructed_cancellations"), /deducts queue entries/);
  assert.doesNotMatch(productionText.removed, /loss|destroyed|killed/i);
});
const fixtures = JSON.parse(readFileSync(new URL("../../e2e/coach-fixtures.json", import.meta.url), "utf8"));
const example = (id: string, params: Finding["params"] = {}): Finding => ({
  id, params, players: [1, 2], type: "fact", evidence: "observed", priority: 1, sources: [], section: null, t_s: null,
  verdict: "context", theme: "timing",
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
  assert.equal(findingMessage(example("finding.line_upgrade_not_ordered",
    { age: "Castle Age", line: "knight", line_units: 8, missing: [{ tech_name: "Bloodlines" }] })),
    "Player 1 ordered 8 Knight units in Castle Age and never ordered Bloodlines.");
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
      if (finding.type === "recommendation") assert.match(phrase, /^(Review|Practise|Keep|When|Scout|Choose)\b/);
    }
  }
});

test("counter options use readable interface labels with a fallback", () => {
  assert.equal(counterNameMessage("skirmisher"), "Skirmishers");
  assert.equal(counterNameMessage("upgraded_militia"), "Upgraded militia");
  assert.equal(counterNameMessage("unrecognized"), "Unknown counter option");
});

test("counter messages list all affected ages and accept a single legacy age", () => {
  const params = { ordered_line: "skirmisher", opposing_line: "archer", age: "Feudal Age" };
  const finding = { ...example("finding.counter_check", params), t_s: 800 };
  assert.match(findingMessage(finding), /at 13:20 in Feudal Age while /);
  assert.match(findingMessage({ ...finding, params: { ...params, ages: ["Feudal Age", "Castle Age"] } }),
    /in Feudal Age and Castle Age \(first at 13:20\) while /);
});

test("strategy messages describe Dark Age orders and explain truncated windows", () => {
  assert.equal(strategyLabelMessage("opening.drush"), "Militia ordered in Dark Age");
  assert.equal(strategyLabelMessage("opening.drush_fc"), "Militia ordered in Dark Age + Fast Castle");
  assert.equal(signalMessage("opening.drush"), "Militia ordered in Dark Age");
  const read: components["schemas"]["StrategyRead"] = { status: "insufficient_signals", labels: [] };
  assert.equal(levelMessage(read), "Insufficient signals");
  assert.equal(levelMessage(read, true),
    "Insufficient signals · recording ended before the window closed");
  assert.equal(levelMessage({ status: "classified", labels: [{ id: "opening.scouts", rule_id: "opening.scouts" }] }, true),
    "Scouts");
});

test("empty practice and headline messages explain the review state and identity", () => {
  assert.equal(practiceEmptyMessage("insufficient", "unknown"), "Not enough recorded data to evaluate practice items.");
  for (const identity of ["unknown", "recorder"] as const) {
    assert.equal(practiceEmptyMessage("limited", identity), "Confirm which participant you are to get practice items.");
  }
  assert.equal(practiceEmptyMessage("limited", "profile"),
    "No practice item from the available data. Some sources were unavailable, so not every rule was evaluated.");
  assert.equal(practiceEmptyMessage("ready", "manual"), "No finding met the conditions for a practice item.");
  assert.equal(headlineEmptyMessage("limited"), "No headline findings from the available data. Not every rule was evaluated.");
  assert.equal(headlineEmptyMessage("insufficient"), "There are too few signals for a match review.");
  assert.equal(headlineEmptyMessage("ready"), "No headline findings for this match.");
});

test("possessive uses second person for the selected player", () => {
  assert.equal(possessive("You"), "your");
  assert.equal(possessive("You", true), "Your");
  assert.equal(possessive("Opponent"), "Opponent’s");
  assert.equal(findingMessage(example("finding.counter_check", { ordered_line: "archer", opposing_line: "militia" }),
    { playerName: (id) => id === 2 ? "You" : "Opponent" }),
    "Your opponent ordered a unit in this age while you were ordering Militia units.");
});

test("Coach 5 finding messages cover every rule and requested variant", () => {
  const me = { playerName: (player: number) => player === 1 ? "You" : "Opponent" };
  const named = { playerName: (player: number) => `Player ${player}` };
  const render = (id: string, params: Finding["params"], verdict: Finding["verdict"] = "context",
    ctx: Parameters<typeof reviewFindingMessage>[1] = me) =>
    reviewFindingMessage({ ...example(id, params), players: ["finding.age_click_gap", "finding.age_window", "finding.early_military_gap"].includes(id) ? [1, 2] : [1], verdict }, ctx);
  const cases: [string, string][] = [
    [render("finding.age_followthrough", { age: "Castle Age", first_name: "Knight", delay_s: 20 }, "strength"), "You used Castle Age right away: Knight ordered 00:20 after you arrived."],
    [render("finding.age_click_gap", { age: "Feudal Age", gap_s: 45, click_s: [470, 515], villagers_at_click: [18, 20] }), "You clicked Feudal Age 00:45 before your opponent (18 vs 20 Villagers ordered)."],
    [render("finding.age_followthrough", { age: "Castle Age", first_name: "Knight", delay_s: 130 }, "improvement"), "Your first Castle Age order came 02:10 after you arrived: Knight."],
    [render("finding.age_followthrough", { age: "Castle Age", arrival_s: 900, elapsed_s: 240, delay_s: null }, "improvement"), "You ordered nothing from Castle Age in the 04:00 after arriving at 15:00."],
    [render("finding.age_window", { age: "Castle Age", gap_s: 90, user_side: "earlier", use: "military", orders: [{ name: "Knight", amount: 2, t_s: 910 }] }, "strength"), "You reached Castle Age 01:30 before your opponent and used the window: Knight ×2 at 15:10."],
    [render("finding.age_window", { age: "Castle Age", gap_s: 90, user_side: "earlier", use: "expansion", orders: [] }), "You reached Castle Age 01:30 before your opponent and put the window into Town Centers."],
    [render("finding.age_window", { age: "Castle Age", gap_s: 90, user_side: "earlier", use: "none", orders: [] }, "improvement"), "You reached Castle Age 01:30 before your opponent and ordered no Castle Age military unit or upgrade in that window."],
    [render("finding.age_window", { age: "Castle Age", gap_s: 90, user_side: "later", use: "military", orders: [{ name: "Knight", amount: 2, t_s: 910 }] }), "Your opponent reached Castle Age 01:30 before you and ordered Knight ×2 at 15:10 in that window."],
    [render("finding.age_click_gap", { age: "Feudal Age", gap_s: 45, click_s: [470, 515], villagers_at_click: [20, 18] }, "strength"), "You clicked Feudal Age 00:45 before your opponent with at least as many Villagers ordered (20 vs 18)."],
    [render("finding.age_click_gap", { age: "Feudal Age", gap_s: 45, click_s: [515, 470], villagers_at_click: [18, 20] }, "improvement"), "You clicked Feudal Age 00:45 after your opponent without ordering more Villagers (18 vs 20)."],
    [render("finding.line_upgrade_not_ordered", { age: "Castle Age", line: "knight", line_units: 8, missing: [{ tech_name: "Bloodlines" }] }, "improvement"), "You ordered 8 Knight units in Castle Age and never ordered Bloodlines."],
    [render("finding.line_upgrade_on_time", { age: "Castle Age", line: "knight", tech_name: "Bloodlines", after_arrival_s: 30 }), "You backed your Knights with Bloodlines, ordered 00:30 after reaching Castle Age."],
    [render("finding.counter_check", { ordered_root_name: "Spearman", opposing_line: "scout" }, "strength"), "You ordered Spearman in this age while your opponent was ordering Scout units: a recognised answer."],
    [reviewFindingMessage({ ...example("finding.counter_check", { ordered_root_name: "Knight", opposing_line: "archer", age: "Castle Age" }),
      players: [2, 1], t_s: 900 }, me), "Your opponent ordered Knight at 15:00 in Castle Age while you were ordering Archer units."],
    [render("finding.counter_option", { age: "Castle Age", opposing_units: 8, opposing_line: "knight", options: [{ unit_name: "Camel Rider", required_tech_name: "Bloodlines" }] }, "improvement"), "Your opponent ordered 8 Knight units in Castle Age and you ordered none of the usual answers."],
    [render("finding.early_military_gap", { gap_s: 95, user_side: "later", first_s: [595, 500], first_name: ["Archer", "Scout Cavalry"] }, "improvement"), "Your first military unit (Archer at 09:55) came 01:35 after your opponent’s (Scout Cavalry at 08:20)."],
    [render("finding.early_military_gap", { gap_s: 95, user_side: "earlier", first_s: [500, 595], first_name: ["Scout Cavalry", "Archer"] }), "Your first military unit (Scout Cavalry at 08:20) came 01:35 before your opponent’s (Archer at 09:55)."],
    [render("finding.villager_production_gap", { age: "Feudal Age", idle_tc_s: 95 }, "improvement"), "Your Town Center was idle for an estimated 95 TC-seconds in Feudal Age."],
    [render("finding.villager_production_steady", { idle_tc_s: { "Dark Age": 10, "Feudal Age": 20 } }, "strength"), "You kept the Town Center busy through Dark and Feudal (estimated idle 10 s and 20 s)."],
    [render("finding.civ_edge", { target_text: "Knights", kind: "armor", damage: "melee", value: 2, age: "Castle Age", units: 8 }), "Your Knights: +2 melee armor in Castle Age from the civilization bonus; 8 ordered."],
    [render("finding.civ_edge_unused", { target_text: "Archers", kind: "attack_speed", value: 20, age: "Feudal Age" }), "Your civilization also gives Archers attacks 20% faster from Feudal Age; none were ordered this game."],
    [render("finding.upgrade_denied", { tech_names: ["Bracer"], line: "archer" }), "Your civilization does not get Bracer, which matters for your Archers plan."],
    [render("finding.age_click_gap", { age: "Feudal Age", gap_s: 45, click_s: [470, 515], villagers_at_click: [20, 18] }, "context", named), "Player 1 clicked Feudal Age 00:45 before Player 2 (20 vs 18 Villagers ordered)."],
  ];
  for (const [actual, expected] of cases) assert.equal(actual, expected);
  const sources = findingEvidence({ ...example("finding.civ_edge", { value: 2 }), sources: ["catalog", "metrics"], evidence: "observed" });
  assert.deepEqual(sources.sources, ["game data catalog", "recorded orders", "civilization description, not verified in game"]);
  assert.equal(sources.limitation, "The bonus comes from the civilization description and is not verified in game.");
});

test("Coach 5 Consider and Practice messages cover all supported habits", () => {
  const context = { playerName: (player: number) => player === 1 ? "You" : "Opponent" };
  const make = (id: string, params: Finding["params"], verdict: Finding["verdict"] = "improvement"): Finding => ({
    ...example(id, params), players: [1], verdict, theme: "timing",
  });
  const considerations = [
    ["finding.age_followthrough", { age: "Castle Age" }, "Decide what Castle Age is for before you click up: an upgrade, a new unit or another Town Center."],
    ["finding.age_window", { age: "Castle Age" }, "Turn an age lead into something: a Castle Age unit or upgrade, or an extra Town Center if you are booming."],
    ["finding.age_window", { age: "Castle Age", tree_options: [{ unit_name: "Knight" }, { unit_name: "Camel Rider", required_tech_name: "Bloodlines" }] },
      "Turn an age lead into something: a Castle Age unit or upgrade, or an extra Town Center if you are booming. Options in your tree: Knight, Camel Rider (needs Bloodlines)."],
    ["finding.age_click_gap", {}, "Check what delayed the click: the openings were in the same family."],
    ["finding.line_upgrade_not_ordered", { line: "knight", missing: [{ tech_name: "Bloodlines" }] }, "Research Bloodlines once you commit to Knights, before adding more of them."],
    ["finding.counter_option", { options: [{ unit_name: "Camel Rider", required_tech_name: "Bloodlines" }] }, "Options in your civilization’s tree: Camel Rider (needs Bloodlines)."],
    ["finding.early_military_gap", {}, "Scout early in Feudal and decide whether you need a defence before their units arrive."],
    ["finding.villager_production_gap", {}, "Queue Villagers first, then give army orders."],
  ] as const;
  for (const [id, params, expected] of considerations) {
    assert.equal(considerMessage(make(id, params), context), expected, id);
  }
  assert.equal(considerMessage(make("finding.civ_edge", {}), { playerName: () => "Opponent" }),
    "Account for this bonus before taking an even fight.");
  assert.equal(considerMessage(make("finding.civ_edge", { opposes_your_line_damage: true }), { playerName: () => "Opponent" }),
    "Account for this bonus before taking an even fight. It reduces the kind of damage your main line mostly deals (described bonus; the size of the effect is not estimated).");
  assert.equal(considerMessage(make("finding.civ_edge", { opposes_your_line_damage: false }), { playerName: () => "Opponent" }),
    "Account for this bonus before taking an even fight.");
  assert.match(limitMessage("combat_advantage_not_quantified"), /not quantified/);
  for (const [habit, params, expected] of [
    ["queue_age_action", { age: "Castle Age" }, "When you click up to Castle Age, decide your first Castle Age order and queue it as you arrive."],
    ["use_age_window", { age: "Castle Age" }, "When you reach Castle Age first, commit the lead to one thing before your opponent arrives."],
    ["match_upgrade_with_line", { line: "knight", tech_name: "Bloodlines" }, "Next time you go Knights, queue Bloodlines once you commit."],
    ["prepare_counter", { opposing_line: "knight", options: [{ unit_name: "Camel Rider" }, { unit_name: "Spearman" }] },
      "Review the orders and the options in your tree. For Knights, consider Camel Rider, Spearman."],
    ["keep_tc_queue", {}, "Keep a Villager queued at your Town Center through the age-up."],
    ["scout_first_military", {}, "Scout at the start of Feudal and set up a defence before their first units."],
    ["plan_age_click", { age: "Castle Age" }, "Choose a Villager count for your Castle Age click before the game and check it afterwards."],
  ] as const) assert.equal(habitMessage(habit, params), expected, habit);
});

test("estimated arrivals and counter timing are never worded as observed", () => {
  const timing = example("finding.age_timing", { age: "Castle Age", click_s: 1070, arrival_s: null,
    arrival_est_s: [1226, 1320], arrival_basis: "estimated" });
  assert.match(findingMessage(timing), /estimated arrival between 20:26 and 22:00\./);
  assert.doesNotMatch(findingMessage(timing), /reached/);
  assert.match(findingEvidence(timing).limitation, /estimate/);
  const counter = example("finding.counter_option", { age: "Feudal Age", start_s: 700, opposing_units: 6,
    opposing_line: "archer", options: [{ unit_name: "Skirmisher", available_from_s: 700 },
      { unit_name: "Knight", available_from_s: 800 }],
    prior_orders: [{ unit_id: 7, unit_name: "Skirmisher", amount: 5, last_t_s: 650 }] });
  assert.match(reviewFindingMessage(counter), /had already ordered Skirmisher ×5\./);
  assert.doesNotMatch(reviewFindingMessage(counter), /none of the usual answers/);
  assert.ok(findingEvidence(counter).values.includes("Options in the tree: Skirmisher, Knight (available from 13:20)."));
  assert.ok(findingEvidence(counter).values.includes("Ordered before the opposing line reached the threshold: Skirmisher ×5 (last at 10:50)."));
  const idle = example("finding.villager_production_gap", { age: "Feudal Age", idle_tc_s: 95, age_boundary: "estimated" });
  assert.match(findingEvidence(idle).limitation, /arrival time is also estimated/);
  const late = example("finding.counter_option", { options: [{ unit_name: "Knight", available_from_s: 800 },
    { unit_name: "Skirmisher", available_from_s: 700 }, { unit_name: "Spearman", available_from_s: 700 }] });
  assert.equal(considerMessage({ ...late, verdict: "improvement" }, { playerName: (id) => id === 1 ? "You" : "Opponent" }),
    "Options in your civilization’s tree: Skirmisher, Spearman.");
  assert.doesNotMatch(limitMessage("age_arrivals_estimated"), /A limit applies/);
});

test("timed matchup and upgrade messages give order times, counts and evidence", () => {
  const context = { playerName: (id: number) => id === 1 ? "You" : "Opponent" };
  const params = {
    age: "Castle Age", opposing_line: "knight", opposing_units: 11, threat_units: 6, threat_s: 1120, ready_s: 1120,
    response_s: 1450, response_unit_name: "Pikeman", delay_s: 330, end_s: 1450, age_basis: "estimated",
    instead: { units: [{ name: "Archer", amount: 9 }], techs: ["Wheelbarrow"], town_centers: 1 },
  };
  const finding = { ...example("finding.counter_late", params), verdict: "improvement" } as const;
  const message = reviewFindingMessage(finding, context);
  assert.match(message, /Knight orders in Castle Age reached 6 at 18:40.*Pikeman order came at 24:10, 05:30/);
  assert.match(message, /Archer ×9, Wheelbarrow, and Town Center ×1.*estimated age arrival/);
  const evidence = findingEvidence(finding, context);
  assert.match(evidence.limitation, /first had information.*unknown/);
  const matchup = matchupMessage({ opposing_line: "knight", status: "late", threat_s: 1120,
    ready_s: 1120, response_s: 1450, age_basis: "estimated", prior_units: 0 });
  assert.match(matchup, /Counter ordered after the window.*estimated age arrival/);
  const absent = reviewFindingMessage(example("finding.counter_option", { ...params, response_s: null }), context);
  assert.match(absent, /No counter order followed.*through 24:10/);
  const upgrade = reviewFindingMessage(example("finding.line_upgrade_late", {
    tech_name: "Fletching", ordered_s: 1000, relevant_s: 600, delay_s: 400, line: "archer",
    units_meanwhile: 8, techs_meanwhile: ["Wheelbarrow"], age_basis: "estimated",
  }), context);
  assert.match(upgrade, /Fletching at 16:40.*at 10:00.*8 more Archer units.*Wheelbarrow.*estimated/);
  const habit = habitMessage("prepare_counter", params, context);
  assert.match(habit, /Review 18:40–24:10/);
  for (const copy of [message, matchup, absent, upgrade, habit, evidence.limitation]) {
    assert.doesNotMatch(copy, /\b(?:you|your .*?)\s+(?:saw|noticed|ignored|scouted|reacted)\b|nominal|resources/i);
  }
});

test("counter upgrade timing gives the review window, alternative and evidence", () => {
  const id = "finding.counter_upgrade_late";
  const context = { playerName: () => "You" };
  assert.equal(performanceHabit(id, "context"), "Counter upgrade timing");
  for (const basis of ["observed", "estimated"] as const) {
    const finding = { ...example(id, {
      line: "spear", opposing_line: "knight", line_units: 8, tech_name: "Pikeman",
      pressure_s: 1350, relevant_s: 1500, start_s: 1500, end_s: 1700, ordered_s: 1700, delay_s: 200, age_basis: basis,
    }), players: [1], evidence: basis };
    const message = findingMessage(finding, context);
    assert.match(message, /worth reviewing.*Knight orders.*22:30.*ordered 8 Spear units by 25:00.*available.*Pikeman at 28:20, 03:20 later/);
    assert.match(message, /Review 25:00–28:20.*Consider ordering Pikeman.*available.*reach their thresholds/);
    assert.equal(message.includes("estimated age arrival"), basis === "estimated");
    const evidence = findingEvidence(finding, context);
    assert.match(evidence.limitation, /hypothesis/);
    assert.equal(evidence.values.some((value) => value.includes("estimated age arrival")), basis === "estimated");
    for (const copy of [message, evidence.limitation, ...evidence.values]) {
      assert.doesNotMatch(copy, /(?:hits|dps|wins?|kills?|killed|casualties|died|fought|completed|produced|mistakes?|errors?|loss|lost|defeat|resources)/i);
    }
  }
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
