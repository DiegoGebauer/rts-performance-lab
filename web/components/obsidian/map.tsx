"use client";

import { useId, useMemo, useState, useEffect, useRef } from "react";
import type { components } from "../../lib/api-types";
import {
  actions, buildingGlyphs, buildingShapes, initialViewport, locateRows, orderDensity, orderInView, probableWater, project, visibleCapabilities,
  type Action, type Building, type BuildingCategory, type CellSize, type MapCapability, type Marker,
  momentsInView, relatedOrders, advanceReplay, seekReplay, nextReviewTime, type OrderMarker, type OrderWindow, type Orientation, type TacticalMoment,
} from "../../lib/map";
import { formatTime, mapText as t, playerMessage } from "../../lib/messages/en";
import { useMatch, type Participant } from "../match";
import { EvidenceTag, Panel } from "./index";
import { numeric } from "./match-data";
import { actionGlyph, MapCanvas, resourceColors } from "./map-canvas";
import { EngineLimitations, EngineNotices, useMapEngines } from "./map-engines";
import { MapTimeline } from "./map-timeline";
import { MapEvidence } from "./map-evidence";

type Schema = components["schemas"];

function mapLayers(spatial: Schema["MapResponse"] | null | undefined, tactical: Schema["TacticalResponse"] | null | undefined) {
  const spatialData = spatial?.status === "ok" ? spatial.data : undefined;
  const tacticalData = tactical?.status === "ok" ? tactical.data : undefined;
  const visible = new Set([...visibleCapabilities(spatial ?? undefined), ...visibleCapabilities(tactical ?? undefined)]
    .map(({ id }) => id));
  return {
    "map.terrain": visible.has("map.terrain") ? spatialData?.terrain ?? null : undefined,
    "map.town_centers": visible.has("map.town_centers") ? spatialData?.town_centers ?? null : undefined,
    "map.initial_resources": visible.has("map.initial_resources") ? spatialData?.initial_resources ?? null : undefined,
    "map.constructions": visible.has("map.constructions") ? spatialData?.constructions ?? null : undefined,
    "map.fortifications": visible.has("map.fortifications") ? spatialData?.fortifications ?? null : undefined,
    "tactical.destinations": visible.has("tactical.destinations") ? tacticalData?.destinations ?? null : undefined,
    "tactical.contact": visible.has("tactical.contact") ? tacticalData?.contact ?? null : undefined,
    "tactical.review_suggestions": visible.has("tactical.review_suggestions") ? tacticalData?.review_suggestions ?? null : undefined,
    "tactical.windows": visible.has("tactical.windows") ? tacticalData?.windows ?? null : undefined,
    "tactical.building_links": visible.has("tactical.building_links") ? tacticalData?.destinations ?? null : undefined,
  };
}

type Layers = ReturnType<typeof mapLayers>;
const layerIds = (Object.keys(mapLayers(null, null)) as MapCapability[]).filter((id) => id !== "tactical.building_links");
const glyph: Partial<Record<MapCapability, string>> = {
  "map.town_centers": "◯", "map.initial_resources": "■","map.constructions": "□", "map.fortifications": "⛨",
  "tactical.contact": "◌", "tactical.review_suggestions": "①", "tactical.windows": "◇",
};

function useMapTactical(layers: Layers) {
  return useMemo(() => ({
    contact: layers["tactical.contact"] ?? null,
    review_suggestions: layers["tactical.review_suggestions"] ?? null,
    windows: layers["tactical.windows"] ?? null,
    destinations: layers["tactical.destinations"] ?? null,
  }), [layers]);
}

function markerTitle(marker: Marker) {
  switch (marker.layer) {
    case "map.town_centers": return t.townCenter;
    case "map.initial_resources": return t.resource[marker.type];
    case "map.constructions": return t.construction;
    case "map.fortifications": return t.fortification;
    case "tactical.destinations": return t.destination;
  }
}

