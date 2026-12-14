"use client";

import { useId, useMemo, useState } from "react";
import type { components } from "../../lib/api-types";
import {
  actions, initialViewport, locateRows, orderInView, probableWater, project, visibleCapabilities,
  type Action, type MapCapability, type Marker, type OrderMarker, type OrderWindow,
} from "../../lib/map";
import { formatTime, mapText as t, playerMessage } from "../../lib/messages/en";
import { useMatch, type Participant } from "../match";
import { EvidenceTag, Panel } from "./index";
import { numeric } from "./match-data";
import { actionGlyph, MapCanvas, resourceColors } from "./map-canvas";
import { EngineLimitations, EngineNotices, useMapEngines } from "./map-engines";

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
  };
}

type Layers = ReturnType<typeof mapLayers>;
const layerIds = Object.keys(mapLayers(null, null)) as MapCapability[];
const glyph: Partial<Record<MapCapability, string>> = {
  "map.town_centers": "◯", "map.initial_resources": "■","map.constructions": "□", "map.fortifications": "⛨",
};

function markerTitle(marker: Marker) {
  switch (marker.layer) {
    case "map.town_centers": return t.townCenter;
    case "map.initial_resources": return t.resource[marker.type];
    case "map.constructions": return t.construction;
    case "map.fortifications": return t.fortification;
    case "tactical.destinations": return t.destination;
  }
}

function markerDetail(marker: OrderMarker) {
  if (marker.layer === "tactical.destinations") return t.action[marker.action];
  return marker.building_id === null ? t.unknownBuilding : t.building(marker.building_id);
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
      {water && <li><span className="map-water-key" aria-hidden="true" /> <strong>{t.water}</strong> · {t.waterNote} <EvidenceTag evidence="estimated" /></li>}
    </ul>
  </details>;
}

