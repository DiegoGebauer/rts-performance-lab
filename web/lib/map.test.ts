import assert from "node:assert/strict";
import test from "node:test";
import type { components } from "./api-types";
import {
  detailLevel, presentActions, readableResources, type Marker, initialViewport, moveViewport, nearestMarker, momentsInView, orderDensity, orderInView, probableWater, project, relatedOrders, timelineRows, unproject, visibleCapabilities, clusterMoments, advanceReplay, seekReplay, nextReviewTime, spreadMarks,
} from "./map.ts";
import { mapLimitationMessage, mapReasonMessage, mapText } from "./messages/en.ts";

type Schema = components["schemas"];

test("moment buckets group bursts while review moments remain individual and ordering is stable", () => {
  const rows = [
    { kind: "contact", row: { id: "c1", start_ms: 100, end_ms: 200 } },
    { kind: "contact", row: { id: "c2", start_ms: 110, end_ms: 210 } },
    { kind: "review", row: { id: "r1", t_ms: 115 } },
  ] as unknown as Parameters<typeof clusterMoments>[0];
  const groups = clusterMoments(rows, 10_000, 10);
  assert.deepEqual(groups.map(({ moments }) => moments.length), [2, 1]);
  assert.deepEqual(clusterMoments([], 10, 2), []);
  assert.equal(clusterMoments([rows[0]], 10, 1).length, 1);
});

test("moment clustering respects bucket edges and never merges moment types", () => {
  const rows = [
    { kind: "contact", row: { id: "c-edge-left", start_ms: 99 } },
    { kind: "contact", row: { id: "c-edge-right", start_ms: 100 } },
    { kind: "window", row: { id: "w-edge-right", start_ms: 100 } },
    { kind: "contact", row: { id: "c-same", start_ms: 101 } },
  ] as unknown as Parameters<typeof clusterMoments>[0];
  const groups = clusterMoments(rows, 200, 2);
  assert.deepEqual(groups.map(({ moments }) => moments.map(({ kind, row }) => `${kind}/${row.id}`)), [
    ["contact/c-edge-left"], ["contact/c-edge-right", "contact/c-same"], ["window/w-edge-right"],
  ]);
});

test("replay clock advances by measured time, clamps seeks and selects neighboring review times", () => {
  assert.equal(advanceReplay(1000, 500, 4, 3000), 3000);
  assert.equal(advanceReplay(0, 250, 2, 3000), 500);
  assert.equal(seekReplay(10_000, -30_000, 20_000), 0);
  assert.equal(seekReplay(10_000, 30_000, 20_000), 20_000);
  assert.equal(nextReviewTime([100, 300, 200], 200, 1), 300);
  assert.equal(nextReviewTime([100, 300, 200], 200, -1), 100);
  assert.equal(nextReviewTime([100, 300], 100, -1), undefined);
  assert.equal(nextReviewTime([100, 300], 300, 1), undefined);
  assert.equal(advanceReplay(2900, 500, 8, 3000), 3000);
  assert.equal(seekReplay(3000, 30_000, 3000), 3000);
});

