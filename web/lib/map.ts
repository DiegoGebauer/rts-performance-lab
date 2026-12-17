import type { components } from "./api-types";

type Schema = components["schemas"];
export type EngineResponse = Schema["MapResponse"] | Schema["TacticalResponse"];
export type Capability = Schema["EngineCapability"];
export const mapCapabilities = [
  "map.terrain", "map.town_centers", "map.constructions", "map.fortifications",
  "map.initial_resources", "tactical.destinations", "tactical.contact", "tactical.review_suggestions",
  "tactical.windows", "tactical.building_links",
] as const satisfies readonly Capability["id"][];
export type MapCapability = typeof mapCapabilities[number];
type VisibleCapability = { id: MapCapability; state: "enabled" | "experimental" };
export type Point = readonly [number, number];
export type Action = Schema["TacticalDestination"]["action"];
export const actions: readonly Action[] = ["MOVE", "ORDER", "PATROL", "DE_ATTACK_MOVE", "ATTACK_GROUND"];
const detailZoom = { intermediate: 2, detail: 4 } as const;
export type DetailLevel = "overview" | keyof typeof detailZoom;

export function detailLevel(zoom: number): DetailLevel {
  if (zoom >= detailZoom.detail) return "detail";
  return zoom >= detailZoom.intermediate ? "intermediate" : "overview";
}

export function presentActions(destinations: readonly { action: Action }[]) {
  const present = new Set(destinations.map(({ action }) => action));
  return actions.filter((action) => present.has(action));
}

export type OrderWindow = 60_000 | 300_000 | 0;
export type Viewport = { zoom: number; x: number; y: number };
export type Orientation = "isometric" | "top_down";
export type CellSize = 4 | 8 | 16;
export type Building = Schema["MapBuilding"];
export type BuildingCategory = Building["category"];
export const buildingGlyphs: Record<BuildingCategory, string> = {
  town_center: "T", economic: "E", military: "M", fortification: "F", wall: "W",
  gate: "G", farm: "F", house: "H", other: "•", unknown: "?",
};
// Formas que dibuja el lienzo antes de ×2; la clave de categorías las muestra junto a la letra.
export const buildingShapes: Record<BuildingCategory, string> = {
  town_center: "▣", economic: "◇", military: "△", fortification: "⛨", wall: "━",
  gate: "⊓", farm: "+", house: "▫", other: "□", unknown: "×",
};
export const initialViewport: Viewport = { zoom: 1, x: 0, y: 0 };

type Located<Row extends { point: Point | null }> = Row & { point: Point; key: string };
export type Marker =
  | (Located<Schema["MapTownCenter"]> & { layer: "map.town_centers" })
  | (Located<Schema["MapResource"]> & { layer: "map.initial_resources" })
  | (Located<Schema["MapConstruction"]> & { layer: "map.constructions" })
  | (Located<Schema["MapFortification"]> & { layer: "map.fortifications" })
  | (Located<Schema["TacticalDestination"]> & { layer: "tactical.destinations" });
type ResourceMarker = Extract<Marker, { layer: "map.initial_resources" }>;

export function readableResources<T extends { marker: ResourceMarker; screen: Point }>(
  resources: readonly T[], level: DetailLevel, width: number, height: number,
) {
  const occupied = new Map<string, Point>();
  const clusters = new Set<string>();
  const gap = level === "detail" ? 22 : level === "intermediate" ? 9 : 6;
  return resources.filter(({ marker, screen }) => {
    const [x, y] = [screen[0] * width, screen[1] * height];
    const column = Math.floor(x / gap), row = Math.floor(y / gap);
    const cluster = `${marker.type}/${Math.floor(marker.point[0] / 6)}/${Math.floor(marker.point[1] / 6)}`;
    if (level === "overview" && clusters.has(cluster)) return false;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const near = occupied.get(`${column + dx}/${row + dy}`);
      if (near && Math.hypot(x - near[0], y - near[1]) < gap) return false;
    }
    occupied.set(`${column}/${row}`, [x, y]);
    if (level === "overview") clusters.add(cluster);
    return true;
  });
}

export type OrderMarker = Extract<Marker, { seq: number }>;

export function visibleCapabilities(response: EngineResponse | undefined): VisibleCapability[] {
  return (response?.capabilities ?? []).filter((capability): capability is VisibleCapability =>
    (mapCapabilities as readonly string[]).includes(capability.id) &&
    (capability.state === "enabled" || capability.state === "experimental"));
}

export function orderInView(t: number, instant: number, window: OrderWindow = 0) {
  return t <= instant && (window === 0 || t >= instant - window);
}

// Normalized coordinates preserve the 4:3 diamond when displayed on a 4:3 canvas.
const padding = 0.04;
const span = 1 - 2 * padding;