function markerDetail(marker: OrderMarker, building?: Building) {
  if (marker.layer === "tactical.destinations") return t.action[marker.action];
  return t.ordered(building?.name ?? t.building(marker.building_id));
}

function toggle<T>(previous: ReadonlySet<T>, value: T) {
  const next = new Set(previous);
  if (next.has(value)) next.delete(value);
  else next.add(value);
  return next;
}

function LayerControls({ layers, hidden, toggleLayer, water, showWater, toggleWater, waterDisabled }: {
  layers: Layers; hidden: ReadonlySet<MapCapability>; toggleLayer: (id: MapCapability) => void;
  water: boolean; showWater: boolean; toggleWater: () => void; waterDisabled: boolean;
}) {
  const missing = useMemo(() => new Map(layerIds.map((id) => {
    const layer = layers[id];
    return [id, Array.isArray(layer) ? layer.filter(({ point }) => point === null).length : 0];
  })), [layers]);
  return <fieldset className="map-layer-controls"><legend>{t.layers}</legend>
    {layerIds.map((id) => {
      const layer = layers[id];
      const unlocated = missing.get(id) ?? 0;
      if (layer === undefined) return null;
      return <label key={id}>
        <input type="checkbox" checked={layer !== null && !hidden.has(id)} disabled={layer === null}
          onChange={() => toggleLayer(id)} />
        <span aria-hidden="true">{glyph[id]}</span>
        <span>{t.layer[id]}{layer === null ? <small>{t.unavailable}</small>
          : Array.isArray(layer) ? <small>{layer.length}{unlocated > 0 && <> · {t.unlocated(unlocated)}</>}</small>
            : <small><EvidenceTag evidence={layer.evidence} /></small>}</span>
      </label>;
    })}
    {water && <label><input type="checkbox" checked={showWater} disabled={waterDisabled} onChange={toggleWater} />
      <span className="map-water-key" aria-hidden="true" /><span>{t.water} <EvidenceTag evidence="estimated" /></span>
    </label>}
  </fieldset>;
}

function MapLegend({ layers, water }: { layers: Layers; water: boolean }) {
  return <details className="method map-legend"><summary>{t.legend}</summary>
    <ul>
      {layerIds.map((id) => layers[id] != null && <li key={id}>
        {glyph[id] && <span aria-hidden="true">{glyph[id]} </span>}<strong>{t.layer[id]}</strong> · {t.layerNote[id]}
        {id === "map.initial_resources" && <ul className="map-inline-keys">
          {(["food", "wood", "gold", "stone", "relic"] as const).map((type) => <li key={type}>
            <span aria-hidden="true" style={{ color: `var(${type === "food" ? "--food" : resourceColors[type]})` }}>
              {type === "relic" ? "★" : "■"}
            </span> {type === "food" ? t.food : t.resource[type]}
          </li>)}
        </ul>}
        {id === "tactical.destinations" && <ul className="map-inline-keys">{actions.map((action) => <li key={action}>
          <span aria-hidden="true">{actionGlyph[action]}</span> {t.action[action]}
        </li>)}</ul>}
      </li>)}
      {layers["map.town_centers"] != null && <li><span aria-hidden="true">⌂</span> <strong>{t.tacticalText.startingTownCenter}</strong> · {t.tacticalText.townCenterLegend}</li>}
      {layers["tactical.review_suggestions"] != null && <li><span aria-hidden="true">R1</span> <strong>{t.tacticalText.review}</strong> · {t.tacticalText.reviewLegend}</li>}
      {water && <li><span className="map-water-key" aria-hidden="true" /> <strong>{t.water}</strong> · {t.waterNote} <EvidenceTag evidence="estimated" /></li>}
    </ul>
  </details>;
}

