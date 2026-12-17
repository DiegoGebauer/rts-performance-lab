import assert from "node:assert/strict";
import test from "node:test";
import type { components } from "./api-types";
import { townCenterOrdersByAge } from "./town-center-orders.ts";

type Event = components["schemas"]["TimelineEvent"];
const event = (player: number, age: Event["age"], kind: Event["kind"] = "build",
  what: string | null = "Town Center", evidence: Event["evidence"] = "observed"): Event =>
  ({ player, age, kind, what, evidence, t_s: 60 });

test("counts observed Town Center construction orders by player and age only for a complete validated history", () => {
  const events = [event(1, "Dark Age"), event(1, "Castle Age"), event(2, "Feudal Age"),
    event(1, "Imperial Age", "build", "Town Center", "estimated"), event(1, "Feudal Age", "research")];
  const result = townCenterOrdersByAge(events, true, true);
  assert.deepEqual([...result.get(1)!], [["Dark Age", 1], ["Castle Age", 1]]);
  assert.deepEqual([...result.get(2)!], [["Feudal Age", 1]]);
  assert.equal(townCenterOrdersByAge(events, false, true).size, 0);
  assert.equal(townCenterOrdersByAge(events, true, false).size, 0);
});