export function project([x, y]: Point, dimension: number, view = initialViewport, orientation: Orientation = "isometric"): Point {
  const u = orientation === "top_down" ? x / dimension - 0.5 : (x + y) / (2 * dimension) - 0.5;
  const v = orientation === "top_down" ? y / dimension - 0.5 : (y - x) / (2 * dimension);
  return [0.5 + view.x + u * span * view.zoom, 0.5 + view.y + v * span * view.zoom];
}

export function unproject([x, y]: Point, dimension: number, view = initialViewport, orientation: Orientation = "isometric"): Point {
  const u = dimension * (x - 0.5 - view.x) / (span * view.zoom);
  const v = dimension * (y - 0.5 - view.y) / (span * view.zoom);
  return orientation === "top_down" ? [dimension / 2 + u, dimension / 2 + v]
    : [dimension / 2 + u - v, dimension / 2 + u + v];
}

export function moveViewport(view: Viewport, zoom: number, dx = 0, dy = 0): Viewport {
  const scale = Math.min(8, Math.max(1, zoom));
  if (scale === 1) return initialViewport;
  const limit = (scale - 1) / 2;
  const bound = (value: number) => Math.min(limit, Math.max(-limit, value));
  return { zoom: scale, x: bound(view.x * scale / view.zoom + dx), y: bound(view.y * scale / view.zoom + dy) };
}

export function nearestMarker<T extends { screen: Point; screenEnd?: Point }>(
  markers: readonly T[], [x, y]: Point, width: number, height: number, radius = 10,
): T | undefined {
  let nearest: T | undefined;
  let distance = radius * radius;
  for (const marker of markers) {
    const dx = (x - marker.screen[0]) * width, dy = (y - marker.screen[1]) * height;
    let d = dx ** 2 + dy ** 2;
    if (marker.screenEnd) {
      const sx = (marker.screenEnd[0] - marker.screen[0]) * width;
      const sy = (marker.screenEnd[1] - marker.screen[1]) * height;
      const length = sx ** 2 + sy ** 2;
      if (length > 0) {
        const along = Math.max(0, Math.min(1, (dx * sx + dy * sy) / length));
        d = (dx - along * sx) ** 2 + (dy - along * sy) ** 2;
      }
    }
    if (d < distance || (d === distance && (!nearest || !marker.screenEnd))) {
      nearest = marker;
      distance = d;
    }
  }
  return nearest;
}

export function orderDensity(destinations: readonly { point: Point; player: number }[], size: CellSize) {
  const cells = new Map<string, { x: number; y: number; orders: Map<number, number> }>();
  let peak = 0;
  for (const { point, player } of destinations) {
    const x = Math.floor(point[0] / size) * size, y = Math.floor(point[1] / size) * size;
    const key = `${x},${y}`;
    let cell = cells.get(key);
    if (!cell) {
      cell = { x, y, orders: new Map() };
      cells.set(key, cell);
    }
    const count = (cell.orders.get(player) ?? 0) + 1;
    cell.orders.set(player, count);
    peak = Math.max(peak, count);
  }
  return { cells: [...cells.values()], peak };
}

export function probableWater(terrain: Schema["MapTerrain"], resources: readonly Schema["MapResource"][]) {
  const ids = new Set<number>();
  const size = terrain.dimension;
  for (const { type, point: [x, y] } of resources) {
    if (type === "fish" && x >= 0 && x < size && y >= 0 && y < size) {
      const id = terrain.terrain[Math.floor(y) * size + Math.floor(x)];
      if (id !== undefined) ids.add(id);
    }
  }
  return ids;
}

export function locateRows<L extends Marker["layer"], R extends { point: Point | null }>(
  layer: L, rows: readonly R[] | null,
) {
  return (rows ?? []).flatMap((row, index) => row.point === null ? [] :
    [{ ...row, layer, point: row.point, key: layer + "/" + index }]);
}

type Tactical = Schema["TacticalData"];
export type TacticalMoment =
  | { kind: "review"; row: NonNullable<Tactical["review_suggestions"]>[number] }
  | { kind: "contact"; row: NonNullable<Tactical["contact"]>[number] }
  | { kind: "window"; row: NonNullable<Tactical["windows"]>[number] };

export type MomentCluster = { time: number; moments: TacticalMoment[] };

/** Keep review pins separately clickable while spreading close timestamps over the track. */
export function spreadMarks(times: readonly number[], duration: number, widthPx: number, minGapPx: number) {
  const width = Math.max(0, widthPx);
  const positions = times.map((time) => Math.min(width, Math.max(0, duration > 0 ? time / duration * width : 0)));
  if (positions.length < 2 || width === 0) return positions;
  const gap = Math.min(Math.max(0, minGapPx), width / (positions.length - 1));
  const placed = [...positions];
  for (let i = 1; i < placed.length; i++) placed[i] = Math.max(placed[i], placed[i - 1] + gap);
  if (placed.at(-1)! > width) {
    placed[placed.length - 1] = width;
    for (let i = placed.length - 2; i >= 0; i--) placed[i] = Math.min(placed[i], placed[i + 1] - gap);
  }
  return placed;
}

