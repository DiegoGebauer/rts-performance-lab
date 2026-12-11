import assert from "node:assert/strict";
import { test } from "node:test";
import { resolvePair } from "./comparison-pair.ts";

const players = [{ id: 1 }, { id: 2 }, { id: 3 }];

test("a comparison requires two distinct participants or a confirmed duel", () => {
  assert.deepEqual(resolvePair(players.slice(0, 2), null, true), players.slice(0, 2));
  assert.deepEqual(resolvePair(players, [3, 1], false), [players[2], players[0]]);
  assert.equal(resolvePair(players, null, true), null);
  assert.equal(resolvePair(players.slice(0, 2), null, false), null);
  assert.equal(resolvePair(players, [1, 1], false), null);
  assert.equal(resolvePair(players, [1, 12], false), null);
});
