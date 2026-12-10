"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { getBuildPage, requestMessage } from "../lib/api";
import { buildRows, type BuildEvent } from "../lib/build-order";
import { ageNames, clock, eventKinds, type Age, type EventKind } from "../lib/match-events";
import { EventFilters, OrderIcon } from "./events";
import { PlayerKey, useMatch } from "./match";
import { Empty, EvidenceMark, Method } from "./metric";
import { Section } from "./sections";

export function BuildOrder() {
  const { id, match, players } = useMatch();
  const [events, setEvents] = useState<BuildEvent[]>([]);
  const [total, setTotal] = useState(Object.values(match.build_order_totals).reduce((sum, n) => sum + n, 0));
  const [age, setAge] = useState<Age | "">("");
  const [kind, setKind] = useState<EventKind | "">("");
  const [villagers, setVillagers] = useState(true);
  const [houses, setHouses] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);

  const load = useCallback((offset: number) => {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    return getBuildPage(id, offset, controller.signal).then((page) => {
      if (controller.signal.aborted) return;
      if (page.offset !== offset || (!page.rows.length && offset < page.total)) {
        setError("La API devolvió una página incompleta. Intenta cargarla de nuevo.");
        return;
      }
      setEvents((previous) => offset ? [...previous, ...page.rows] : page.rows);
      setTotal(page.total);
    }).catch((cause) => {
      if (!controller.signal.aborted) setError(requestMessage(cause));
    }).finally(() => {
      if (request.current === controller) {
        request.current = null;
        setLoading(false);
      }
    });
  }, [id]);

  useEffect(() => {
    void load(0);
    return () => {
      request.current?.abort();
      request.current = null;
    };
  }, [load]);

  const entries = events.filter((row) => (!age || age === row.age) && (!kind || kind === row.kind));
  const empty = total === 0 ? match.compatibility.suppressed.find((s) => s.field === "build_order")?.reason
    ?? "El análisis no incluye órdenes de construcción, investigación ni producción."
    : "Ninguna orden cargada coincide con los filtros. Puedes cargar más y mantener los filtros.";
  return <Section title="Build order">
    <p className="section-note">Órdenes registradas por participante, en orden de partida.</p>
    <EventFilters age={age} kind={kind} kinds={["age", "build", "research", "train"]} onAge={setAge} onKind={setKind}>
      <label><input type="checkbox" checked={villagers} onChange={(e) => setVillagers(e.target.checked)} /> Agrupar aldeanos</label>
      <label><input type="checkbox" checked={houses} onChange={(e) => setHouses(e.target.checked)} /> Compactar casas</label>
    </EventFilters>
    {error && <div className="notice"><p role="alert">{error}</p><Link href="/">Subir grabación</Link></div>}
    <div className="build-toolbar">
      <p role="status">{loading && <span className="processing-indicator" aria-hidden="true" />}
        {loading ? "Cargando órdenes · " : ""}{events.length} de {total} órdenes</p>
    </div>
    {!loading && !error && !entries.length && <Empty reason={empty} />}
    <div className="event-columns">
      {players.map((player) => {
        const rows = buildRows(entries.filter((event) => event.player === player.number), villagers, houses);
        return <section className="event-column" key={player.number} style={{ borderTopColor: player.color }}>
          <h2><PlayerKey player={player} /></h2>
          {rows.length ? <ol>{rows.map((row, i) =>
            <li key={i} data-evidence={row.evidence} title={`${eventKinds[row.kind].label} · ${ageNames[row.age]}`}>
              <time>{clock(row.t_s)}</time><OrderIcon kind={row.kind} name={row.what} />
              <div><span>{row.label}</span> <EvidenceMark evidence={row.evidence} />
                <small>{ageNames[row.age]} · {eventKinds[row.kind].label}</small></div>
            </li>)}</ol> : !loading && entries.length > 0 && <Empty reason="Sin órdenes cargadas para este participante con los filtros actuales." />}
        </section>;
      })}
    </div>
    {(events.length < total || error) && <div>
      <button className="button" disabled={loading} onClick={() => {
        setLoading(true);
        setError("");
        void load(events.length);
      }}>{error ? "Volver a intentar" : "Cargar más"}</button>
    </div>}
    <Method><p>Los filtros se aplican a las filas cargadas. La agrupación une órdenes del mismo tipo y participante si el hueco entre ellas es de hasta 60 s, aunque haya otras acciones entre medias. El contador usa filas originales.</p>
      <p>Si la cantidad de una orden de producción tiene dos lecturas, se muestra «total o por edificio».</p></Method>
  </Section>;
}