/** Group non-review events into fixed time buckets; review moments remain individually selectable. */
export function clusterMoments(rows: readonly TacticalMoment[], duration: number, buckets: number): MomentCluster[] {
  const count = Math.max(1, Math.floor(buckets));
  const span = Math.max(1, duration);
  const groups = new Map<string, MomentCluster>();
  for (const moment of rows) {
    const time = moment.kind === "review" ? moment.row.t_ms : moment.row.start_ms;
    const bucket = moment.kind === "review" ? `review/${moment.row.id}` : `${moment.kind}/bucket/${Math.min(count - 1, Math.max(0, Math.floor(time / span * count)))}`;
    const group = groups.get(bucket);
    if (group) group.moments.push(moment);
    else groups.set(bucket, { time, moments: [moment] });
  }
  return [...groups.values()].map((group) => ({ ...group, moments: group.moments.sort((a, b) => momentTime(a) - momentTime(b)) }))
    .sort((a, b) => a.time - b.time || momentKey(a.moments[0]).localeCompare(momentKey(b.moments[0])));
}

function momentTime(moment: TacticalMoment) { return moment.kind === "review" ? moment.row.t_ms : moment.row.start_ms; }
function momentKey(moment: TacticalMoment) { return `${moment.kind}/${moment.row.id}`; }

export function advanceReplay(time: number, elapsedMs: number, speed: number, duration: number) {
  return Math.min(Math.max(0, duration), Math.max(0, time) + Math.max(0, elapsedMs) * speed);
}
export function seekReplay(time: number, delta: number, duration: number) { return Math.min(duration, Math.max(0, time + delta)); }
export function nextReviewTime(times: readonly number[], instant: number, direction: -1 | 1) {
  const sorted = [...times].sort((a, b) => a - b);
  return direction > 0 ? sorted.find((time) => time > instant) : sorted.filter((time) => time < instant).at(-1);
}

export function momentsInView(data: Tactical | null | undefined, instant: number, window: OrderWindow,
  hiddenPlayers: ReadonlySet<number> = new Set()) {
  const expanded = (start: number, end: number) => window === 0
    ? start <= instant && instant <= end : start <= instant + window && end >= instant - window;
  return {
    contact: (data?.contact ?? []).filter((row) => !hiddenPlayers.has(row.player) && expanded(row.start_ms, row.end_ms)),
    reviews: (data?.review_suggestions ?? []).slice(0, 5).filter((row) => row.players.some((player) => !hiddenPlayers.has(player))),
    windows: (data?.windows ?? []).filter((row) => !hiddenPlayers.has(row.player) && row.start_ms <= instant && row.end_ms >= instant),
  };
}

export function timelineRows(data: Tactical | null | undefined, hiddenPlayers: ReadonlySet<number> = new Set()) {
  return [
    ...(data?.review_suggestions ?? []).slice(0, 5).filter((row) => row.players.some((player) => !hiddenPlayers.has(player)))
      .map((row) => ({ kind: "review" as const, row, time: row.t_ms })),
    ...(data?.contact ?? []).filter((row) => !hiddenPlayers.has(row.player)).map((row) => ({ kind: "contact" as const, row, time: row.start_ms })),
    ...(data?.windows ?? []).filter((row) => !hiddenPlayers.has(row.player)).map((row) => ({ kind: "window" as const, row, time: row.start_ms })),
  ].sort((a, b) => a.time - b.time);
}

export function relatedOrders(destinations: readonly Schema["TacticalDestination"][] | null | undefined,
  selected: Schema["MapConstruction"] | Schema["MapFortification"] | Schema["MapTownCenter"], rival: number,
  hiddenPlayers: ReadonlySet<number> = new Set()) {
  const orders = (destinations ?? []).filter((order) => !hiddenPlayers.has(order.player));
  const buildingSeq = "seq" in selected ? selected.seq : null;
  const initialTownCenter = "player" in selected && !("seq" in selected);
  const targeted = initialTownCenter ? orders.filter((order) => order.player === rival && order.targets_initial_town_center === true) : [];
  const nearby = orders.filter((order) => order.near_building !== null && order.player === rival &&
    order.near_building.distance_tiles <= 10 &&
    (initialTownCenter ? order.near_building.initial_town_center : order.near_building.seq === buildingSeq));
  return { targeted, nearby };
}