function MapSelection({ marker, name }: { marker: Marker | undefined; name: (player: number) => string }) {
  return <div className="map-selection" aria-live="polite">
    {marker && <section aria-label={t.selection}>
      <h3>{markerTitle(marker)} <EvidenceTag evidence={marker.evidence} /></h3>
      <p>{"player" in marker && <>{name(marker.player)} · </>}
        {t.tile} {t.atTile(marker.point[0], marker.point[1])}
        {"seq" in marker ? <> · {t.accordingTo(marker.t_ms)} · {t.sequence} {marker.seq} · {markerDetail(marker)}</> : <> · {t.initial}</>}
      </p>
      {marker.layer === "map.fortifications" && marker.nominal && <p>
        {t.range} {marker.nominal.range} {t.rangeUnit}
        {marker.nominal.min_range > 0 && <> · {t.minimumRange} {marker.nominal.min_range} {t.rangeUnit}</>}
        {" "}<EvidenceTag evidence={marker.nominal.evidence} />
      </p>}
    </section>}
  </div>;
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

function MapInteractive({ layers, players, duration }: { layers: Layers; players: Participant[]; duration: number | null }) {
  const { markers, latest, dimension } = useMemo(() => geometry(layers), [layers]);
  const [hiddenLayers, setHiddenLayers] = useState<ReadonlySet<MapCapability>>(new Set());
  const [hiddenPlayers, setHiddenPlayers] = useState<ReadonlySet<number>>(new Set());
  const [hiddenActions, setHiddenActions] = useState<ReadonlySet<Action>>(new Set());
  const [showWater, setShowWater] = useState(true);
  const [time, setTime] = useState<number | null>(null);
  const [window, setWindow] = useState<OrderWindow>(60_000);
  const [view, setView] = useState(initialViewport);
  const [selected, select] = useState<string | null>(null);
  const help = useId();
  const slider = useId();
  // La duración de cabecera viene redondeada a segundos: no debe dejar fuera la última orden.
  const end = Math.max(latest, Math.round((duration ?? 0) * 1000));
  const instant = Math.min(time ?? end, end);
  const terrain = layers["map.terrain"] ?? null;
  const resources = layers["map.initial_resources"];
  const water = useMemo(() => terrain && resources ? probableWater(terrain, resources) : null, [terrain, resources]);
  const terrainShown = !hiddenLayers.has("map.terrain");
  const waterShown = !!water && showWater && terrainShown && !hiddenLayers.has("map.initial_resources");
  const hasTime = layers["map.constructions"] != null || layers["map.fortifications"] != null || layers["tactical.destinations"] != null;
  const hasPlayers = hasTime || layers["map.town_centers"] != null;
  const screenMarkers = useMemo(() => markers.flatMap((marker) => {
    if (hiddenLayers.has(marker.layer) || ("player" in marker && hiddenPlayers.has(marker.player))) return [];
    if (marker.layer === "tactical.destinations" &&
      (hiddenActions.has(marker.action) || !orderInView(marker.t_ms, instant, window))) return [];
    if ("seq" in marker && !orderInView(marker.t_ms, instant)) return [];
    const screen = project(marker.point, dimension, view);
    return screen.every((value) => value >= 0 && value <= 1) ? [{ marker, screen }] : [];
  }), [markers, hiddenLayers, hiddenPlayers, hiddenActions, instant, window, dimension, view]);
  const active = selected ? screenMarkers.find(({ marker }) => marker.key === selected)?.marker : undefined;
  if (selected && !active) select(null);
  const orders = useMemo(() => screenMarkers.map(({ marker }) => marker)
    .filter((marker): marker is OrderMarker => "seq" in marker)
    .sort((a, b) => b.t_ms - a.t_ms || b.seq - a.seq), [screenMarkers]);
  const listed = orders.slice(0, 50);
  const name = (id: number) => players.find(({ number }) => id === number)?.label ?? playerMessage(id);
  const hasLayer = Object.values(layers).some((layer) => layer != null);

  return <div className="map-layout" data-canvas={hasLayer || undefined}>
    {hasLayer && <div className="map-primary">
      <MapCanvas terrain={terrain} terrainShown={terrainShown} water={water} waterShown={waterShown} dimension={dimension}
        markers={screenMarkers} players={players} view={view} setView={setView} selected={active?.key ?? null} select={select} />
      <MapSelection marker={active} name={name} />
      <MapLegend layers={layers} water={water !== null} />
    </div>}
    <div className="map-controls">
      <LayerControls layers={layers} hidden={hiddenLayers} toggleLayer={(id) => setHiddenLayers(toggle(hiddenLayers, id))}
        water={water !== null} showWater={waterShown} toggleWater={() => setShowWater(!showWater)}
        waterDisabled={!terrainShown || hiddenLayers.has("map.initial_resources")} />
      {hasPlayers && <fieldset><legend>{t.players}</legend><div className="map-player-buttons">{players.map((player) =>
        <button type="button" className="button" key={player.number} aria-pressed={!hiddenPlayers.has(player.number)}
          onClick={() => setHiddenPlayers(toggle(hiddenPlayers, player.number))}>
          <i aria-hidden="true" style={{ background: player.color }} />{player.label}
        </button>)}</div></fieldset>}
      {hasTime && <div className="map-time">
        <label htmlFor={slider}>{t.time}</label> <output htmlFor={slider}>{formatTime(instant / 1000)}</output>
          <input id={slider} type="range" min={0} max={end} value={instant} step={1} aria-describedby={help}
            aria-valuetext={formatTime(instant / 1000)} onChange={(event) => setTime(event.currentTarget.valueAsNumber)}
            onKeyDown={(event) => {
              const delta = event.key === "ArrowRight" || event.key === "ArrowUp" ? 1000
                : event.key === "ArrowLeft" || event.key === "ArrowDown" ? -1000 : 0;
              if (delta) { event.preventDefault(); setTime(Math.min(end, Math.max(0, instant + delta))); }
            }} />
        <p id={help} className="caption">{t.timeNote}</p>
      </div>}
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
      </>}
      {hasTime && <details className="method map-order-list"><summary>{t.orders} · {orders.length}</summary>
        {listed.length ? <><p className="caption">{t.orderCount(listed.length, orders.length)}</p>
          <ul>{listed.map((marker) => <li key={marker.key}>
            <button type="button" className="button" aria-pressed={marker.key === selected} onClick={() => select(marker.key)}>
              {formatTime(marker.t_ms / 1000)} · {name(marker.player)} · {markerDetail(marker)} · {t.sequence} {marker.seq}
              {" "}<EvidenceTag evidence={marker.evidence} />
            </button>
          </li>)}</ul></> : <p className="caption">{t.noOrders}</p>}
      </details>}
    </div>
  </div>;
}

export function MatchMap() {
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
      {Object.values(layers).some((layer) => layer !== undefined) &&
        <MapInteractive key={id} layers={layers} players={players} duration={numeric(match.header.duration_s)} />}
      {model.responses.map((response) => <EngineLimitations key={response.engine} response={response} />)}
    </div>
  </Panel>;
}