test("review marks spread in order, stay in bounds, and retain real-time positions when possible", () => {
  assert.deepEqual(spreadMarks([50, 51, 52, 53, 54], 100, 300, 29), [150, 179, 208, 237, 266]);
  assert.deepEqual(spreadMarks([0, 100], 100, 100, 29), [0, 100]);
  assert.deepEqual(spreadMarks([10, 10, 10, 10, 10], 100, 80, 29), [0, 20, 40, 60, 80]);
});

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
  assert.deepEqual(visibleCapabilities(tactical), [{ id: "tactical.contact", state: "enabled" }]);
  const destinations = { id: "tactical.destinations", state: "experimental" } as const;
  assert.deepEqual(visibleCapabilities({ ...tactical, capabilities: [...tactical.capabilities, destinations] }), [
    { id: "tactical.contact", state: "enabled" }, destinations,
  ]);
  assert.deepEqual(visibleCapabilities({ ...tactical, capabilities: [{ id: "tactical.contact", state: "gated" }, { ...destinations, state: "enabled" }] }), [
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

test("tactical moments filter by time, keep review moments, and handle null blocks", () => {
  const review = { id: "r", rank: 1, t_ms: 100, from_ms: 50, to_ms: 150, point: [1, 1], players: [1],
    order_seqs: [1], reasons: ["rival_orders_nearby"], evidence: "estimated", seq: 1, claim: "review_suggestion" };
  const contact = { id: "c", start_ms: 100, end_ms: 200, point: [2, 2], player: 1, order_seqs: [], supporting: [],
    contradicting: [], targets: [], evidence: "estimated", seq: 1, t_ms: 200, claim: "order_pattern", type: "contact_candidate", zone: null };
  const hypothesis = { id: "w", start_ms: 90, end_ms: 110, point: [3, 3], player: 1, related_player: null,
    order_seqs: [], related_seqs: [], supporting: [], contradicting: [], evidence: "estimated", seq: 1, t_ms: 100,
    claim: "hypothesis", validation: "not_validated", type: "reinforcement", zone: null };
  const data = { review_suggestions: [review], contact: [contact], windows: [hypothesis] } as unknown as Schema["TacticalData"];
  assert.equal(momentsInView(null, 100, 0).reviews.length, 0);
  assert.equal(momentsInView(data, 50, 0).reviews.length, 1);
  assert.equal(momentsInView(data, 50, 0).contact.length, 0);
  assert.equal(momentsInView(data, 100, 0).contact.length, 1);
  assert.equal(momentsInView(data, 80, 60_000).contact.length, 1);
  assert.equal(momentsInView(data, 80, 0).windows.length, 0);
  assert.equal(momentsInView(data, 100, 0, new Set([1])).reviews.length, 0);
  assert.deepEqual(timelineRows(data).map(({ kind }) => kind), ["window", "review", "contact"]);
  assert.deepEqual(timelineRows(data, new Set([1])), []);
  assert.deepEqual(timelineRows(null), []);
});

test("building order links use target ids only for an initial town center and isolate rival orders", () => {
  const tc: Schema["MapTownCenter"] = { player: 2, point: [1, 1], evidence: "reconstructed" };
  const construction: Schema["MapConstruction"] = { seq: 7, t_ms: 1, player: 2, building_id: 70,
    point: [2, 2], end: null, evidence: "observed" };
  const order = (seq: number, player: number, targeted: boolean, near: Schema["TacticalNearBuilding"] | null) => ({
    seq, player, t_ms: 1, action: "ORDER", point: null, group: "x", evidence: "observed", target_id: null,
    target_class: null, signals: [], targets_initial_town_center: targeted, near_building: near,
  }) as Schema["TacticalDestination"];
  const nearTc: Schema["TacticalNearBuilding"] = { building_id: 109, distance_tiles: 4, evidence: "estimated", initial_town_center: true, seq: null };
  const nearBuild: Schema["TacticalNearBuilding"] = { building_id: 70, distance_tiles: 4, evidence: "estimated", initial_town_center: false, seq: 7 };
  const farBuild = { ...nearBuild, distance_tiles: 11 };
  const orders = [order(1, 1, true, nearTc), order(2, 2, true, nearTc), order(3, 1, false, nearBuild), order(4, 1, false, farBuild)];
  assert.deepEqual(relatedOrders(null, tc, 1), { targeted: [], nearby: [] });
  assert.deepEqual(relatedOrders(orders, tc, 1), { targeted: [orders[0]], nearby: [orders[0]] });
  assert.deepEqual(relatedOrders(orders, construction, 1), { targeted: [], nearby: [orders[2]] });
  assert.deepEqual(relatedOrders(orders, tc, 1, new Set([1])), { targeted: [], nearby: [] });
});

test("new map copy avoids prohibited claims outside the explicitly approved limitation", () => {
  const copy = [mapText.tacticalText, mapText.layer, mapText.layerNote, mapText.buildingOrderNote];
  const strings = (value: unknown): string[] => typeof value === "string" ? [value]
    : typeof value === "object" && value !== null ? Object.values(value).flatMap(strings) : [];
  const allowed = new Set([mapText.tacticalText.fixedNote]);
  const forbidden = /combat|battle|fight|kill|casualt|damage|destroy|won|lost|victory|defeat/i;
  assert.deepEqual(strings(copy).filter((value) => forbidden.test(value) && !allowed.has(value)), []);
});


test("semantic zoom changes level at the exact presentation thresholds", () => {
  assert.equal(detailLevel(1), "overview");
  assert.equal(detailLevel(1.999), "overview");
  assert.equal(detailLevel(2), "intermediate");
  assert.equal(detailLevel(3.999), "intermediate");
  assert.equal(detailLevel(4), "detail");
  assert.equal(detailLevel(8), "detail");
});

test("the action key lists each present action once in legend order", () => {
  const present = presentActions([{ action: "ATTACK_GROUND" }, { action: "MOVE" }, { action: "MOVE" }, { action: "PATROL" }]);
  assert.deepEqual(present.map((action) => mapText.action[action]), ["Move", "Patrol", "Attack ground"]);
  assert.deepEqual(presentActions([]), []);
});

test("resource clusters preserve types at overview and omit overlapping marks at detail", () => {
  type Resource = Extract<Marker, { layer: "map.initial_resources" }>;
  const resource = (key: string, type: Resource["type"], x: number, screenX: number) => ({
    marker: { layer: "map.initial_resources", key, point: [x, 12], type,
      evidence: "reconstructed", side: null, side_evidence: "unknown" } satisfies Resource,
    screen: [screenX, 0.5] as const,
  });
  const rows = [resource("a", "gold", 12, 0.26), resource("b", "gold", 13, 0.30), resource("c", "stone", 13, 0.33)];
  assert.deepEqual(readableResources(rows, "overview", 400, 400).map(({ marker }) => marker.key), ["a", "c"]);
  assert.equal(readableResources(rows, "intermediate", 400, 400).length, 3);
  assert.deepEqual(readableResources(rows, "detail", 400, 400).map(({ marker }) => marker.key), ["a", "c"]);
});
