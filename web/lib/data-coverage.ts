import type { components } from "./api-types";

export function hasIdleTc(match: Pick<components["schemas"]["MatchAnalysis"], "idle_tc">) {
  return match.idle_tc.some(({ idle_s }) =>
    idle_s.evidence !== "unknown" && typeof idle_s.value === "number" && Number.isFinite(idle_s.value));
}
