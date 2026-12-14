// @ts-check
/** @typedef {import("../lib/api-types.ts").components["schemas"]} Schema */
/** @typedef {Schema["MapResponse"]} MapResponse */
/** @typedef {Schema["TacticalResponse"]} TacticalResponse */

/** @type {MapResponse["capabilities"][number]["id"][]} */
const spatialIds = ["map.terrain", "map.town_centers", "map.constructions", "map.fortifications", "map.initial_resources"];
/** @type {TacticalResponse["capabilities"][number]["id"][]} */
const tacticalIds = ["tactical.destinations", "tactical.contact", "tactical.review_suggestions", "tactical.groups"];
const dimension = 32;
const origin = { engine_version: 1, build: 188329, save_version: 68.9, catalog_id: null };
/** @type {MapResponse} */
const gatedMap = {
  ...origin, engine: "spatial", configuration: "synthetic-spatial/1", status: "gated", reason: null,
  capabilities: spatialIds.map((id) => ({ id, state: "gated" })), limitations: [], data: {},
};
/** @type {TacticalResponse} */
const gatedTactical = {
  ...origin, engine: "tactical", configuration: "synthetic-tactical/1", status: "gated", reason: null,
  capabilities: tacticalIds.map((id) => ({ id, state: "gated" })), limitations: [], data: {},
};

/** @type {MapResponse} */
const spatial = {
  ...gatedMap, status: "ok", catalog_id: "synthetic-catalog",
  capabilities: spatialIds.map((id) => ({ id, state: "experimental" })),
  limitations: ["effective_range_unknown", "initial_resources_only"],
  data: {
    terrain: { dimension, evidence: "reconstructed",
      terrain: Array.from({ length: dimension ** 2 }, (_, index) => index % dimension < 7 ? 4 : Math.floor(index / 80) % 4),
      elevation: Array.from({ length: dimension ** 2 }, (_, index) => Math.floor(index / 160)),
    },
    town_centers: [
      { player: 1, point: [10, 12], evidence: "reconstructed" },
      { player: 2, point: [24, 20], evidence: "reconstructed" },
    ],
    initial_resources: [
      { type: "fish", point: [4, 19], evidence: "reconstructed", side: null, side_evidence: "unknown" },
      { type: "gold", point: [20, 14], evidence: "reconstructed", side: "a", side_evidence: "estimated" },
      { type: "wood", point: [17, 16], evidence: "reconstructed", side: null, side_evidence: "unknown" },
      { type: "relic", point: [28, 13], evidence: "reconstructed", side: null, side_evidence: "unknown" },
    ],
    constructions: [
      { seq: 2, t_ms: 120_000, player: 1, building_id: 70, point: [11, 15], end: null, evidence: "observed" },
      { seq: 3, t_ms: 360_000, player: 2, building_id: 117, point: [21, 21], end: [23, 22], evidence: "observed" },
    ],
    fortifications: [
      { seq: 4, t_ms: 842_000, player: 1, building_id: 79, point: [17, 11], repeat_seqs: [],
        nominal: { range: 8, min_range: 1, evidence: "reconstructed" }, effective_range: null, evidence: "observed" },
    ],
  },
};

/**
 * @param {number} seq
 * @param {number} seconds
 * @param {number} player
 * @param {Schema["TacticalDestination"]["action"]} action
 * @param {Schema["TacticalDestination"]["point"]} point
 * @returns {Schema["TacticalDestination"]}
 */
const destination = (seq, seconds, player, action, point) =>
  ({ seq, t_ms: seconds * 1000, player, action, point, group: "synthetic", evidence: "observed" });