function MapSelection({ marker, name, building, clear }: {
  marker: Marker | undefined; name: (player: number) => string; building?: Building; clear: () => void;
}) {
  return <div className="map-selection" aria-live="polite">
    {marker && <section aria-label={t.selection}>
      <div className="map-selection-heading">
        <h3>{"building_id" in marker ? markerDetail(marker, building) : markerTitle(marker)} <EvidenceTag evidence={marker.evidence} /></h3>
        <button type="button" className="button" onClick={clear}>{t.clear}</button>
      </div>
      <p>{"player" in marker && <>{"seq" in marker ? t.orderedBy(name(marker.player)) : name(marker.player)} · </>}
        {t.tile} {t.atTile(marker.point[0], marker.point[1])}
        {"end" in marker && marker.end && <> · {t.end} {t.atTile(...marker.end)}</>}
        {"seq" in marker ? <> · {t.accordingTo(marker.t_ms)} · {t.sequence} {marker.seq}
          {marker.layer === "tactical.destinations" && <> · {t.action[marker.action]}</>}</> : <> · {t.initial}</>}
      </p>
      {"building_id" in marker && <p>{t.nameSource} · {t.source[building?.name_source ?? "unknown"]}</p>}
      {marker.layer === "map.fortifications" && marker.nominal && <p>
        {t.range} {marker.nominal.range} {t.rangeUnit}
        {marker.nominal.min_range > 0 && <> · {t.minimumRange} {marker.nominal.min_range} {t.rangeUnit}</>}
        {" "}<EvidenceTag evidence={marker.nominal.evidence} />
      </p>}
    </section>}
  </div>;
}

function MapBuildingLinks({ marker, orders, players, hiddenPlayers, selectOrder }: {
  marker: Marker | undefined; orders: Schema["TacticalDestination"][] | null | undefined;
  players: Participant[]; hiddenPlayers: ReadonlySet<number>; selectOrder: (seq: number) => void;
}) {
  if (!marker || (marker.layer !== "map.town_centers" && marker.layer !== "map.constructions" && marker.layer !== "map.fortifications")) return null;
  if (!orders) return <section className="map-selection"><h3>{t.tacticalText.buildingLinks}</h3><p>{t.tacticalText.linkUnavailable}</p></section>;
  const owner = marker.player;
  const rival = players.find((player) => player.number !== owner)?.number;
  if (rival === undefined) return null;
  const grouped = relatedOrders(orders, marker as Extract<Marker, { layer: "map.town_centers" | "map.constructions" | "map.fortifications" }>, rival, hiddenPlayers);
  const list = (rows: Schema["TacticalDestination"][]) => rows.map((order) => <li key={order.seq}>
    <button type="button" className="button" onClick={() => selectOrder(order.seq)}>
      {formatTime(order.t_ms / 1000)} · {t.action[order.action]} · {order.target_class ? t.tacticalText.targetClass[order.target_class] : t.tacticalText.unavailable}
      {" "}<EvidenceTag evidence={order.evidence} />
    </button>{order.point === null && <p>{t.tacticalText.unlocatedOrder}</p>}
  </li>);
  return <section className="map-selection map-building-links"><h3>{t.tacticalText.buildingLinks}</h3>
    {marker.layer === "map.town_centers" && <><h4>{t.tacticalText.targeted} · {grouped.targeted.length}</h4><ul>{list(grouped.targeted)}</ul></>}
    {marker.layer !== "map.town_centers" && <p>{t.tacticalText.noId}</p>}
    <details><summary>{t.tacticalText.proximity} · {grouped.nearby.length} · {t.tacticalText.proximityOnly}</summary>
      <p>{t.tacticalText.proximityOnly}</p><ul>{list(grouped.nearby)}</ul>
    </details>
  </section>;
}

