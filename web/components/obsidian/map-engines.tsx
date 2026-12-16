"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getMap, getTactical } from "../../lib/api";
import { visibleCapabilities, type EngineResponse, type MapCapability } from "../../lib/map";
import { en, mapLimitationMessage, mapReasonMessage, mapText as t } from "../../lib/messages/en";

function useEngine<T extends EngineResponse>(id: string, request: (id: string, signal: AbortSignal) => Promise<T>) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ id: string; attempt: number; response: T | null }>();
  useEffect(() => {
    const controller = new AbortController();
    const settle = (response: T | null) => {
      if (!controller.signal.aborted) setResult({ id, attempt, response });
    };
    void request(id, controller.signal).then(settle, () => settle(null));
    return () => controller.abort();
  }, [id, attempt, request]);
  return {
    response: result?.id === id ? result.response : undefined,
    pending: result?.id !== id || result.attempt !== attempt,
    retry: () => setAttempt((value) => value + 1),
  };
}

export function useMapEngines(id: string) {
  const spatial = useEngine(id, getMap);
  const tactical = useEngine(id, getTactical);
  const engines = { spatial, tactical };
  const ready = spatial.response !== undefined && tactical.response !== undefined;
  const responses = [spatial.response, tactical.response].filter(
    (response): response is EngineResponse => !!response && visibleCapabilities(response).length > 0);
  return { engines, responses, show: ready && responses.length > 0,
    experimental: responses.some((response) => visibleCapabilities(response).some(({ state }) => state === "experimental")) };
}

export type MapEngines = ReturnType<typeof useMapEngines>;

export function EngineNotices({ model }: { model: MapEngines }) {
  return <>
    {model.experimental && <details className="caption map-experimental">
      <summary><strong>{t.experimental}</strong> {" \u00b7 "}{t.experimentalNote}</summary>
      <p>{t.buildingOrderNote}</p>
    </details>}
    {Object.entries(model.engines).map(([engine, { response, pending, retry }]) => {
      let label = engine === "spatial" ? t.spatial : t.tactical;
      if (response === null) return <div key={engine} className="map-engine-notice">
        <p><strong>{label}</strong> · {t.requestFailed}</p>
        <button type="button" className="button" disabled={pending} onClick={retry}>{pending ? t.retrying : t.retry}</button>
      </div>;
      if (!response || response.status === "ok" || !visibleCapabilities(response).length) return null;
      // Si los dos motores comparten estado y motivo, se avisa una sola vez.
      const twin = model.responses.find((other) => other.engine !== response.engine
        && other.status === response.status && other.reason === response.reason);
      if (twin) {
        if (engine !== "spatial") return null;
        label = t.bothEngines;
      }
      return <div key={engine} className="map-engine-notice">
        <p><strong>{label}</strong> · {response.status === "gated" ? t.gated : <>
          {response.status === "failed" && <>{t.failed}. </>}{mapReasonMessage(response.reason)}
        </>}</p>
        {response.status === "not_computed" && (response.reason === "reupload_required" || response.reason === "catalog_changed")
          && <Link href="/">{t.reupload}</Link>}
      </div>;
    })}
  </>;
}

const layerLimit: Partial<Record<EngineResponse["limitations"][number], MapCapability>> = {
  effective_range_unknown: "map.fortifications",
  initial_resources_only: "map.initial_resources",
  terrain_unavailable: "map.terrain",
  town_centers_unavailable: "map.town_centers",
  constructions_unavailable: "map.constructions",
  ordered_destinations_only: "tactical.destinations",
  initial_objects_unavailable: "map.initial_resources",
  initial_objects_unverified_save: "map.initial_resources",
};

export function EngineLimitations({ response }: { response: EngineResponse }) {
  const visible = new Set(visibleCapabilities(response).map(({ id }) => id));
  const limits = new Set(response.limitations.flatMap((code) => {
    const layer = layerLimit[code];
    return !layer || visible.has(layer) ? [mapLimitationMessage(code, response.engine)] : [];
  }));
  return limits.size > 0 && <details className="method">
    <summary>{response.engine === "spatial" ? t.spatial : t.tactical} · {t.limitations}</summary>
    <ul>{[...limits].map((text) => <li key={text}>{text}</li>)}</ul>
  </details>;
}

export function EngineFacts({ response }: { response: EngineResponse }) {
  return <section className="map-engine-facts">
    <h3>{response.engine === "spatial" ? t.spatial : t.tactical}</h3>
    <dl className="fact-list">
      <div><dt>{en.engine}</dt><dd>{response.engine}</dd></div>
      <div><dt>{t.version}</dt><dd>{response.engine_version}</dd></div>
      <div><dt>{t.configuration}</dt><dd>{response.configuration}</dd></div>
      <div><dt>{en.catalog}</dt><dd>{response.catalog_id ?? (response.engine === "tactical" ? t.noCatalogByDesign : t.noCatalog)}</dd></div>
      <div><dt>{t.status}</dt><dd>{t.result[response.status]}</dd></div>
      {visibleCapabilities(response).map(({ id, state }) => <div key={id}>
        <dt>{t.layer[id]}</dt><dd>{t.state[state]}</dd>
      </div>)}
    </dl>
    <EngineLimitations response={response} />
  </section>;
}

