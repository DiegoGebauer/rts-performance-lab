"use client";

import { useEffect, useId, useMemo, useRef, type Dispatch, type PointerEvent, type SetStateAction } from "react";
import type { Participant } from "../match";
import type { components } from "../../lib/api-types";
import {
  buildingGlyphs, detailLevel, initialViewport, moveViewport, nearestMarker, project, readableResources,
  type Action, type Building, type BuildingCategory, type DetailLevel, type CellSize, type Marker, type Orientation, type Point,
  type Viewport, type orderDensity,
} from "../../lib/map";
import { mapText as t } from "../../lib/messages/en";

type Terrain = components["schemas"]["MapTerrain"];
type Tactical = components["schemas"]["TacticalData"];
export type ScreenMarker = { marker: Marker; screen: Point; screenEnd?: Point; building?: Building };
const terrainColors = ["--wood", "--player-green", "--gold-res", "--stone", "--player-gray", "--player-orange"];
export const resourceColors = {
  wood: "--wood", gold: "--gold-res", stone: "--stone", relic: "--relic",
  berries: "--food", herdable: "--food", huntable: "--food", fish: "--food",
};
const actionStyles = {
  MOVE: { glyph: "●", detailGlyph: "●", filled: true, weight: 1.5 },
  ORDER: { glyph: "◆", detailGlyph: "◇", filled: true, weight: 2 },
  PATROL: { glyph: "▲", detailGlyph: "▲", filled: true, weight: 1.5 },
  DE_ATTACK_MOVE: { glyph: "×", detailGlyph: "×", filled: false, weight: 1.5 },
  ATTACK_GROUND: { glyph: "+", detailGlyph: "+", filled: false, weight: 2.5 },
} satisfies Record<Action, { glyph: string; detailGlyph: string; filled: boolean; weight: number }>;

export function actionGlyph(action: Action, level: DetailLevel) {
  const style = actionStyles[action];
  return level === "detail" ? style.detailGlyph : style.glyph;
}

function tileBitmap(terrain: Terrain, water: ReadonlySet<number> | null, style: CSSStyleDeclaration) {
  const bitmap = document.createElement("canvas");
  const { dimension, elevation } = terrain;
  bitmap.width = bitmap.height = dimension;
  const ctx = bitmap.getContext("2d");
  if (!ctx) return bitmap;

  const rgb = (name: string) => {
    ctx.fillStyle = style.getPropertyValue(name).trim();
    ctx.fillRect(0, 0, 1, 1);
    return ctx.getImageData(0, 0, 1, 1).data;
  };
  const surface = rgb("--surface");
  const colors = terrainColors.map(rgb);
  const blue = rgb("--player-blue");
  const image = ctx.createImageData(dimension, dimension);

  for (let index = 0; index < dimension * dimension; index++) {
    const id = terrain.terrain[index];
    if (water && !water.has(id)) continue;
    const color = water ? blue : colors[Math.abs(id ?? 0) % colors.length];
    const amount = water ? 0.5 : 0.22 + Math.min(12, elevation[index] ?? 0) * 0.045;
    for (let channel = 0; channel < 3; channel++) {
      image.data[index * 4 + channel] = surface[channel] * (1 - amount) + color[channel] * amount;
    }
    image.data[index * 4 + 3] = water ? 205 : 255;
  }
  ctx.putImageData(image, 0, 0);
  return bitmap;
}

function drawTiles(ctx: CanvasRenderingContext2D, bitmap: HTMLCanvasElement, dimension: number, position: Position) {
  const [x, y] = position([0, 0]);
  const [right, top] = position([dimension, 0]);
  const [left, bottom] = position([0, dimension]);
  const size = bitmap.width;
  ctx.save();
  ctx.transform((right - x) / size, (top - y) / size, (left - x) / size, (bottom - y) / size, x, y);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(bitmap, 0, 0);
  ctx.restore();
}

type Position = (point: Point) => Point;
type Density = ReturnType<typeof orderDensity> & { size: CellSize };

