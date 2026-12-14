"use client";

import { useEffect, useId, useMemo, useRef, type Dispatch, type PointerEvent, type SetStateAction } from "react";
import type { Participant } from "../match";
import type { components } from "../../lib/api-types";
import { actions, initialViewport, moveViewport, nearestMarker, project, type Marker, type Point, type Viewport } from "../../lib/map";
import { mapText as t } from "../../lib/messages/en";

type Terrain = components["schemas"]["MapTerrain"];
export type ScreenMarker = { marker: Marker; screen: Point };
const terrainColors = ["--wood", "--player-green", "--gold-res", "--stone", "--player-gray", "--player-orange"];
export const resourceColors = {
  wood: "--wood", gold: "--gold-res", stone: "--stone", relic: "--special",
  berries: "--food", herdable: "--food", huntable: "--food", fish: "--food",
};
export const actionGlyph = { MOVE: "●", ORDER: "◆", PATROL: "▲", DE_ATTACK_MOVE: "×", ATTACK_GROUND: "+" };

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

function drawTiles(ctx: CanvasRenderingContext2D, bitmap: HTMLCanvasElement, view: Viewport, width: number, height: number) {
  const [x, y] = project([0, 0], 1, view);
  const [right, top] = project([1, 0], 1, view);
  const a = (right - x) * width / bitmap.width;
  const b = (y - top) * height / bitmap.height;
  ctx.save();
  ctx.transform(a, -b, a, b, x * width, y * height);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(bitmap, 0, 0);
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
    case "construction":
      path.rect(x - 5, y - 5, 10, 10);
      break;
    case "fortification":
      path.moveTo(x - 6, y - 5);
      path.lineTo(x + 6, y - 5);
      path.lineTo(x + 5, y + 2);
      path.lineTo(x, y + 7);
      path.lineTo(x - 5, y + 2);
      path.closePath();
      break;
    case "town":
      path.arc(x, y, 10, 0, 2 * Math.PI);
      break;
  }
}

function drawMarkers(ctx: CanvasRenderingContext2D, markers: ScreenMarker[], position: (point: Point) => Point,
  colorOf: (marker: Marker) => string, width: number, height: number, ink: string, bg: string, font: string) {
  const destinations = new Map<string, { path: Path2D; color: string; fill: boolean }>();
  for (const { marker, screen } of markers) {
    const [x, y] = [screen[0] * width, screen[1] * height];
    const color = colorOf(marker);
    if (marker.layer === "tactical.destinations") {
      const key = color + marker.action;
      let batch = destinations.get(key);
      if (!batch) {
        batch = { path: new Path2D(), color, fill: actions.indexOf(marker.action) < 3 };
        destinations.set(key, batch);
      }
      symbol(batch.path, x, y, marker.action);
    }
  }

  ctx.lineWidth = 1.5;
  for (const { path, color, fill } of destinations.values()) {
    ctx.strokeStyle = ctx.fillStyle = color;
    if (fill) ctx.fill(path);
    else ctx.stroke(path);
  }

  for (const { marker, screen } of markers) {
    if (marker.layer === "tactical.destinations") continue;
    const [x, y] = [screen[0] * width, screen[1] * height];
    const path = new Path2D();
    ctx.lineWidth = 2;
    ctx.strokeStyle = ctx.fillStyle = colorOf(marker);
    switch (marker.layer) {
      case "map.town_centers":
        symbol(path, x, y, "town");
        ctx.fillStyle = bg;
        ctx.fill(path);
        ctx.stroke(path);
        ctx.fillStyle = ink;
        ctx.font = `bold 12px ${font}`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(String(marker.player), x, y);
        break;
      case "map.initial_resources":
        symbol(path, x, y, marker.type === "relic" ? "relic" : "resource");
        ctx.fill(path);
        break;
      case "map.constructions":
        if (marker.end) {
          path.moveTo(x, y);
          path.lineTo(...position(marker.end));
        }
        symbol(path, x, y, "construction");
        ctx.stroke(path);
        break;
      case "map.fortifications":
        if (marker.nominal) {
          ctx.setLineDash([4, 4]);
          for (const range of new Set([marker.nominal.range, marker.nominal.min_range])) {
            if (range <= 0) continue;
            const [rx, ry] = position([marker.point[0] + range, marker.point[1]]);
            ctx.beginPath();
            ctx.ellipse(x, y, Math.abs(rx - x) * Math.SQRT2, Math.abs(ry - y) * Math.SQRT2, 0, 0, 2 * Math.PI);
            ctx.stroke();
          }
          ctx.setLineDash([]);
        }
        symbol(path, x, y, "fortification");
        ctx.stroke(path);
        break;
    }
  }
}

export function MapCanvas({ terrain, terrainShown, water, waterShown, dimension, markers, players, view, setView, selected, select }: {
  terrain: Terrain | null;
  terrainShown: boolean;
  water: ReadonlySet<number> | null;
  waterShown: boolean;
  dimension: number;
  markers: ScreenMarker[];
  players: Participant[];
  view: Viewport;
  setView: Dispatch<SetStateAction<Viewport>>;
  selected: string | null;
  select: (key: string | null) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const help = useId();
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
    const colorOf = (marker: Marker) => "player" in marker ? colors.get(marker.player) || token("--player-gray")
      : resources[marker.type];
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
      if (terrainShown && bitmap.current) drawTiles(ctx, bitmap.current, view, width, height);
      if (waterShown && waterBitmap.current) drawTiles(ctx, waterBitmap.current, view, width, height);
      const position = (point: Point): Point => {
        const [x, y] = project(point, dimension, view);
        return [x * width, y * height];
      };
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
      drawMarkers(ctx, markers, position, colorOf, width, height, ink, bg, token("--font-ui"));
      const highlighted = selected && markers.find(({ marker }) => marker.key === selected);
      if (highlighted) {
        const [x, y] = highlighted.screen;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(x * width, y * height, 14, 0, Math.PI * 2);
        ctx.stroke();
      }
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    return () => observer.disconnect();
  }, [dimension, markers, players, selected, terrain, terrainShown, view, water, waterShown]);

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
    const target = nearestMarker(markers, [(event.clientX - left) / width, (event.clientY - top) / height], width, height);
    select(target?.marker.key ?? null);
  }

  const counts = { "map.town_centers": 0, "map.initial_resources": 0, "map.constructions": 0,
    "map.fortifications": 0, "tactical.destinations": 0 };
  for (const { marker } of markers) counts[marker.layer]++;
  return <div className="map-stage">
    <div className="map-zoom">
      <button type="button" className="button" aria-label={t.zoomIn} disabled={view.zoom >= 8}
        onClick={() => setView(moveViewport(view, view.zoom * 2))}>+</button>
      <button type="button" className="button" aria-label={t.zoomOut} disabled={view.zoom <= 1}
        onClick={() => setView(moveViewport(view, view.zoom / 2))}>−</button>
      <button type="button" className="button" aria-label={t.zoomReset} onClick={() => setView(initialViewport)}>{t.zoom(view.zoom)}</button>
    </div>
    <canvas className="match-map-canvas" ref={canvas} tabIndex={0} aria-label={t.title} aria-describedby={help}
      data-zoom={view.zoom} data-terrain={terrainShown ? terrain?.terrain.length ?? 0 : 0}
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
    <p className="caption" id={help}>{t.canvasHelp}</p>
  </div>;
}

