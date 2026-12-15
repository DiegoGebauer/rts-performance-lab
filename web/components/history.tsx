"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getHistory, matchPath, requestMessage, type HistoryPage } from "../lib/api";
import { Metric } from "./metric";
import { Button } from "./ui";
import { presentMetric, type MetricData } from "../lib/evidence";
import { modeLabel } from "../lib/match-labels";

const fallback = "Desconocido";

function HistoryMetric({ data }: { data?: MetricData }) {
  if (!presentMetric(data ?? { value: null, evidence: "unknown", note: null, unit: null }).available) {
    return <span className="metric" data-evidence="unknown">{fallback}</span>;
  }
  return <Metric data={data} />;
}

function displayedDate(value: string | null) {
  if (!value) return "Fecha desconocida";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "Fecha desconocida" : new Intl.DateTimeFormat("es-CL", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function History() {
  const [page, setPage] = useState<HistoryPage | null>(null);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState<{ offset: number; message: string } | null>(null);
  const loading = page?.offset !== offset;

  useEffect(() => {
    const controller = new AbortController();
    getHistory(offset, controller.signal).then((result) => {
      setPage(result);
      setError(null);
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError({ offset, message: requestMessage(reason) });
    });
    return () => controller.abort();
  }, [offset]);

  if (loading && !page) return <p role="status">Cargando historial…</p>;
  if (error?.offset === offset) return <p role="alert">{error.message}</p>;
  if (!page || loading) return <p role="status">Cargando historial…</p>;
  return <div className="history-page">
    <header className="page-heading"><h1>Historial</h1><p>Partidas analizadas en este equipo.</p></header>
    <section className="obsidian-panel history-totals" aria-label="Totales del historial">
      <p>Victorias <strong>{page.wins}</strong></p><p>Derrotas <strong>{page.losses}</strong></p><p>Desconocidas <strong>{page.unknown}</strong></p>
    </section>
    {page.games.some((game) => game.me === null) && <p className="history-identity">En partidas sin identidad, elige tu perspectiva en la página de esa partida.</p>}
    {page.games.length === 0 ? <section className="obsidian-panel"><p>Todavía no hay partidas en el historial.</p><Link href="/">Subir una grabación</Link></section> : <>
      <ol className="history-list">{page.games.map((game, index) => {
        const selected = game.files.find((file) => file.player === game.me && file.analysis === "current")
          ?? game.files.find((file) => file.analysis === "current");
        const hasOutdated = !selected && game.files.some((file) => file.analysis === "outdated");
        return <li className="obsidian-panel history-game" key={`${game.files[0]?.match_id ?? "game"}-${index}`}>
          <div className="history-game-heading"><h2>{displayedDate(game.played_at)}</h2>
            <span className="history-result" data-evidence={game.result_evidence}>{game.result === "win" ? "Victoria" : game.result === "loss" ? "Derrota" : fallback}</span></div>
          <dl className="history-facts">
            <div><dt>Mapa</dt><dd><HistoryMetric data={game.map} /></dd></div>
            <div><dt>Modo</dt><dd><HistoryMetric data={{ ...game.mode, value: modeLabel(game.mode.value) }} /></dd></div>
            <div><dt>Mi civilización</dt><dd><HistoryMetric data={game.my_civ} /></dd></div>
            <div><dt>Civilizaciones rivales</dt><dd>{game.opponent_civs?.length ? game.opponent_civs.map((metric, i) => <span key={i}><HistoryMetric data={metric} /></span>) : fallback}</dd></div>
            <div><dt>Rating</dt><dd><HistoryMetric data={game.rating} /></dd></div>
            <div><dt>Duración</dt><dd><HistoryMetric data={game.duration_s} /></dd></div>
            <div><dt>Build</dt><dd><HistoryMetric data={game.build} /></dd></div>
            <div><dt>Perspectivas</dt><dd>{game.files.length || fallback}</dd></div>
          </dl>
          {selected ? <Link href={matchPath(selected.match_id)}>Ver análisis</Link>
            : hasOutdated ? <p>El análisis está desactualizado. Vuelve a subir la grabación para consultarlo.</p>
              : <p>El análisis no está disponible.</p>}
        </li>;
      })}</ol>
      <nav className="history-pagination" aria-label="Paginación del historial">
        <Button type="button" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - 50))}>Anterior</Button>
        <span>{offset + 1}–{Math.min(offset + page.games.length, page.total)} de {page.total}</span>
        <Button type="button" disabled={offset + 50 >= page.total || loading} onClick={() => setOffset(offset + 50)}>Siguiente</Button>
      </nav>
    </>}
  </div>;
}
