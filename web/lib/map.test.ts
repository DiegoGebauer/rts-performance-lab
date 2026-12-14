import assert from "node:assert/strict";
import test from "node:test";
import type { components } from "./api-types";
import {
  initialViewport, moveViewport, nearestMarker, orderDensity, orderInView, probableWater, project, unproject, visibleCapabilities,
} from "./map.ts";
import { mapLimitationMessage, mapReasonMessage } from "./messages/en.ts";

type Schema = components["schemas"];

test("the diamond preserves compass orientation and projection is invertible when zoomed and panned", () => {
  assert.deepEqual(project([16, 16], 32), [0.5, 0.5]);
  assert.ok(project([32, 0], 32)[1] < project([0, 32], 32)[1]);
  assert.ok(project([0, 0], 32)[0] < project([32, 32], 32)[0]);
  const view = moveViewport(initialViewport, 4, -0.3, 0.2);
  const [x, y] = unproject(project([7.5, 18.25], 32, view), 32, view);
  assert.ok(Math.abs(x - 7.5) < 1e-9 && Math.abs(y - 18.25) < 1e-9);
  assert.equal(moveViewport(view, 16).zoom, 8);
  assert.deepEqual(moveViewport(view, 0.5, 9, -9), initialViewport);
});

test("time filtering includes both window boundaries and excludes future orders", () => {
  assert.equal(orderInView(540_000, 600_000, 60_000), true);
  assert.equal(orderInView(539_999, 600_000, 60_000), false);
  assert.equal(orderInView(539_999, 600_000, 300_000), true);
  assert.equal(orderInView(600_000, 600_000, 60_000), true);
  assert.equal(orderInView(600_001, 600_000, 300_000), false);
  assert.equal(orderInView(0, 600_000), true);
});

test("top-down places X to the right and Y down and inverts zoom and pan", () => {
  const view = moveViewport(initialViewport, 4, 0.2, -0.3);
  const point = [7.5, 18.25] as const;
  const [u, v] = project(point, 32, view, "top_down");
  assert.ok(project([8, point[1]], 32, view, "top_down")[0] > u);
  assert.ok(project([point[0], 19], 32, view, "top_down")[1] > v);
  const [x, y] = unproject([u, v], 32, view, "top_down");
  assert.ok(Math.abs(x - point[0]) < 1e-9 && Math.abs(y - point[1]) < 1e-9);
});

test("hit testing uses CSS pixel distance and selects the nearest marker", () => {
  const farther = { screen: [0.52, 0.5] as const };
  const nearer = { screen: [0.5, 0.52] as const };
  assert.equal(nearestMarker([farther, nearer], [0.5, 0.5], 400, 300), nearer);
  assert.equal(nearestMarker([farther, nearer], [0, 0], 400, 300), undefined);
  assert.equal(nearestMarker([farther], [0.5, 0.5], 800, 600), undefined);
  const wall = { screen: [-0.3, 0.5] as const, screenEnd: [0.7, 0.5] as const };
  assert.equal(nearestMarker([wall, nearer], [0.5, 0.5], 400, 300), wall);
  assert.equal(nearestMarker([wall], [0.8, 0.5], 400, 300), undefined);
});

test("densities keep each player's ordered destinations in the shared geographic cell", () => {
  const orders = [
    { point: [8, 12] as const, player: 1 }, { point: [15, 9] as const, player: 1 },
    { point: [15, 15] as const, player: 2 }, { point: [16, 15] as const, player: 2 },
  ];
  const { cells, peak } = orderDensity(orders, 8);
  assert.equal(peak, 2);
  assert.deepEqual(cells, [
    { x: 8, y: 8, orders: new Map([[1, 2], [2, 1]]) },
    { x: 16, y: 8, orders: new Map([[2, 1]]) },
  ]);
});

test("water uses the terrain ID under in-bounds initial fish and ignores their side", () => {
  const terrain: Schema["MapTerrain"] = { dimension: 3, elevation: [], terrain: [1, 2, 3, 4, 5, 6, 2, 8, 9],
    evidence: "reconstructed" };
  const resource = (point: [number, number], type: Schema["MapResource"]["type"] = "fish"): Schema["MapResource"] =>
    ({ point, type, evidence: "reconstructed", side: "a", side_evidence: "estimated" });
  assert.deepEqual([...probableWater(terrain, [resource([1.6, 0.4]), resource([0, 2]), resource([3, 0]),
    resource([-0.1, 0]), resource([0, 1], "relic"), resource([2, 1])])], [2, 6]);
  assert.equal(probableWater(terrain, []).size, 0);
});

test("the capability filter ignores gated layers and later PI capabilities regardless of status", () => {
  const tactical: Schema["TacticalResponse"] = {
    engine: "tactical", engine_version: 1, configuration: "synthetic", build: null, save_version: null, catalog_id: null,
    status: "failed", reason: "engine_timeout", limitations: [], data: {},
    capabilities: [{ id: "tactical.contact", state: "enabled" }, { id: "tactical.destinations", state: "gated" }],
  };
  assert.deepEqual(visibleCapabilities(tactical), []);
  const destinations = { id: "tactical.destinations", state: "experimental" } as const;
  assert.deepEqual(visibleCapabilities({ ...tactical, capabilities: [...tactical.capabilities.slice(0, 1), destinations] }), [destinations]);
  assert.deepEqual(visibleCapabilities({ ...tactical, capabilities: [{ ...destinations, state: "enabled" }] }), [
    { ...destinations, state: "enabled" },
  ]);
});

test("unknown reason and limitation codes have generic copy", () => {
  assert.equal(mapReasonMessage("unknown_reason"), "The reason is unknown.");
  assert.equal(mapLimitationMessage("unknown_limitation"), "The engine reports an additional limitation.");
});

test("a missing catalog reads as a gap for the map and as design for tactical", () => {
  assert.equal(mapLimitationMessage("catalog_unavailable", "spatial"), "A compatible catalog is unavailable.");
  assert.equal(mapLimitationMessage("catalog_unavailable", "tactical"),
    "Tactical destinations run without a game catalog by design.");
  assert.equal(mapLimitationMessage("ordered_destinations_only", "tactical"), "Destinations come from recorded orders.");
});