/** @type {TacticalResponse} */
const tactical = {
  ...gatedTactical, status: "ok",
  capabilities: tacticalIds.map((id) => ({ id, state: "experimental" })),
  limitations: ["ordered_destinations_only"],
  data: {
    destinations: [
      destination(10, 842, 1, "ATTACK_GROUND", [17, 14]),
      ...Array.from({ length: 2048 }, (_, i) =>
        destination(20 + i, 1000 + Math.floor(i / 40), 1 + i % 2, "MOVE", [10 + i % 9, 8 + i % 4])),
      destination(2999, 1800, 2, "DE_ATTACK_MOVE", [13, 17]),
      destination(3000, 2280, 1, "PATROL", [15, 15]),
      destination(3001, 2380, 2, "ORDER", [20, 18]),
      destination(3002, 2400, 1, "MOVE", [18, 16]),
    ],
    contact: [{ id: "synthetic-contact", seq: 3000, t_ms: 2280000, type: "contact_candidate", claim: "order_pattern",
      player: 1, start_ms: 2270000, end_ms: 2280000, point: [15, 15], order_seqs: [3000], evidence: "estimated" }],
    review_suggestions: [{ id: "synthetic-suggestion", seq: 3000, t_ms: 2280000, rank: 1, claim: "review_suggestion",
      point: [15, 15], players: [1, 2], from_ms: 2270000, to_ms: 2280000, order_seqs: [3000],
      reasons: ["rival_orders_nearby"], evidence: "estimated" }],
    groups: [{ id: "synthetic-group", player: 1, first_seq: 3000, first_ms: 2280000, last_seq: 3002,
      last_ms: 2400000, members: [], last_members: [], evidence: "reconstructed" }],
  },
};

export const mapIds = {
  complete: "c3000000000000000000000000000001",
  partial: "c3000000000000000000000000000002",
  reupload: "c3000000000000000000000000000003",
  disabled: "c3000000000000000000000000000004",
  unsupported: "c3000000000000000000000000000005",
  failed: "c3000000000000000000000000000006",
  requestError: "c3000000000000000000000000000007",
  gatedStatus: "c3000000000000000000000000000008",
};

/** @type {Record<string, { map: MapResponse | null; tactical: TacticalResponse | null }>} */
const cases = {
  [mapIds.complete]: { map: spatial, tactical },
  [mapIds.partial]: {
    map: { ...spatial, capabilities: spatial.capabilities.map((capability) => ({
      ...capability, state: capability.id === "map.terrain" ? "gated" : "enabled",
    })), data: { ...spatial.data, town_centers: null, fortifications: [], constructions: [
      { seq: 7, t_ms: 360_000, player: 2, building_id: null, point: null, end: null, evidence: "observed" },
    ] } },
    tactical: { ...tactical, capabilities: [{ id: "tactical.destinations", state: "enabled" }],
      data: { destinations: [destination(93, 2400, 1, "MOVE", null), destination(94, 2401, 2, "ORDER", [19, 15])] } },
  },
  [mapIds.reupload]: {
    map: { ...spatial, status: "not_computed", reason: "reupload_required", catalog_id: null, data: {}, limitations: [] },
    tactical: gatedTactical,
  },
  [mapIds.disabled]: {
    map: gatedMap,
    tactical: { ...tactical, status: "not_computed", reason: "engines_disabled", data: {}, limitations: [] },
  },
  [mapIds.unsupported]: {
    map: { ...spatial, status: "unsupported", reason: "base_unknown", catalog_id: null, data: {}, limitations: ["catalog_unavailable"] },
    tactical,
  },
  [mapIds.failed]: {
    map: spatial, tactical: { ...tactical, status: "failed", reason: "engine_timeout", data: {}, limitations: [] },
  },
  [mapIds.requestError]: { map: spatial, tactical: null },
  [mapIds.gatedStatus]: { map: { ...spatial, status: "gated", data: {} }, tactical: gatedTactical },
};

/** @param {string} id @param {"map" | "tactical"} endpoint */
export function engineFixture(id, endpoint) {
  return Object.hasOwn(cases, id) ? cases[id][endpoint] : endpoint === "map" ? gatedMap : gatedTactical;
}

