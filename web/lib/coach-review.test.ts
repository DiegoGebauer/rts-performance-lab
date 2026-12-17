import { strict as assert } from "node:assert";
import { test } from "node:test";
import type { components } from "./api-types";
import { coachReview, groupReviewChecks, readReviewTime, type ReviewFinding } from "./coach-review.ts";

function finding(priority: number, verdict: ReviewFinding["verdict"], params: ReviewFinding["params"] = {}): ReviewFinding {
  return { priority, verdict, params, id: "finding.age_window", evidence: "observed",
    players: [], sources: ["metrics"], theme: "timing", type: "fact", section: null, t_s: null };
}

const review: components["schemas"]["Review"] = {
  state: "ready", findings: [
    finding(1, "context"),
    finding(2, "improvement", { threat_s: 20, end_s: 30 }),
    finding(3, "strength", { t_start: 20, t_end: 30 }),
    finding(4, "context", { start_s: 40, end_s: 50 }),
    finding(5, "context", { start_s: 0, end_s: 10 }),
    finding(6, "improvement", { start_s: 10, end_s: 20 }),
    finding(7, "context", { start_s: 55, end_s: 50 }),
    finding(8, "context", { start_s: 40, end_s: 50 }),
  ],
  improvements: [2], strengths: [3], practice: [4], strategic: [1, 4, 5, 7],
  checks: [], limits: [], matchups: [], strategy: [], thresholds: {},
  review_algorithm_version: 1, review_rules_version: 1,
};

test("review windows keep their original numbering across groups and share a number for identical ranges", () => {
  const { windows, intervals } = coachReview(review);
  assert.deepEqual([...windows].map(([priority, window]) => [priority, window.number]),
    [[2, 1], [3, 1], [4, 2], [5, 3], [6, 4], [8, 2]]);
  assert.deepEqual(intervals.map(({ window }) => [window.start, window.end, window.number]), [
    [0, 10, 3], [10, 20, 4], [20, 30, 1], [40, 50, 2],
  ]);
});

test("personal findings keep their sections, timed context and additional findings become chronological moments", () => {
  const { improvements, strengths, practice, moments, strategic } = coachReview(review);
  const priorities = (items: ReviewFinding[]) => items.map(({ priority }) => priority);
  assert.deepEqual([improvements, strengths, practice, moments, strategic].map(priorities),
    [[2], [3], [4], [5, 6, 8], [1, 7]]);
  const all = [improvements, strengths, practice, moments, strategic].flat();
  assert.equal(new Set(all).size, all.length);
  assert.equal(coachReview({ ...review, state: "insufficient" }).windows.size, 0);
});

test("review checks are counted for every state and keep their verdicts for the labels", () => {
  const groups = groupReviewChecks([
    { id: "finding.age_window", verdict: "strength", status: "clear" },
    { id: "finding.age_window", verdict: "improvement", status: "clear" },
    { id: "finding.counter_late", verdict: "improvement", status: "flagged" },
    { id: "finding.counter_check", verdict: "strength", status: "insufficient" },
  ]);
  assert.deepEqual(Object.values(groups).map((checks) => checks.length), [1, 2, 1, 0]);
  assert.deepEqual(groups.clear.map(({ verdict }) => verdict), ["strength", "improvement"]);
  assert.ok(Object.values(groupReviewChecks([])).every((checks) => checks.length === 0));
});

test("time links accept an interval, an instant, or both and ignore invalid bounds", () => {
  const time = (query: string) => readReviewTime(new URLSearchParams(query), 120);
  assert.deepEqual(time("from=0&to=120"), { interval: { start: 0, end: 120 }, seconds: 0 });
  assert.deepEqual(time("t=55.25"), { interval: null, seconds: 55.25 });
  assert.deepEqual(time("from=10&to=20&t=25"), { interval: { start: 10, end: 20 }, seconds: 25 });
  for (const query of ["t=", "t=-1", "t=NaN", "t=121", "from=50&to=10", "from=2", "from=2&to=121"]) {
    assert.deepEqual(time(query), { interval: null, seconds: null });
  }
});

test("a review window suggestion is not repeated when another card already covers its interval", () => {
  const suggestion = (priority: number, start_s: number) =>
    ({ ...finding(priority, "context", { t_start: start_s, t_end: start_s + 10 }), id: "recommendation.review_window" });
  const { moments, windows } = coachReview({ ...review, improvements: [1], strengths: [], practice: [], strategic: [2],
    findings: [finding(1, "improvement", { t_start: 10, t_end: 20 }), finding(2, "context", { t_start: 30, t_end: 40 }),
      suggestion(3, 10), suggestion(4, 30), suggestion(5, 50), suggestion(6, 50)] });
  assert.deepEqual(moments.map(({ priority }) => priority), [2, 5]);
  assert.equal(windows.get(4)?.number, windows.get(2)?.number);
});