function drawDensity(ctx: CanvasRenderingContext2D, density: Density, position: Position, dimension: number,
  color: (player: number) => string) {
  const { size, cells, peak } = density;
  for (const { x, y, orders } of cells) {
    const width = (Math.min(x + size, dimension) - x) / orders.size;
    const bottom = Math.min(y + size, dimension);
    let left = x;
    for (const [player, count] of [...orders].sort(([a], [b]) => a - b)) {
      const right = left + width;
      ctx.globalAlpha = 0.65 * Math.sqrt(count / peak);
      ctx.fillStyle = color(player);
      ctx.beginPath();
      ctx.moveTo(...position([left, y]));
      ctx.lineTo(...position([right, y]));
      ctx.lineTo(...position([right, bottom]));
      ctx.lineTo(...position([left, bottom]));
      ctx.closePath();
      ctx.fill();
      left = right;
    }
  }
  ctx.globalAlpha = 1;
}

function drawRange(ctx: CanvasRenderingContext2D, marker: Extract<Marker, { layer: "map.fortifications" }>,
  x: number, y: number, position: Position) {
  if (!marker.nominal) return;
  ctx.save();
  ctx.lineWidth = 1;
  ctx.globalAlpha = 0.72;
  ctx.setLineDash([4, 5]);
  for (const range of new Set([marker.nominal.range, marker.nominal.min_range])) {
    if (range <= 0) continue;
    const [rx, ry] = position([marker.point[0] + range, marker.point[1]]);
    const [yx, yy] = position([marker.point[0], marker.point[1] + range]);
    ctx.beginPath();
    ctx.ellipse(x, y, Math.hypot(rx - x, yx - x), Math.hypot(ry - y, yy - y), 0, 0, 2 * Math.PI);
    ctx.stroke();
  }
  ctx.restore();
}

function symbol(path: Path2D, x: number, y: number, shape: string) {
  switch (shape) {
    case "MOVE":
      path.moveTo(x + 3, y);
      path.arc(x, y, 3, 0, 2 * Math.PI);
      break;
    // Cuadrado como en el minimapa: no se confunde con el punto de una orden Move.
    case "resource":
      path.rect(x - 2.5, y - 2.5, 5, 5);
      break;
    case "relic":
      for (let corner = 0; corner < 10; corner++) {
        const radius = corner % 2 ? 2.5 : 6;
        const angle = corner * Math.PI / 5 - Math.PI / 2;
        path[corner ? "lineTo" : "moveTo"](x + radius * Math.cos(angle), y + radius * Math.sin(angle));
      }
      path.closePath();
      break;
    case "ORDER":
      path.moveTo(x, y - 5);
      path.lineTo(x + 5, y);
      path.lineTo(x, y + 5);
      path.lineTo(x - 5, y);
      path.closePath();
      break;
    case "PATROL":
      path.moveTo(x, y - 5);
      path.lineTo(x + 5, y + 4);
      path.lineTo(x - 5, y + 4);
      path.closePath();
      break;
    case "DE_ATTACK_MOVE":
      path.moveTo(x - 4, y - 4);
      path.lineTo(x + 4, y + 4);
      path.moveTo(x + 4, y - 4);
      path.lineTo(x - 4, y + 4);
      break;
    case "ATTACK_GROUND":
      path.moveTo(x - 5, y);
      path.lineTo(x + 5, y);
      path.moveTo(x, y - 5);
      path.lineTo(x, y + 5);
      break;
    case "town_center":
      path.rect(x - 7, y - 7, 14, 14);
      path.rect(x - 2, y - 2, 4, 4);
      break;
    case "economic":
      symbol(path, x, y, "ORDER");
      break;
    case "military":
      symbol(path, x, y, "PATROL");
      break;
    case "gate":
      path.moveTo(x - 6, y + 5);
      path.lineTo(x - 6, y - 5);
      path.lineTo(x + 6, y - 5);
      path.lineTo(x + 6, y + 5);
      break;
    case "farm":
      symbol(path, x, y, "ATTACK_GROUND");
      break;
    case "house":
      path.rect(x - 2, y - 2, 4, 4);
      break;
    case "wall":
      path.rect(x - 3, y - 3, 6, 6);
      break;
    case "other":
      path.rect(x - 4, y - 4, 8, 8);
      break;
    case "unknown":
      symbol(path, x, y, "DE_ATTACK_MOVE");
      break;
    case "fortification":
      path.moveTo(x - 6, y - 5);
      path.lineTo(x + 6, y - 5);
      path.lineTo(x + 5, y + 2);
      path.lineTo(x, y + 7);
      path.lineTo(x - 5, y + 2);
      path.closePath();
      break;

  }
}

