import assert from "node:assert/strict";
import { test } from "node:test";
import { coachReview, coherenceNotEvaluated, type ReviewFinding } from "./coach-review.ts";
import { coherenceMessage, en, limitMessage, performanceHabit, reviewFindingMessage } from "./messages/en.ts";

function finding(priority: number, key: string, outcome: string, boom = false): ReviewFinding {
  return { id: "finding.coherence_" + key, priority, theme: "coherence", players: [1], verdict: "context",
    evidence: "estimated", section: "strategy", sources: ["s1", "catalog", "metrics"], type: "hypothesis",
    t_s: 1200, params: {
      alternatives: key === "economy" && !boom && outcome === "ceased"
        ? ["military_commit", "saturated_economy"] : ["deliberate_pivot", "economy_focus"],
      limits: ["orders_not_execution", "rival_knowledge_unknown", "outcome_not_used", "resources_unknown"],
      hypothesis: { known_at_s: 1200, label: boom ? "transition.boom" : "opening.archers", status: "classified" },
      follow: { from_s: 1200, to_s: 1500, outcome,
        observed: { origin: "archer", destination: "knight", military: 5, villagers: 2, town_centers: 1 } },
    } };
}

test("only selected coherence findings appear in the panel, with explicit review windows", () => {
  const findings = ["opening", "transition", "pivot", "economy"].map((key, i) => finding(i + 1, key, "continued"));
  const report = { state: "ready" as const, findings, improvements: [], strengths: [], practice: [], strategic: [],
    checks: [], limits: [], matchups: [], strategy: [], thresholds: {}, review_algorithm_version: 12, review_rules_version: 11 };
  assert.deepEqual(coachReview(report).coherence, []);
  assert.deepEqual(coachReview({ ...report, coherence: [] }).coherence, []);
  findings[0] = finding(1, "opening", "ceased");
  findings[0].params.review = { from_s: 1200, to_s: 1500 };
  findings[1].params.review = { from_s: 5, to_s: 1 };
  findings[2].params.review = findings[0].params.review;
  findings[2].evidence = "unknown";
  const coach = coachReview({ ...report, coherence: [1, 3, 2, 4] });
  assert.deepEqual(coach.coherence.map((item) => item.priority), [1, 3, 2]);
  assert.deepEqual([...coach.windows.keys()], [1]);
  assert.deepEqual(coach.moments, []);
  assert.deepEqual(coach.strategic, []);
});

test("coherence messages remain contextual for every reading", () => {
  const forbidden = /mistake|error|wrong|fault|failed|bad|should have|caused|because you lost|cost you/i;
  for (const [key, outcomes] of Object.entries({
    opening: ["continued", "shifted", "ceased"], transition: ["continued", "changed", "ceased"],
    economy: ["continued", "ceased"], pivot: ["same_line", "new_line", "economic_path"],
  })) {
    for (const outcome of [...outcomes, "insufficient"]) {
      for (const boom of key === "economy" ? [true, false] : [false]) {
        const item = finding(1, key, outcome, boom);
        const { parts, summary } = coherenceMessage(item);
        assert.equal(reviewFindingMessage(item), summary);
        assert.deepEqual(parts.map(([title]) => title), ["Strategic interpretation", "What happened next",
          "Why it matters", "What you could consider", "Evidence"]);
        assert.ok(parts.every(([, value]) => value.length > 0));
        assert.doesNotMatch([summary, ...parts.flat(), performanceHabit(item.id, "context")].join(" "), forbidden);
        assert.equal(summary.includes("too little"), outcome === "insufficient");
        if (["changed", "shifted", "new_line"].includes(outcome)) assert.match(summary, /Archers.*Knights/);
        if (key === "economy" && !boom && outcome === "ceased") assert.match(parts[2][1], /all-in.*saturated/);
      }
    }
  }
  assert.match(reviewFindingMessage({ ...finding(1, "future", "future"), params: {} }), /too little/);
});

test("coherence explains both evidence directions, alternatives and limits", () => {
  const item = finding(1, "opening", "continued");
  item.params.support = [{ signal: "opening_archer", value: 6, evidence: "reconstructed" }];
  item.params.against = [{ signal: "feudal_military", value: 13, evidence: "observed" },
    { phase: "follow", military_class: "knight", amount: 7 }];
  const { parts } = coherenceMessage(item);
  assert.match(parts[2][1], /deliberate pivot.*econom/i);
  assert.match(parts[4][1], /Evidence for.*6.*Reconstructed.*Evidence against.*13.*Observed.*Orders outside the earlier line.*Knights/s);
  assert.match(parts[4][1], /execution.*opponent.*outcome.*resource/is);
  item.params.alternatives = ["economy_focus", "future_id"];
  item.params.limits = ["resources_unknown", "future_id"];
  const changed = coherenceMessage(item).parts;
  assert.doesNotMatch(changed[2][1], /deliberate pivot|future_id/i);
  assert.doesNotMatch(changed[4][1], /execution|future_id/i);
  assert.match(limitMessage("hypothesis_window_unstable"), /confirm.*information available.*window closed/i);
});

test("an abstention is announced neutrally and only when nothing could be followed", () => {
  const check = (id: string, status: "flagged" | "clear" | "insufficient" | "no_opportunity") =>
    ({ id: "finding.coherence_" + id, verdict: "context" as const, status });
  const all = (status: "flagged" | "clear" | "insufficient" | "no_opportunity") =>
    ["opening", "transition", "economy", "pivot"].map((id) => check(id, status));
  assert.equal(coherenceNotEvaluated(all("insufficient")), true);
  assert.equal(coherenceNotEvaluated([check("opening", "insufficient"), check("pivot", "no_opportunity")]), true);
  // Any result, favourable or not, means the checks ran: no abstention note.
  assert.equal(coherenceNotEvaluated([...all("insufficient").slice(1), check("opening", "clear")]), false);
  assert.equal(coherenceNotEvaluated([...all("insufficient").slice(1), check("opening", "flagged")]), false);
  assert.equal(coherenceNotEvaluated(all("no_opportunity")), false);
  // Analyses stored before SI-2 have no coherence checks.
  assert.equal(coherenceNotEvaluated([{ id: "finding.age_timing", verdict: "strength", status: "insufficient" }]), false);
  assert.equal(coherenceNotEvaluated(undefined), false);
  assert.match(en.coherenceNotEvaluated, /not evaluated/i);
  assert.match(en.coherenceNotEvaluated, /neither a positive nor a negative/i);
  assert.doesNotMatch(en.coherenceNotEvaluated, /mistake|error|wrong|fault|failed|bad|should have|caused|cost you|on track|all good/i);
});