function geometry(layers: Layers) {
  const { "map.town_centers": towns, "map.initial_resources": resources, "map.terrain": terrain,
    "map.constructions": constructions, "map.fortifications": fortifications, "tactical.destinations": destinations } = layers;
  const markers: Marker[] = [
    ...locateRows("map.initial_resources", resources ?? null),
    ...locateRows("tactical.destinations", destinations ?? null),
    ...locateRows("map.constructions", constructions ?? null),
    ...locateRows("map.fortifications", fortifications ?? null),
    ...locateRows("map.town_centers", towns ?? null),
  ];
  let extent = 1;
  for (const marker of markers) {
    extent = Math.max(extent, ...marker.point);
    if (marker.layer === "map.constructions" && marker.end) extent = Math.max(extent, ...marker.end);
  }
  const latest = [destinations, constructions, fortifications].reduce((max, rows) =>
    (rows ?? []).reduce((last, { t_ms }) => Math.max(last, t_ms), max), 0);
  return { markers, latest, dimension: terrain?.dimension ?? Math.ceil(extent) };
}

type SeekRequest = { start: number } | null;

function MapInteractive({ layers, players, duration, buildings, seekRequest, onInstant }: {
  layers: Layers; players: Participant[]; duration: number | null; buildings: readonly Building[];
  seekRequest: SeekRequest; onInstant?: (seconds: number) => void;
}) {
  const { markers, latest, dimension } = useMemo(() => geometry(layers), [layers]);
  const [hiddenLayers, setHiddenLayers] = useState<ReadonlySet<MapCapability>>(new Set(["tactical.windows"]));
  const [hiddenPlayers, setHiddenPlayers] = useState<ReadonlySet<number>>(new Set());
  const [hiddenActions, setHiddenActions] = useState<ReadonlySet<Action>>(new Set());
  const [hiddenCategories, setHiddenCategories] = useState<ReadonlySet<BuildingCategory>>(new Set());
  const [orientation, setOrientation] = useState<Orientation>("isometric");
  const [showDensity, setShowDensity] = useState(false);
  const [cellSize, setCellSize] = useState<CellSize>(8);
  const [showWater, setShowWater] = useState(true);
  const [time, setTime] = useState<number | null>(null);
  const [appliedSeek, setAppliedSeek] = useState<SeekRequest>(null);
  const [window, setWindow] = useState<OrderWindow>(60_000);
  const [view, setView] = useState(initialViewport);
  const [selected, select] = useState<string | null>(null);
  const [selectedMoment, setSelectedMoment] = useState<TacticalMoment | null>(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [expanded, setExpanded] = useState(false);
  const mapRoot = useRef<HTMLDivElement>(null);
  const clock = useRef<{ at: number; previous: number }>({ at: 0, previous: 0 });
  const help = useId();
  const slider = useId();
  // La duración de cabecera viene redondeada a segundos: no debe dejar fuera la última orden.
  const end = Math.max(latest, Math.round((duration ?? 0) * 1000));
  if (seekRequest !== appliedSeek) {
    setAppliedSeek(seekRequest);
    if (seekRequest !== null) {
      setTime(seekReplay(Math.round(seekRequest.start * 1000), 0, end));
      setPlaying(false);
    }
  }
  const instant = Math.min(time ?? end, end);
  useEffect(() => { onInstant?.(instant / 1000); }, [instant, onInstant]);
  useEffect(() => {
    if (!playing) return;
    clock.current.previous = performance.now();
    const tick = (now: number) => {
      const elapsed = now - clock.current.previous;
      clock.current.previous = now;
      clock.current.at = advanceReplay(clock.current.at, elapsed, speed, end);
      setTime(clock.current.at);
      if (clock.current.at >= end) setPlaying(false);
    };
    const timer = globalThis.window.setInterval(() => tick(performance.now()), 50);
    return () => globalThis.window.clearInterval(timer);
  }, [playing, speed, end]);
  useEffect(() => {
    const onFullscreen = () => setExpanded(document.fullscreenElement === mapRoot.current);
    document.addEventListener("fullscreenchange", onFullscreen);
    return () => document.removeEventListener("fullscreenchange", onFullscreen);
  }, []);
  const seek = (value: number) => { const target = seekReplay(value, 0, end); setPlaying(false); setTime(target); };
  const reviewTimes = (layers["tactical.review_suggestions"] ?? []).slice(0, 5).map(({ t_ms }) => t_ms);
  const moveReview = (direction: -1 | 1) => { const target = nextReviewTime(reviewTimes, instant, direction); if (target !== undefined) seek(target); };
  const toggleExpanded = async () => {
    if (expanded && !document.fullscreenElement) { setExpanded(false); return; }
    if (document.fullscreenElement) { await document.exitFullscreen?.(); setExpanded(false); return; }
    try { await mapRoot.current?.requestFullscreen?.(); } catch { setExpanded(true); }
    if (!document.fullscreenElement) setExpanded(true);
  };
  const terrain = layers["map.terrain"] ?? null;
  const tactical = useMapTactical(layers);
  const moments = useMemo(() => momentsInView(tactical, instant, window, hiddenPlayers), [tactical, instant, window, hiddenPlayers]);
  const tacticalVisible = (id: MapCapability) => layers[id] !== undefined && !hiddenLayers.has(id);
  const resources = layers["map.initial_resources"];
  const water = useMemo(() => terrain && resources ? probableWater(terrain, resources) : null, [terrain, resources]);
  const terrainShown = !hiddenLayers.has("map.terrain");
  const waterShown = !!water && showWater && terrainShown && !hiddenLayers.has("map.initial_resources");
  const hasTime = layers["map.constructions"] != null || layers["map.fortifications"] != null || layers["tactical.destinations"] != null ||
    layers["tactical.contact"] != null || layers["tactical.review_suggestions"] != null || layers["tactical.windows"] != null;
  const hasPlayers = hasTime || layers["map.town_centers"] != null;
  const semantics = useMemo(() => new Map(buildings.map((building) => [building.building_id, building])), [buildings]);
  const categories = useMemo(() => {
    const present = new Set(markers.flatMap((marker) => "building_id" in marker
      ? [semantics.get(marker.building_id ?? -1)?.category ?? "unknown"] : []));
    return (Object.keys(buildingGlyphs) as BuildingCategory[]).filter((category) => present.has(category));
  }, [markers, semantics]);
  const filtered = useMemo(() => markers.filter((marker) => {
    if (hiddenLayers.has(marker.layer) || ("player" in marker && hiddenPlayers.has(marker.player))) return false;
    if ("building_id" in marker && hiddenCategories.has(semantics.get(marker.building_id ?? -1)?.category ?? "unknown")) return false;
    if (marker.layer === "tactical.destinations") {
      return !hiddenActions.has(marker.action) && orderInView(marker.t_ms, instant, window);
    }
    return !("seq" in marker) || orderInView(marker.t_ms, instant);
  }), [markers, hiddenLayers, hiddenPlayers, hiddenActions, hiddenCategories, instant, window, semantics]);
  // Ocultar la capa de destinos quita los marcadores, no la densidad.
  const density = useMemo(() => showDensity ? {
    ...orderDensity(markers.filter((marker): marker is Extract<Marker, { layer: "tactical.destinations" }> =>
      marker.layer === "tactical.destinations" &&
      !hiddenPlayers.has(marker.player) && !hiddenActions.has(marker.action) && orderInView(marker.t_ms, instant, window)),
      cellSize), size: cellSize,
  } : null, [showDensity, cellSize, markers, hiddenPlayers, hiddenActions, instant, window]);
  const screenMarkers = useMemo(() => {
    const fortificationSeqs = new Set(filtered.flatMap((marker) => marker.layer === "map.fortifications"
      ? [marker.seq, ...marker.repeat_seqs] : []));
    return filtered.flatMap((marker) => {
      if (marker.layer === "map.constructions" && fortificationSeqs.has(marker.seq)) return [];
      const screen = project(marker.point, dimension, view, orientation);
      const screenEnd = "end" in marker && marker.end ? project(marker.end, dimension, view, orientation) : undefined;
      const visible = screen.every((value) => value >= 0 && value <= 1) || (screenEnd &&
        screen.every((value, index) => Math.min(value, screenEnd[index]) <= 1 && Math.max(value, screenEnd[index]) >= 0));
      const building = "building_id" in marker ? semantics.get(marker.building_id ?? -1) : undefined;
      return visible ? [{ marker, screen, screenEnd, building }] : [];
    });
  }, [filtered, dimension, view, orientation, semantics]);
  const active = selected ? screenMarkers.find(({ marker }) => marker.key === selected) : undefined;
  if (selected && !active) select(null);
  const orders = useMemo(() => screenMarkers.map(({ marker }) => marker)
    .filter((marker): marker is OrderMarker => "seq" in marker)
    .sort((a, b) => b.t_ms - a.t_ms || b.seq - a.seq), [screenMarkers]);
  const listed = orders.slice(0, 50);
  const name = (id: number) => players.find(({ number }) => id === number)?.label ?? playerMessage(id);
  const hasLayer = Object.values(layers).some((layer) => layer != null);

  return <div className={`map-layout${expanded ? " map-expanded" : ""}`} ref={mapRoot} data-canvas={hasLayer || undefined}
    onKeyDown={(event) => { if (event.key === "Escape") select(null); }}>
    {(hasLayer || hasTime) && <div className="map-transport">
      {hasLayer && <div className="map-replay" aria-label={t.time}>
        <div className="map-replay-buttons" role="group" aria-label={t.tacticalText.replaySpeed}><button type="button" className="button" aria-pressed={playing} onClick={() => { if (!playing) { const start = instant >= end ? 0 : instant; clock.current.at = start; setTime(start); } setPlaying(!playing); }}>{playing ? t.tacticalText.pause : t.tacticalText.play}</button>
          {[1, 2, 4, 8, 16].map((value) => <button type="button" className="button" key={value} aria-label={`${value}×`} aria-pressed={speed === value} onClick={() => setSpeed(value)}>{value}×</button>)}
          <button type="button" className="button" onClick={() => seek(seekReplay(instant, -30_000, end))}>{t.tacticalText.backThirty}</button><button type="button" className="button" onClick={() => seek(seekReplay(instant, 30_000, end))}>{t.tacticalText.forwardThirty}</button>
          <button type="button" className="button" aria-label={t.tacticalText.previousReview} disabled={nextReviewTime(reviewTimes, instant, -1) === undefined} onClick={() => moveReview(-1)}>{t.tacticalText.previousReview}</button><button type="button" className="button" aria-label={t.tacticalText.nextReview} disabled={nextReviewTime(reviewTimes, instant, 1) === undefined} onClick={() => moveReview(1)}>{t.tacticalText.nextReview}</button>
          <button type="button" className="button" aria-pressed={expanded} onClick={toggleExpanded}>{expanded ? t.tacticalText.exitExpandedMap : t.tacticalText.expandMap}</button></div>
        <p className="caption">{t.tacticalText.replayNote}</p>
      </div>}
      {hasTime && <div className="map-time">
        <label htmlFor={slider}>{t.time}</label> <output htmlFor={slider}>{formatTime(instant / 1000)}</output>
          <input id={slider} type="range" min={0} max={end} value={instant} step={1} aria-describedby={help}
            aria-valuetext={formatTime(instant / 1000)} onChange={(event) => seek(event.currentTarget.valueAsNumber)}
            onKeyDown={(event) => {
              const delta = event.key === "ArrowRight" || event.key === "ArrowUp" ? 1000
                : event.key === "ArrowLeft" || event.key === "ArrowDown" ? -1000 : 0;
              if (delta) { event.preventDefault(); seek(instant + delta); }
            }} />
        <p id={help} className="caption">{t.timeNote}</p>
      </div>}
    </div>}
    {hasLayer && <div className="map-primary">
      <MapCanvas terrain={terrain} terrainShown={terrainShown} water={water} waterShown={waterShown} dimension={dimension}
        markers={screenMarkers} players={players} orientation={orientation} density={density}
        view={view} setView={setView} selected={active?.marker.key ?? null} select={(key) => { setPlaying(false); select(key); if (key) setSelectedMoment(null); }}
        overlays={{ contacts: tacticalVisible("tactical.contact") ? moments.contact : [],
          reviews: tacticalVisible("tactical.review_suggestions") ? moments.reviews : [],
          windows: tacticalVisible("tactical.windows") ? moments.windows : [] }} instant={instant} />
      <MapSelection marker={active?.marker} building={active?.building} name={name} clear={() => select(null)} />
      {tacticalVisible("tactical.building_links") && <MapBuildingLinks marker={active?.marker} orders={layers["tactical.building_links"]}
        players={players} hiddenPlayers={hiddenPlayers} selectOrder={(seq) => {
          const order = markers.find((marker): marker is OrderMarker => "seq" in marker && marker.seq === seq);
          if (order && order.point !== null) { if ("player" in order) setHiddenPlayers((previous) => { const next = new Set(previous); next.delete(order.player); return next; });
            setHiddenLayers((previous) => { const next = new Set(previous); next.delete("tactical.destinations"); return next; });
            if (order.layer === "tactical.destinations") setHiddenActions((previous) => { const next = new Set(previous); next.delete(order.action); return next; });
          seek(order.t_ms); select(order.key); setSelectedMoment(null); }
        }} />}
      <MapEvidence moment={selectedMoment} data={tactical} name={name} clear={() => setSelectedMoment(null)} hiddenPlayers={hiddenPlayers}
        selectOrder={(seq) => {
          const order = markers.find((marker): marker is OrderMarker => "seq" in marker && marker.seq === seq);
          if (order && order.point !== null) { if ("player" in order) setHiddenPlayers((previous) => { const next = new Set(previous); next.delete(order.player); return next; });
            setHiddenLayers((previous) => { const next = new Set(previous); next.delete("tactical.destinations"); return next; });
            if (order.layer === "tactical.destinations") setHiddenActions((previous) => { const next = new Set(previous); next.delete(order.action); return next; });
            seek(order.t_ms); select(order.key); setSelectedMoment(null); }
        }} />
      {tactical && <MapTimeline data={tactical} instant={instant} duration={end} name={name} selected={selectedMoment ? `${selectedMoment.kind}/${selectedMoment.row.id}` : null}
        hiddenPlayers={hiddenPlayers}
        windowsVisible={tacticalVisible("tactical.windows")} select={(moment) => {
          seek(moment.kind === "review" ? moment.row.t_ms : moment.row.start_ms); setSelectedMoment(moment); select(null);
        }} />}
      <MapLegend layers={layers} water={water !== null} />
    </div>}
    <div className="map-controls">
      {hasLayer && <label className="map-window">{t.orientation}
        <select value={orientation} onChange={(event) => setOrientation(event.currentTarget.value as Orientation)}>
          <option value="isometric">{t.isometric}</option>
          <option value="top_down">{t.topDown}</option>
        </select>
      </label>}
      <LayerControls layers={layers} hidden={hiddenLayers} toggleLayer={(id) => setHiddenLayers(toggle(hiddenLayers, id))}
        water={water !== null} showWater={waterShown} toggleWater={() => setShowWater(!showWater)}
        waterDisabled={!terrainShown || hiddenLayers.has("map.initial_resources")} />
      {categories.length > 0 && <fieldset className="map-category-controls"><legend>{t.categories}</legend>
        {categories.map((category) => <label key={category}>
          <input type="checkbox" checked={!hiddenCategories.has(category)}
            onChange={() => setHiddenCategories(toggle(hiddenCategories, category))} />
          <span aria-hidden="true" className="map-category-symbol">{buildingShapes[category]} {buildingGlyphs[category]}</span> {t.category[category]}
        </label>)}
      </fieldset>}
      {hasPlayers && <fieldset><legend>{t.players}</legend><div className="map-player-buttons">{players.map((player) =>
        <button type="button" className="button" key={player.number} aria-pressed={!hiddenPlayers.has(player.number)}
          onClick={() => setHiddenPlayers(toggle(hiddenPlayers, player.number))}>
          <i aria-hidden="true" style={{ background: player.color }} />{player.label}
        </button>)}</div></fieldset>}
      {layers["tactical.destinations"] != null && <>
        <label className="map-window">{t.window}
          <select value={window} onChange={(event) => setWindow(Number(event.currentTarget.value) as OrderWindow)}>
            <option value={60000}>{t.minute}</option><option value={300000}>{t.fiveMinutes}</option><option value={0}>{t.soFar}</option>
          </select>
        </label>
        <fieldset className="map-action-controls"><legend>{t.actions}</legend>{actions.map((action) => <label key={action}>
          <input type="checkbox" checked={!hiddenActions.has(action)} onChange={() => setHiddenActions(toggle(hiddenActions, action))} />
          <span aria-hidden="true">{actionGlyph[action]}</span> {t.action[action]}
        </label>)}</fieldset>
        <fieldset className="map-density-controls"><legend>{t.density}</legend>
          <label><input type="checkbox" checked={showDensity} onChange={(event) => setShowDensity(event.currentTarget.checked)} />
            {t.showDensity}</label>
          {showDensity && <><label className="map-window">{t.cellSize}
            <select value={cellSize} onChange={(event) => setCellSize(Number(event.currentTarget.value) as CellSize)}>
              {([4, 8, 16] as const).map((size) => <option key={size} value={size}>{t.densityTiles(size)}</option>)}
            </select>
          </label><p className="caption">{t.densityNote}</p></>}
        </fieldset>
      </>}
      {hasTime && <details className="method map-order-list"><summary>{t.orders} · {orders.length}</summary>
        {listed.length ? <><p className="caption">{t.orderCount(listed.length, orders.length)}</p>
          <ul>{listed.map((marker) => <li key={marker.key}>
            <button type="button" className="button" aria-pressed={marker.key === selected} onClick={() => { seek(marker.t_ms); select(marker.key); setSelectedMoment(null); }}>
              {formatTime(marker.t_ms / 1000)} · {name(marker.player)} · {markerDetail(marker,
                "building_id" in marker ? semantics.get(marker.building_id ?? -1) : undefined)} · {t.sequence} {marker.seq}
              {" "}<EvidenceTag evidence={marker.evidence} />
            </button>
          </li>)}</ul></> : <p className="caption">{t.noOrders}</p>}
      </details>}
    </div>
  </div>;
}

export function MatchMap({ seekRequest = null, onInstant }: {
  seekRequest?: SeekRequest; onInstant?: (seconds: number) => void;
} = {}) {
  const { id, match, players } = useMatch();
  const model = useMapEngines(id);
  const { spatial, tactical } = model.engines;
  const layers = useMemo(() => mapLayers(
    spatial.response?.status === "ok" || spatial.response?.status === "gated" ? spatial.response : null,
    tactical.response?.status === "ok" || tactical.response?.status === "gated" ? tactical.response : null,
  ), [spatial.response, tactical.response]);
  if (!model.show) return null;
  return <Panel title={t.title} subtitle={t.subtitle}>
    <div className="match-map">
      <EngineNotices model={model} />
      {!model.experimental && <p className="caption">{t.buildingOrderNote}</p>}
      {Object.values(layers).some((layer) => layer !== undefined) &&
        <MapInteractive key={id} layers={layers} players={players} buildings={spatial.response?.buildings ?? []}
          duration={numeric(match.header.duration_s)} seekRequest={seekRequest} onInstant={onInstant} />}
      {model.responses.map((response) => <EngineLimitations key={response.engine} response={response} />)}
    </div>
  </Panel>;
}