function drawBuilding(ctx: CanvasRenderingContext2D, category: BuildingCategory, name: string | null, x: number, y: number,
  end: Point | undefined, level: DetailLevel, bg: string, ink: string, font: string, width: number, height: number) {
  const quiet = category === "farm" || category === "house";
  const detail = level === "detail";
  if (category === "wall" || (category === "gate" && (end || level === "overview"))) {
    const palisade = category === "wall" && /palisade/i.test(name ?? "");
    ctx.lineWidth = palisade ? 2 : 3;
    if (palisade) ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(end ? x : x - 4, y);
    ctx.lineTo(...(end ?? [x + 4, y]));
    ctx.stroke();
    ctx.setLineDash([]);
    if ((category === "wall" && !detail) || (category === "gate" && level === "overview")) return;
  }

  if (x < 0 || x > width || y < 0 || y > height) return;

  ctx.save();
  ctx.lineWidth = quiet && !detail ? 1 : 1.7;
  ctx.globalAlpha = quiet && !detail ? 0.45 : 1;
  const color = ctx.fillStyle;
  if (detail) {
    ctx.fillStyle = bg;
    ctx.fillRect(x - 8, y - 8, 16, 16);
    ctx.strokeRect(x - 8, y - 8, 16, 16);
    ctx.fillStyle = color;
    ctx.font = `bold 12px ${font}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(buildingGlyphs[category], x, y);
    if (name) {
      const labelWidth = Math.min(140, ctx.measureText(name).width) + 8;
      const left = Math.max(0, Math.min(width - labelWidth, x - labelWidth / 2));
      const top = y + 27 <= height ? y + 10 : y - 27;
      ctx.fillStyle = bg;
      ctx.fillRect(left, top, labelWidth, 17);
      ctx.fillStyle = ink;
      ctx.fillText(name, left + labelWidth / 2, top + 9, labelWidth - 8);
    }
  } else {
    const icon = new Path2D();
    const scale = level === "intermediate" && !quiet ? 1.25 : 1;
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    symbol(icon, 0, 0, category);
    ctx.stroke(icon);
  }
  ctx.restore();
}

function drawMarkers(ctx: CanvasRenderingContext2D, markers: ScreenMarker[], position: Position,
  colorOf: (marker: Marker) => string, width: number, height: number, bg: string, ink: string, font: string, level: DetailLevel,
  dimDestinations: boolean) {
  const detail = level === "detail";
  const destinations = new Map<string, { path: Path2D; color: string; action: Action }>();
  for (const { marker, screen } of markers) {
    if (marker.layer !== "tactical.destinations") continue;
    const color = colorOf(marker);
    const key = color + marker.action;
    let batch = destinations.get(key);
    if (!batch) {
      batch = { path: new Path2D(), color, action: marker.action };
      destinations.set(key, batch);
    }
    symbol(batch.path, screen[0] * width, screen[1] * height, marker.action);
  }

  ctx.globalAlpha = dimDestinations ? 0.3 : 1;
  for (const { path, color, action } of destinations.values()) {
    const style = actionStyles[action];
    if (detail) {
      ctx.strokeStyle = bg;
      ctx.lineWidth = style.weight + 2;
      ctx.stroke(path);
    }
    ctx.strokeStyle = ctx.fillStyle = color;
    ctx.lineWidth = detail ? style.weight : 1.5;
    if (style.filled && !(detail && action === "ORDER")) ctx.fill(path);
    else ctx.stroke(path);
  }
  ctx.globalAlpha = 1;

  const resources = markers.flatMap(({ marker, screen }) => marker.layer === "map.initial_resources" ? [{ marker, screen }] : []);
  const drawn = readableResources(resources, level, width, height);
  for (const { marker, screen } of drawn) {
    const [x, y] = [screen[0] * width, screen[1] * height];
    ctx.fillStyle = colorOf(marker);
    if (detail || level === "overview") {
      const size = detail ? 17 : 3;
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
      if (detail) {
        ctx.fillStyle = bg;
        ctx.font = `bold 12px ${font}`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(t.resource[marker.type][0], x, y);
      }
    } else {
      const path = new Path2D();
      symbol(path, x, y, marker.type === "relic" ? "relic" : "resource");
      ctx.fill(path);
    }
  }

  for (const { marker, screen, screenEnd, building } of markers) {
    const [x, y] = [screen[0] * width, screen[1] * height];
    switch (marker.layer) {
      case "map.town_centers":
        ctx.strokeStyle = ctx.fillStyle = colorOf(marker);
        drawBuilding(ctx, "town_center", t.tacticalText.startingTownCenter, x, y, undefined, level, bg, ink, font, width, height);
        break;
      case "map.constructions":
        ctx.strokeStyle = ctx.fillStyle = colorOf(marker);
        drawBuilding(ctx, building?.category ?? "unknown", building?.name ?? null, x, y,
          screenEnd && [screenEnd[0] * width, screenEnd[1] * height], level, bg, ink, font, width, height);
        break;
      case "map.fortifications":
        ctx.strokeStyle = ctx.fillStyle = colorOf(marker);
        drawRange(ctx, marker, x, y, position);
        drawBuilding(ctx, "fortification", building?.name ?? null, x, y, undefined, level, bg, ink, font, width, height);
        break;
    }
  }
  return new Set(drawn.map(({ marker }) => marker.key));
}

function drawSelection(ctx: CanvasRenderingContext2D, target: ScreenMarker, width: number, height: number, ink: string) {
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (const screen of [target.screen, target.screenEnd]) {
    if (!screen) continue;
    const [x, y] = [screen[0] * width, screen[1] * height];
    for (const dx of [-1, 1]) for (const dy of [-1, 1]) {
      ctx.moveTo(x + dx * 7, y + dy * 13);
      ctx.lineTo(x + dx * 13, y + dy * 13);
      ctx.lineTo(x + dx * 13, y + dy * 7);
    }
  }
  ctx.stroke();
}

export function MapCanvas({ terrain, terrainShown, water, waterShown, dimension, markers, orderActions, players, orientation,
  density, view, setView, selected, select, overlays, instant }: {
  terrain: Terrain | null;
  terrainShown: boolean;
  water: ReadonlySet<number> | null;
  waterShown: boolean;
  dimension: number;
  markers: ScreenMarker[];
  orderActions: readonly Action[];
  players: Participant[];
  orientation: Orientation;
  density: Density | null;
  view: Viewport;
  setView: Dispatch<SetStateAction<Viewport>>;
  selected: string | null;
  select: (key: string | null) => void;
  overlays: { contacts: NonNullable<Tactical["contact"]>; reviews: NonNullable<Tactical["review_suggestions"]>; windows: NonNullable<Tactical["windows"]> };
  instant: number;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const help = useId();
  const level = detailLevel(view.zoom);
  const drawnResources = useRef<Set<string>>(new Set());
  const gesture = useRef<{ id: number; x: number; y: number; view: Viewport; moved: boolean } | null>(null);
  const bitmap = useRef<HTMLCanvasElement | null>(null);
  const waterBitmap = useRef<HTMLCanvasElement | null>(null);
  const waterCount = useMemo(() => water?.size ? terrain?.terrain.filter((id) => water.has(id)).length ?? 0 : 0,
    [terrain, water]);
  useEffect(() => {
    bitmap.current = terrain ? tileBitmap(terrain, null, getComputedStyle(canvas.current!)) : null;
  }, [terrain]);
  useEffect(() => {
    waterBitmap.current = terrain && water?.size ? tileBitmap(terrain, water, getComputedStyle(canvas.current!)) : null;
  }, [terrain, water]);

  useEffect(() => {
    const element = canvas.current!;
    const ctx = element.getContext("2d");
    if (!ctx) return;
    const style = getComputedStyle(element);
    const token = (name: string) => style.getPropertyValue(name).trim();
    const colors = new Map(players.map(({ number, color }) => [number, token(color.slice(4, -1))]));
    const resources = Object.fromEntries(Object.entries(resourceColors).map(([id, name]) => [id, token(name)]));
    const ink = token("--ink"), bg = token("--bg");
    const fallback = token("--player-gray");
    const playerColor = (id: number) => colors.get(id) || fallback;
    const colorOf = (marker: Marker) => "player" in marker ? playerColor(marker.player) : resources[marker.type];
    const draw = () => {
      const { width, height } = element.getBoundingClientRect();
      if (!width || !height) return;
      const ratio = window.devicePixelRatio || 1;
      const pixelsX = Math.round(width * ratio), pixelsY = Math.round(height * ratio);
      if (element.width !== pixelsX || element.height !== pixelsY) {
        element.width = pixelsX;
        element.height = pixelsY;
      }
      ctx.setTransform(pixelsX / width, 0, 0, pixelsY / height, 0, 0);
      ctx.clearRect(0, 0, width, height);
      const position: Position = (point) => {
        const [x, y] = project(point, dimension, view, orientation);
        return [x * width, y * height];
      };
      if (terrainShown && bitmap.current) drawTiles(ctx, bitmap.current, dimension, position);
      if (waterShown && waterBitmap.current) drawTiles(ctx, waterBitmap.current, dimension, position);
      if (density) drawDensity(ctx, density, position, dimension, playerColor);
      if (!terrainShown || !bitmap.current) {
        ctx.strokeStyle = token("--rule");
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(...position([0, 0]));
        ctx.lineTo(...position([dimension, 0]));
        ctx.lineTo(...position([dimension, dimension]));
        ctx.lineTo(...position([0, dimension]));
        ctx.closePath();
        ctx.stroke();
      }
      drawnResources.current = drawMarkers(ctx, markers, position, colorOf, width, height, bg, ink, token("--font-ui"), level, density !== null);
      const overlay = (point: readonly [number, number], player: number, shape: "contact" | "review" | "window", label?: string,
        active = false) => {
        const [x, y] = position(point);
        const radius = active ? 11 : 9;
        ctx.save(); ctx.strokeStyle = playerColor(player); ctx.fillStyle = active ? playerColor(player) : bg; ctx.lineWidth = active ? 3 : 2;
        if (shape === "contact") { ctx.setLineDash([2, 3]); ctx.beginPath(); ctx.arc(x, y, radius, 0, 2 * Math.PI); ctx.stroke(); }
        if (shape === "window") { ctx.setLineDash([5, 3]); ctx.beginPath(); ctx.moveTo(x, y - radius); ctx.lineTo(x + radius, y); ctx.lineTo(x, y + radius); ctx.lineTo(x - radius, y); ctx.closePath(); ctx.stroke(); }
        if (shape === "review") { ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(x, y - radius); ctx.lineTo(x + radius, y - radius / 3); ctx.lineTo(x + radius / 2, y + radius); ctx.lineTo(x - radius / 2, y + radius); ctx.lineTo(x - radius, y - radius / 3); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.fillStyle = active ? bg : ink; ctx.font = `bold 12px ${token("--font-ui")}`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(`R${label ?? ""}`, x, y); }
        ctx.restore();
      };
      overlays.contacts.forEach((row) => overlay(row.point, row.player, "contact"));
      overlays.reviews.slice(0, 5).forEach((row) => overlay(row.point, row.players[0] ?? 0, "review", String(row.rank),
        row.from_ms <= instant && instant <= row.to_ms));
      overlays.windows.forEach((row) => { if (row.start_ms <= instant && row.end_ms >= instant) overlay(row.point, row.player, "window"); });
      const highlighted = selected && markers.find(({ marker }) => marker.key === selected);
      if (highlighted) drawSelection(ctx, highlighted, width, height, ink);
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    return () => observer.disconnect();
  }, [density, dimension, level, markers, orientation, players, selected, terrain, terrainShown, view, water, waterShown, overlays, instant]);

  useEffect(() => {
    const element = canvas.current!;
    const wheel = (event: WheelEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.deltaY === 0) return;
      event.preventDefault();
      setView((current) => moveViewport(current, current.zoom * (event.deltaY < 0 ? 2 : 0.5)));
    };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, [setView]);

  function pointerUp(event: PointerEvent<HTMLCanvasElement>) {
    if (gesture.current?.id !== event.pointerId) return;
    const { moved } = gesture.current;
    gesture.current = null;
    if (moved) return;
    const { left, top, width, height } = event.currentTarget.getBoundingClientRect();
    const clickable = markers.filter(({ marker }) => marker.layer !== "map.initial_resources" || drawnResources.current.has(marker.key));
    const target = nearestMarker(clickable, [(event.clientX - left) / width, (event.clientY - top) / height], width, height);
    select(target?.marker.key ?? null);
  }

  const counts = { "map.town_centers": 0, "map.initial_resources": 0, "map.constructions": 0,
    "map.fortifications": 0, "tactical.destinations": 0, "tactical.contact": overlays.contacts.length,
    "tactical.review_suggestions": overlays.reviews.length, "tactical.windows": overlays.windows.length,
    "tactical.building_links": 0 };
  for (const { marker } of markers) counts[marker.layer]++;
  return <div className="map-stage">
    <div className="map-zoom">
      {orderActions.length > 0 && <details className="map-action-key"><summary>{t.actionKey}</summary>
        <ul className="map-inline-keys">{orderActions.map((action) => <li key={action}>
          <span aria-hidden="true">{actionGlyph(action, level)}</span> {t.action[action]}
        </li>)}</ul>
      </details>}
      <button type="button" className="button" aria-label={t.zoomIn} disabled={view.zoom >= 8}
        onClick={() => setView(moveViewport(view, view.zoom * 2))}>+</button>
      <button type="button" className="button" aria-label={t.zoomOut} disabled={view.zoom <= 1}
        onClick={() => setView(moveViewport(view, view.zoom / 2))}>−</button>
      <button type="button" className="button" aria-label={t.zoomReset} onClick={() => setView(initialViewport)}>{t.zoom(view.zoom)}</button>
    </div>
    <div className="map-canvas-wrap"><canvas className="match-map-canvas" ref={canvas} tabIndex={0} aria-label={t.title} aria-describedby={help}
      data-detail-level={level} data-zoom={view.zoom} data-terrain={terrainShown ? terrain?.terrain.length ?? 0 : 0}
      data-orientation={orientation} data-density={density?.cells.length ?? 0}
      data-water={waterShown ? waterCount : 0}
      data-town-centers={counts["map.town_centers"]} data-resources={counts["map.initial_resources"]}
      data-constructions={counts["map.constructions"]} data-fortifications={counts["map.fortifications"]}
      data-destinations={counts["tactical.destinations"]}
      onKeyDown={(event) => {
        const key = event.key;
        if (!["+", "=", "-", "0", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(key)) return;
        event.preventDefault();
        if (key === "0") setView(initialViewport);
        else if (key === "+" || key === "=" || key === "-") {
          setView(moveViewport(view, view.zoom * (key === "-" ? 0.5 : 2)));
        } else {
          setView(moveViewport(view, view.zoom, key === "ArrowLeft" ? 0.08 : key === "ArrowRight" ? -0.08 : 0,
            key === "ArrowUp" ? 0.08 : key === "ArrowDown" ? -0.08 : 0));
        }
      }}
      onPointerDown={(event) => {
        if (!event.isPrimary || event.button !== 0) return;
        gesture.current = { id: event.pointerId, x: event.clientX, y: event.clientY, view, moved: false };
        if (view.zoom > 1) event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        const start = gesture.current;
        if (!start || event.pointerId !== start.id) return;
        if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > 4) start.moved = true;
        if (start.moved && start.view.zoom > 1) {
          const { width, height } = event.currentTarget.getBoundingClientRect();
          setView(moveViewport(start.view, start.view.zoom, (event.clientX - start.x) / width, (event.clientY - start.y) / height));
        }
      }}
      onPointerUp={pointerUp}
      onPointerCancel={() => { gesture.current = null; }}
      onLostPointerCapture={() => { gesture.current = null; }}
    />
    {markers.filter(({ marker }) => marker.layer === "map.town_centers").map(({ marker }) => marker.layer === "map.town_centers" && <span key={marker.key} className="sr-only" data-marker="town-center" role="img" aria-label={`${t.tacticalText.startingTownCenter} · ${players.find(({ number }) => number === marker.player)?.label ?? "TC"}`} />)}
    {overlays.reviews.slice(0, 5).map((row) => { const [x, y] = project(row.point, dimension, view, orientation); return <span key={row.id} className="map-canvas-label map-review-label" data-marker="review" role="img" aria-label={t.tacticalText.reviewPin(row.rank)} style={{ left: `${x * 100}%`, top: `${y * 100}%` }}>R{row.rank}</span>; })}</div>
    <p className="caption" id={help}>{t.canvasHelp}</p>
  </div>;
}

