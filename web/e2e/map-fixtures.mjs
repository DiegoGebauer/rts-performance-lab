// @ts-check
/** @typedef {import("../lib/api-types.ts").components["schemas"]} Schema */
/** @typedef {Schema["MapResponse"]} MapResponse */
/** @typedef {Schema["TacticalResponse"]} TacticalResponse */

/** @type {MapResponse["capabilities"][number]["id"][]} */
const spatialIds = ["map.terrain", "map.town_centers", "map.constructions", "map.fortifications", "map.initial_resources"];
/** @type {TacticalResponse["capabilities"][number]["id"][]} */
const tacticalIds = ["tactical.destinations", "tactical.contact", "tactical.review_suggestions", "tactical.windows", "tactical.building_links", "tactical.groups"];
const dimension = 32;
const origin = { engine_version: 1, build: 188329, save_version: 68.9, catalog_id: null };
/** @type {MapResponse} */
const gatedMap = {
  ...origin, engine: "spatial", configuration: "synthetic-spatial/1", status: "gated", reason: null,
  capabilities: spatialIds.map((id) => ({ id, state: "gated" })), limitations: [], data: {}, buildings: [],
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
  buildings: [
    { building_id: 70, name: "House", category: "house", name_source: "catalog" },
    { building_id: 117, name: "Stone Wall", category: "wall", name_source: "refdata" },
    { building_id: 79, name: "Watch Tower", category: "fortification", name_source: "refdata" },
  ],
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
  ({ seq, t_ms: seconds * 1000, player, action, point, group: "synthetic", evidence: "observed",
    target_id: null, target_class: null, signals: [], near_building: null, targets_initial_town_center: null });

/** @param {Schema["TacticalDestination"]} row @returns {Schema["TacticalDestination"]} */
const buildingLink = (row) => ({ ...row, target_id: 777, target_class: "enemy_military", signals: ["near_enemy_building"],
  near_building: { building_id: 70, distance_tiles: 5, evidence: "estimated", initial_town_center: false, seq: 3 } });
/** @param {Schema["TacticalDestination"]} row @returns {Schema["TacticalDestination"]} */
const withTargetClass = (row) => ({ ...row, target_class: "own", targets_initial_town_center: false });

/** @type {TacticalResponse} */
const tactical = {
  ...gatedTactical, status: "ok",
  capabilities: tacticalIds.map((id) => ({ id, state: "experimental" })),
  limitations: ["catalog_unavailable", "ordered_destinations_only"],
  data: {
    destinations: [
      { ...destination(10, 842, 1, "ATTACK_GROUND", [17, 14]), target_id: 501, target_class: "enemy_building", signals: ["hostile_target"], targets_initial_town_center: true,
        near_building: { building_id: 109, distance_tiles: 4, evidence: "estimated", initial_town_center: true, seq: null } },
      ...Array.from({ length: 2048 }, (_, i) => {
        const row = destination(20 + i, 1000 + Math.floor(i / 40), 1 + i % 2, "MOVE", [10 + i % 9, 8 + i % 4]);
        return row.seq === 20 ? buildingLink(row) : row;
      }),
      destination(2999, 1800, 2, "DE_ATTACK_MOVE", [13, 17]),
      destination(3000, 2280, 1, "PATROL", [15, 15]),
      withTargetClass(destination(3001, 2380, 2, "ORDER", [20, 18])),
      withTargetClass(destination(3002, 2400, 2, "MOVE", [18, 16])),
    ],
    contact: [
      { id: "synthetic-contact-1", seq: 3000, t_ms: 2280000, type: "contact_candidate", claim: "order_pattern",
        player: 1, start_ms: 2270000, end_ms: 2280000, point: [15, 15], order_seqs: [3000, 3001], evidence: "estimated",
        targets: [], contradicting: ["no_identified_hostile_target"], supporting: ["near_enemy_building"], zone: "forward" },
      { id: "synthetic-contact-2", seq: 2999, t_ms: 1800000, type: "contact_candidate", claim: "order_pattern",
        player: 1, start_ms: 1790000, end_ms: 1800000, point: [13, 17], order_seqs: [2999], evidence: "reconstructed",
        targets: [{ id: 777, target_class: "enemy_military" }], contradicting: [], supporting: ["near_enemy_building"], zone: "intermediate" },
    ],
    review_suggestions: Array.from({ length: 5 }, (_, i) => ({ id: `synthetic-review-${i + 1}`, seq: 3000, t_ms: 2100000 + i * 30000,
      rank: i + 1, claim: "review_suggestion", point: [15 + i, 15], players: [1, 2], from_ms: 2070000 + i * 30000,
      to_ms: 2130000 + i * 30000, order_seqs: [3000, 3001], reasons: ["rival_orders_nearby", "first_identified_target"], evidence: "estimated" })),
    windows: /** @type {const} */ (["early_aggression", "defensive_response", "reinforcement"]).map((type, i) => ({ id: `synthetic-window-${i + 1}`,
      seq: 2999 + i, t_ms: 1800000 + i * 100000, type, claim: "hypothesis", validation: "not_validated", player: 1,
      related_player: 2, start_ms: 1790000 + i * 100000, end_ms: 1810000 + i * 100000, point: [13 + i, 17 + i],
      order_seqs: [2999 + i], related_seqs: [3001], supporting: ["nearby_rival_orders"], contradicting: [], zone: "intermediate", evidence: "estimated" })),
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
  catalogChanged: "c3000000000000000000000000000009",
  semantic: "c3000000000000000000000000000010",
  stress: "c3000000000000000000000000000011",
  linksGated: "c3000000000000000000000000000012",
  contactGated: "c3000000000000000000000000000013",
  scenarioA: "c3000000000000000000000000000014",
  scenarioB: "c3000000000000000000000000000015",
  scenarioC: "c3000000000000000000000000000016",
};

/** @type {MapResponse} */
const semantic = {
  ...spatial,
  buildings: [...spatial.buildings,
    { building_id: 109, name: "Town Center", category: "town_center", name_source: "objects" },
    { building_id: 72, name: "Palisade Wall", category: "wall", name_source: "catalog" },
    { building_id: 64, name: "Gate (up.)", category: "gate", name_source: "catalog" },
    { building_id: 50, name: "Farm", category: "farm", name_source: "catalog" },
    { building_id: 9999, name: null, category: "unknown", name_source: "unknown" },
  ],
  data: {
    ...spatial.data,
    initial_resources: [...(spatial.data.initial_resources ?? []),
      { type: "wood", point: [17, 17], evidence: "reconstructed", side: null, side_evidence: "unknown" },
      { type: "gold", point: [15, 14], evidence: "reconstructed", side: null, side_evidence: "unknown" },
    ],
    constructions: [
      ...(spatial.data.constructions ?? []).map((row) => row.building_id === 117
        ? { ...row, point: /** @type {[number, number]} */ ([16, 19]), end: /** @type {[number, number]} */ ([19, 19]) } : row),
      { seq: 4, t_ms: 842_000, player: 1, building_id: 79, point: [17, 11], end: null, evidence: "observed" },
      { seq: 5, t_ms: 800_000, player: 1, building_id: 109, point: [9, 22], end: null, evidence: "observed" },
      { seq: 6, t_ms: 800_000, player: 1, building_id: 72, point: [2, 8], end: [16, 8], evidence: "observed" },
      { seq: 7, t_ms: 800_000, player: 1, building_id: 64, point: [17, 18], end: null, evidence: "observed" },
      { seq: 71, t_ms: 800_000, player: 1, building_id: 50, point: [15, 17], end: null, evidence: "observed" },
      { seq: 8, t_ms: 800_000, player: 2, building_id: 9999, point: [29, 23], end: null, evidence: "observed" },
    ],
  },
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
  [mapIds.catalogChanged]: {
    map: { ...spatial, status: "not_computed", reason: "catalog_changed", data: {}, buildings: [], limitations: [] },
    tactical: gatedTactical,
  },
  [mapIds.semantic]: { map: semantic, tactical: { ...tactical, data: { ...tactical.data, destinations: [
    ...(tactical.data.destinations ?? []),
    destination(3100, 1008, 1, "ORDER", [15, 16]),
    destination(3101, 1008, 2, "PATROL", [16, 17]),
    destination(3102, 1008, 1, "DE_ATTACK_MOVE", [17, 19]),
    destination(3103, 1008, 2, "ATTACK_GROUND", [19, 16]),
  ] } } },
  [mapIds.stress]: {
    map: { ...spatial, data: { ...spatial.data, fortifications: [], constructions: Array.from({ length: 500 }, (_, i) =>
      ({ seq: i + 1, t_ms: i * 7, player: 1 + i % 2, building_id: 70, point: [i % 32, i * 7 % 31],
        end: null, evidence: "observed" })) } },
    tactical: { ...tactical, data: { destinations: Array.from({ length: 5000 }, (_, i) =>
      destination(1000 + i, i / 5, 1 + i % 2, i % 2 ? "MOVE" : "ORDER", [i % 32, i * 13 % 31])) } },
  },
  [mapIds.linksGated]: { map: spatial, tactical: { ...tactical, capabilities: tactical.capabilities.map((capability) =>
    capability.id === "tactical.windows" || capability.id === "tactical.building_links" ? { ...capability, state: "gated" } : capability) } },
  [mapIds.contactGated]: { map: spatial, tactical: { ...tactical, capabilities: tactical.capabilities.map((capability) =>
    capability.id === "tactical.contact" ? { ...capability, state: "gated" }
      : capability.id === "tactical.windows" || capability.id === "tactical.building_links" ? { ...capability, state: "gated" } : capability) } },
};

/** @param {number} countContacts @param {number} countWindows @param {boolean} [long] */
function scenario(countContacts, countWindows, long = false) {
  const source = tactical.data;
  const sourceContacts = source.contact ?? [];
  const sourceWindows = source.windows ?? [];
  const contacts = Array.from({ length: countContacts }, (_, i) => ({ ...sourceContacts[i % sourceContacts.length],
    id: `scenario-contact-${i}`, start_ms: 240000 + Math.floor(i / 5) * (long ? 380000 : 1700) + i % 5 * 80,
    end_ms: 241000 + Math.floor(i / 5) * (long ? 380000 : 1700) + i % 5 * 80, t_ms: 241000 + Math.floor(i / 5) * (long ? 380000 : 1700) + i % 5 * 80 }));
  const windows = Array.from({ length: countWindows }, (_, i) => ({ ...sourceWindows[i % sourceWindows.length],
    id: `scenario-window-${i}`, start_ms: 300000 + Math.floor(i / 8) * (long ? 150000 : 2200) + i % 8 * 70,
    end_ms: 301000 + Math.floor(i / 8) * (long ? 150000 : 2200) + i % 8 * 70, t_ms: 301000 + Math.floor(i / 8) * (long ? 150000 : 2200) + i % 8 * 70 }));
  const destinations = long ? Array.from({ length: 3000 }, (_, i) => destination(4000 + i, Math.floor(i / 3000 * 3720), i % 2 + 1,
    i % 2 ? "MOVE" : "ORDER", [i % 32, Math.floor(i / 32) % 32])) : source.destinations;
  return { ...tactical, data: { ...source, contact: contacts, windows, destinations,
    review_suggestions: source.review_suggestions } };
}
cases[mapIds.scenarioA] = { map: spatial, tactical: scenario(8, 12) };
cases[mapIds.scenarioB] = { map: spatial, tactical: scenario(40, 60) };
cases[mapIds.scenarioC] = { map: spatial, tactical: scenario(40, 190, true) };

/** @param {string} id @param {"map" | "tactical"} endpoint */
export function engineFixture(id, endpoint) {
  return Object.hasOwn(cases, id) ? cases[id][endpoint] : endpoint === "map" ? gatedMap : gatedTactical;
}

