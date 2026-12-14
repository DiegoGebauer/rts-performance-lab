import type { components } from "./api-types";

type Schema = components["schemas"];
export type EngineResponse = Schema["MapResponse"] | Schema["TacticalResponse"];
export type Capability = Schema["EngineCapability"];
export const mapCapabilities = [
  "map.terrain", "map.town_centers", "map.constructions", "map.fortifications",
  "map.initial_resources", "tactical.destinations",
] as const satisfies readonly Capability["id"][];
export type MapCapability = typeof mapCapabilities[number];
type VisibleCapability = { id: MapCapability; state: "enabled" | "experimental" };
export type Point = readonly [number, number];
export type Action = Schema["TacticalDestination"]["action"];
export const actions: readonly Action[] = ["MOVE", "ORDER", "PATROL", "DE_ATTACK_MOVE", "ATTACK_GROUND"];
export type OrderWindow = 60_000 | 300_000 | 0;
export type Viewport = { zoom: number; x: number; y: number };
export const initialViewport: Viewport = { zoom: 1, x: 0, y: 0 };

type Located<Row extends { point: Point | null }> = Row & { point: Point; key: string };
export type Marker =
  | (Located<Schema["MapTownCenter"]> & { layer: "map.town_centers" })
  | (Located<Schema["MapResource"]> & { layer: "map.initial_resources" })
  | (Located<Schema["MapConstruction"]> & { layer: "map.constructions" })
  | (Located<Schema["MapFortification"]> & { layer: "map.fortifications" })
  | (Located<Schema["TacticalDestination"]> & { layer: "tactical.destinations" });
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

export function project([x, y]: Point, dimension: number, view: Viewport = initialViewport): Point {
  return [0.5 + view.x + ((x + y) / (2 * dimension) - 0.5) * span * view.zoom,
    0.5 + view.y + (y - x) / (2 * dimension) * span * view.zoom];
}

export function unproject([x, y]: Point, dimension: number, view: Viewport = initialViewport): Point {
  const sum = dimension * (1 + 2 * (x - 0.5 - view.x) / (span * view.zoom));
  const difference = 2 * dimension * (y - 0.5 - view.y) / (span * view.zoom);
  return [(sum - difference) / 2, (sum + difference) / 2];
}

export function moveViewport(view: Viewport, zoom: number, dx = 0, dy = 0): Viewport {
  const scale = Math.min(8, Math.max(1, zoom));
  if (scale === 1) return initialViewport;
  const limit = (scale - 1) / 2;
  const bound = (value: number) => Math.min(limit, Math.max(-limit, value));
  return { zoom: scale, x: bound(view.x * scale / view.zoom + dx), y: bound(view.y * scale / view.zoom + dy) };
}

export function nearestMarker<T extends { screen: Point }>(
  markers: readonly T[], [x, y]: Point, width: number, height: number, radius = 10,
): T | undefined {
  let nearest: T | undefined;
  let distance = radius * radius;
  for (const marker of markers) {
    const d = ((marker.screen[0] - x) * width) ** 2 + ((marker.screen[1] - y) * height) ** 2;
    if (d <= distance) {
      nearest = marker;
      distance = d;
    }
  }
  return nearest;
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

