"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { getBuildPage } from "../lib/api";
import { buildRows, type BuildEvent } from "../lib/build-order";
import { type Age, type EventKind } from "../lib/match-events";
import { ageMessages, en, eventMessages, formatTime, orderCountMessage } from "../lib/messages/en";
import { EventFilters, OrderIcon } from "./events";
import { EvidenceTag, Methodology, Panel, PlayerKey } from "./obsidian";
import { useReviewData } from "./obsidian/match-data";

export function BuildOrder() {
  const { all } = useReviewData();
  const playerFilter = useId();
  const [player, setPlayer] = useState<number>();
  const [age, setAge] = useState<Age | "">("");
  const [kind, setKind] = useState<EventKind | "">("");
  const [villagers, setVillagers] = useState(true);
  const [houses, setHouses] = useState(true);
  const [farms, setFarms] = useState(true);

  return <Panel title={en.buildOrder} subtitle={en.buildIntro}>
    <EventFilters english age={age} kind={kind} kinds={["age", "build", "research", "train"]} onAge={setAge} onKind={setKind}>
      <div className="filter-field">
        <label htmlFor={playerFilter}>{en.participant}</label>
        <select id={playerFilter} value={player ?? ""} onChange={(e) => setPlayer(e.target.value ? Number(e.target.value) : undefined)}>
          <option value="">{en.allParticipants}</option>
          {all.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </select>
      </div>
      <label><input type="checkbox" checked={villagers} onChange={(e) => setVillagers(e.target.checked)} /> {en.groupedVillagers}</label>
      <label><input type="checkbox" checked={houses} onChange={(e) => setHouses(e.target.checked)} /> {en.groupedHouses}</label>
      <label><input type="checkbox" checked={farms} onChange={(e) => setFarms(e.target.checked)} /> {en.showFarms}</label>
    </EventFilters>
    <BuildRows key={player ?? "all"} playerId={player} age={age} kind={kind} villagers={villagers} houses={houses} farms={farms} />
    <Methodology><p>{en.buildMethod}</p></Methodology>
  </Panel>;
}

function BuildRows({ playerId, age, kind, villagers, houses, farms }: {
  playerId?: number; age: Age | ""; kind: EventKind | ""; villagers: boolean; houses: boolean; farms: boolean;
}) {
  const { id, match, all } = useReviewData();
  const [events, setEvents] = useState<BuildEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const request = useRef<AbortController | null>(null);

  const load = useCallback((offset: number) => {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    void getBuildPage(id, offset, controller.signal, playerId).then((page) => {
      if (controller.signal.aborted) return;
      if (page.offset !== offset || (!page.rows.length && offset < page.total)) {
        setError(true);
        return;
      }
      setEvents((previous) => offset ? [...previous, ...page.rows] : page.rows);
      setTotal(page.total);
    }).catch(() => {
      if (!controller.signal.aborted) setError(true);
    }).finally(() => {
      if (request.current === controller) {
        request.current = null;
        setLoading(false);
      }
    });
  }, [id, playerId]);

  useEffect(() => {
    load(0);
    return () => {
      request.current?.abort();
      request.current = null;
    };
  }, [load]);

  const entries = events.filter((row) => (!age || age === row.age) && (!kind || kind === row.kind) &&
    (farms || row.kind !== "build" || !/farm|wall|granja|muro/i.test(row.what ?? "")));
  const players = playerId === undefined ? all : all.filter((player) => player.id === playerId);
  return <>
    {error && <p role="alert" className="notice">{en.buildError}</p>}
    <p role="status" className="caption">{loading ? en.loadingOrders : orderCountMessage(events.length, total)}</p>
    {!loading && !error && !entries.length && <p className="empty">{en.noBuild}</p>}
    <div className="event-columns">
      {players.map((player) => {
        const rows = buildRows(entries.filter((event) => event.player === player.id), villagers, houses);
        if (!rows.length) return null;
        const units = match.military.units.filter((unit) => unit.player === player.id);
        return <section className="event-column" key={player.id} style={{ borderTopColor: player.color }}>
          <h3><PlayerKey player={player} /></h3>
          <ol>{rows.map((row, index) => {
            const first = row.kind === "train" && units.some((unit) => unit.first_order_s === row.t_s &&
              unit.unit && row.what?.replace(/ x\d+.*$/, "") === unit.unit);
            const marker = row.kind === "age" ? en.ageUpOrder : first ? en.firstUnit : null;
            return <li key={index} data-evidence={row.evidence} data-strategic={marker ? true : undefined}>
              <time>{formatTime(row.t_s)}</time><OrderIcon kind={row.kind} name={row.what} />
              <div><span>{row.label}</span> <EvidenceTag evidence={row.evidence} />
                <small>{ageMessages[row.age]} · {eventMessages[row.kind]}{marker && <> · <strong>{marker}</strong></>}</small></div>
            </li>;
          })}</ol>
        </section>;
      })}
    </div>
    {(events.length < total || error) && <button className="button" disabled={loading} onClick={() => {
      setLoading(true);
      setError(false);
      load(events.length);
    }}>{error ? en.retry : en.loadMore}</button>}
  </>;
}
