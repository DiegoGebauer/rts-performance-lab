import type { components } from "./api-types";

type Schema = components["schemas"];

export function townCenterOrdersByAge(
  timeline: readonly Schema["TimelineEvent"][], complete: boolean, headerValidated: boolean,
) {
  const counts = new Map<number, Map<Schema["AgeUp"]["age"], number>>();
  if (complete && headerValidated) {
    for (const event of timeline) {
      if (event.kind === "build" && event.what === "Town Center" && event.evidence === "observed") {
        let byAge = counts.get(event.player);
        if (!byAge) {
          byAge = new Map();
          counts.set(event.player, byAge);
        }
        byAge.set(event.age, (byAge.get(event.age) ?? 0) + 1);
      }
    }
  }
  return counts;
}
