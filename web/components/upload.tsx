"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import { errorMessage, getJob, matchPath, requestMessage, uploadReplay } from "../lib/api";
import { Button } from "./ui";

const maxBytes = 25 * 1024 * 1024;
const pollLimitMs = 3 * 60_000;
const labels = { idle: "En cola", uploading: "Subiendo", queued: "En cola", running: "Analizando", done: "Listo", duplicate: "Ya estaba", failed: "Falló" };
type Status = keyof typeof labels;
type Item = { file: File; status: Status; message?: string; matchId?: string };

function wait(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    if (signal.aborted) return resolve();
    const timer = window.setTimeout(finish, ms);
    signal.addEventListener("abort", finish, { once: true });
    function finish() { window.clearTimeout(timer); signal.removeEventListener("abort", finish); resolve(); }
  });
}

const finished = (item: Item) => item.status === "done" || item.status === "duplicate";

function invalidMessage(file: File) {
  if (!file.name.toLowerCase().endsWith(".aoe2record")) return errorMessage("bad_extension");
  if (file.size > maxBytes) return "El archivo supera 25 MiB. Elige una grabación más pequeña.";
  return null;
}

export function Upload() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const active = useRef<AbortController | null>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [elapsed, setElapsed] = useState(0);
  const [dragging, setDragging] = useState(false);
  const [tooMany, setTooMany] = useState(false);
  const multi = items.length > 1;
  const busy = items.some((item) => ["uploading", "queued", "running"].includes(item.status));
  const single = items[0];
  const pending = items.some((item) => !finished(item) && !invalidMessage(item.file));
  const singleBusy = items.length === 1 && ["uploading", "queued", "running"].includes(single?.status ?? "");

  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    if (!busy) return;
    const start = performance.now();
    const timer = window.setInterval(() => setElapsed(Math.floor((performance.now() - start) / 1000)), 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  function select(files: FileList | null) {
    if (!files?.length || active.current) return;
    setTooMany(files.length > 50);
    if (files.length > 50) { setItems([]); return; }
    const chosen = Array.from(files);
    setItems(chosen.map((file) => {
      const message = invalidMessage(file);
      return { file, status: message ? "failed" : "idle", message: message ?? undefined };
    }));
  }

  function drop(event: DragEvent) { event.preventDefault(); setDragging(false); select(event.dataTransfer.files); }
  function update(index: number, changes: Partial<Item>) {
    setItems((current) => current.map((item, i) => i === index ? { ...item, ...changes } : item));
  }

  async function process(file: File, index: number, signal: AbortSignal) {
    update(index, { status: "uploading" });
    try {
      const upload = await uploadReplay(file, AbortSignal.any([signal, AbortSignal.timeout(60_000)]));
      if (signal.aborted) return;
      if (upload.duplicate && upload.match_id) {
        if (items.length === 1) { router.push(matchPath(upload.match_id)); return; }
        update(index, { status: "duplicate", matchId: upload.match_id });
        return;
      }
      if (!upload.job_id) { update(index, { status: "failed", message: errorMessage(undefined) }); return; }
      update(index, { status: "queued" });
      const deadline = AbortSignal.timeout(pollLimitMs);
      const polling = AbortSignal.any([signal, deadline]);
      try {
        while (!polling.aborted) {
          await wait(1000, polling);
          if (polling.aborted) break;
          const job = await getJob(upload.job_id, AbortSignal.any([polling, AbortSignal.timeout(10_000)]));
          if (polling.aborted) break;
          if (job.status === "done" && job.match_id) {
            if (items.length === 1) {
              update(index, { status: "done", matchId: job.match_id });
              await wait(1000, signal);
              if (!signal.aborted) router.push(matchPath(job.match_id));
              return;
            }
            update(index, { status: "done", matchId: job.match_id });
            return;
          }
          if (job.status === "failed" || job.status === "done") {
            update(index, { status: "failed", message: errorMessage(job.error?.code) });
            return;
          }
          update(index, { status: job.status });
        }
      } catch (error) { if (!polling.aborted) throw error; }
      if (!signal.aborted) update(index, { status: "failed", message: "Se alcanzó el tiempo de espera de la página. La API puede seguir procesando. Vuelve a subir el archivo más tarde." });
    } catch (error) { if (!signal.aborted) update(index, { status: "failed", message: requestMessage(error) }); }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!items.length || active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setElapsed(0);
    if (items.length === 1) {
      const error = invalidMessage(items[0].file);
      if (error) { update(0, { status: "failed", message: error }); active.current = null; return; }
      await process(items[0].file, 0, controller.signal);
    } else {
      for (let index = 0; index < items.length && !controller.signal.aborted; index++) {
        if (finished(items[index]) || invalidMessage(items[index].file)) continue;
        await process(items[index].file, index, controller.signal);
      }
    }
    active.current = null;
  }

  const completedSingle = items.length === 1 && ["done", "duplicate"].includes(single?.status ?? "");
  return <form className="upload-form" onSubmit={submit}>
    <section className="dropzone" aria-labelledby="upload-label" data-dragging={dragging}
      onDragOver={(event) => { event.preventDefault(); if (!active.current) setDragging(true); }}
      onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }} onDrop={drop}>
      <h2 id="upload-label">Arrastra la grabación aquí</h2>
      <p id="upload-help">Archivos .aoe2record de hasta 25 MiB cada uno; máximo 50 por tanda.</p>
      <input ref={input} type="file" multiple className="sr-only" tabIndex={-1} aria-label="Grabación de la partida"
        aria-describedby="upload-help" accept=".aoe2record" disabled={busy || completedSingle}
        onChange={(event) => { select(event.currentTarget.files); event.currentTarget.value = ""; }} />
      <Button type="button" aria-describedby="upload-help" disabled={busy || completedSingle} onClick={() => input.current?.click()}>Elegir archivo</Button>
    </section>
    <div className="upload-actions">
      <Button className="button-primary" type="submit" disabled={!pending || busy}>Analizar grabación</Button>
      <span aria-live="polite">{items.length === 1 && single.status === "idle" ? "Grabación seleccionada" : ""}</span>
    </div>
    {tooMany && <p role="alert">Puedes seleccionar como máximo 50 grabaciones por tanda.</p>}
    {items.length > 1 && <p className="upload-note">Mantén esta página abierta hasta que termine la tanda. Si sales, se cancela lo pendiente.</p>}
    {items.length > 1 && <ul className="upload-list" aria-label="Estado de las grabaciones">{items.map((item, index) => <li key={`${item.file.name}-${index}`}>
      <div><strong>{item.file.name}</strong><span>{labels[item.status]}</span>{item.message && <span>{item.message}</span>}</div>
      {item.matchId && <Link href={matchPath(item.matchId)}>Ver análisis</Link>}
    </li>)}</ul>}
    {items.length === 1 && single.status !== "idle" && <div className="upload-status" aria-live="polite" aria-atomic="true"><p className="status-line">
      {singleBusy && <span className="processing-indicator" aria-hidden="true" data-testid="processing-indicator" />}
      <strong>{labels[single.status]}</strong>{single.status === "failed" && <span>{single.message}</span>}
    </p></div>}
    {singleBusy && <p className="elapsed">Tiempo transcurrido: {elapsed} s</p>}
    {completedSingle && single.matchId && <Link href={matchPath(single.matchId)}>Ver análisis</Link>}
    {multi && !busy && <Link href="/historial">Ver historial</Link>}
  </form>;
}
