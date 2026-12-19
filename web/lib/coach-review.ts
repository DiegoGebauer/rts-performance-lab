import type { components } from "./api-types";
import type { ReviewInterval, ReviewWindow } from "./review-timeline";

type Review = components["schemas"]["Review"];
export type ReviewFinding = components["schemas"]["ReviewFinding"];
type ReviewCheck = components["schemas"]["ReviewCheck"];
export type ReviewSelection = ReviewInterval & Pick<ReviewWindow, "evidence"> & { number?: number };

function findingInterval(item: ReviewFinding): ReviewInterval | null {
  if (item.theme === "coherence") {
    const review = item.params.review;
    if (!review || typeof review !== "object" || Array.isArray(review) || item.evidence === "unknown") return null;
    const { from_s: start, to_s: end } = review as Record<string, unknown>;
    return typeof start === "number" && typeof end === "number" && Number.isFinite(end) &&
      start >= 0 && end > start ? { start, end } : null;
  }
  const start = item.params.threat_s ?? item.params.start_s ?? item.params.t_start;
  const end = item.params.end_s ?? item.params.t_end;
  return typeof start === "number" && typeof end === "number" &&
    Number.isFinite(start) && Number.isFinite(end) && start >= 0 && end >= start ? { start, end } : null;
}

export function coachReview(review: Review) {
  const findings = review.state === "insufficient" ? [] : review.findings;
  const byPriority = new Map(findings.map((finding) => [finding.priority, finding]));
  const select = (priorities: number[], limit: number) => priorities.flatMap((priority) => {
    const item = byPriority.get(priority);
    return item ? [item] : [];
  }).slice(0, limit);
  const improvements = select(review.improvements, 3);
  const strengths = select(review.strengths, 2);
  const practice = select(review.practice, 2);
  const personal = new Set([...improvements, ...strengths, ...practice]);
  const strategicCandidates = select(review.strategic, 4);
  const coherence = select(review.coherence ?? [], 3).filter((item) => item.theme === "coherence");
  const shown = new Set([...personal, ...strategicCandidates, ...coherence]);
  const additional = findings.filter((item) => item.theme !== "coherence" && findingInterval(item) && !shown.has(item));

  // Preserve the Review numbering even when a finding moves to another panel.
  const windows = new Map<number, ReviewWindow>();
  const intervals = new Map<string, { window: ReviewWindow; finding: ReviewFinding }>();
  for (const item of [...shown, ...additional]) {
    const span = findingInterval(item);
    if (!span || windows.has(item.priority)) continue;
    const key = `${span.start}:${span.end}`;
    const window = { ...span, priority: item.priority, number: intervals.get(key)?.window.number ?? intervals.size + 1, evidence: item.evidence };
    if (!intervals.has(key)) intervals.set(key, { window, finding: item });
    windows.set(item.priority, window);
  }
  const byTime = (a: ReviewInterval, b: ReviewInterval) => a.start - b.start || a.end - b.end;
  const candidates = [...new Set([...findings.filter((item) => item.verdict === "context"), ...additional])]
    .filter((item) => item.theme !== "coherence" && !personal.has(item) && windows.has(item.priority));
  // Un «revisa este intervalo» no se repite si otra tarjeta ya lleva a ese intervalo.
  const covered = new Set([...personal, ...candidates.filter((item) => item.id !== "recommendation.review_window")]
    .flatMap((item) => windows.get(item.priority)?.number ?? []));
  const moments = candidates.filter((item) => {
    if (item.id !== "recommendation.review_window") return true;
    const { number } = windows.get(item.priority)!;
    if (covered.has(number)) return false;
    covered.add(number);
    return true;
  }).sort((a, b) => byTime(windows.get(a.priority)!, windows.get(b.priority)!));
  const strategic = strategicCandidates.filter((item) => !personal.has(item) && !windows.has(item.priority));
  return { improvements, strengths, practice, strategic, coherence, moments, windows,
    intervals: [...intervals.values()].sort((a, b) => byTime(a.window, b.window)) };
}

/** An abstention (not enough recorded orders to follow the earlier reading) is neither a good nor a bad result. */
export function coherenceNotEvaluated(checks: readonly ReviewCheck[] | undefined) {
  const own = (checks ?? []).filter((check) => check.id.startsWith("finding.coherence_"));
  return own.some((check) => check.status === "insufficient")
    && own.every((check) => check.status === "insufficient" || check.status === "no_opportunity");
}

export function groupReviewChecks(checks: readonly ReviewCheck[]) {
  const groups: Record<ReviewCheck["status"], ReviewCheck[]> = {
    flagged: [], clear: [], insufficient: [], no_opportunity: [],
  };
  for (const check of checks) groups[check.status].push(check);
  return groups;
}

export function readReviewTime(query: URLSearchParams, duration: number | null) {
  const read = (key: string) => {
    const raw = query.get(key)?.trim() ?? "";
    if (!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
    const value = Number(raw);
    return duration !== null && Number.isFinite(value) && value >= 0 && value <= duration ? value : null;
  };
  const start = read("from");
  const end = read("to");
  const interval = start !== null && end !== null && end >= start ? { start, end } : null;
  return { interval, seconds: read("t") ?? interval?.start ?? null };
}
