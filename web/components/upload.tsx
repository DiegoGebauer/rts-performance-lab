"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import { errorMessage, getJob, matchPath, requestMessage, uploadReplay } from "../lib/api";
import { Button } from "./ui";

const maxBytes = 25 * 1024 * 1024;
const pollLimitMs = 3 * 60_000;
const labels = {
  uploading: "Subiendo grabación",
  queued: "En cola",
  running: "Analizando",
  done: "Listo",
  failed: "Falló",
};

type State =
  | { status: "idle" | "uploading" | "queued" | "running" }
  | { status: "done"; matchId: string }
  | { status: "failed"; message: string };

function wait(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    if (signal.aborted) {
      resolve();
      return;
    }
    const timer = window.setTimeout(finish, ms);
    signal.addEventListener("abort", finish, { once: true });

    function finish() {
      window.clearTimeout(timer);
      signal.removeEventListener("abort", finish);
      resolve();
    }
  });
}

export function Upload() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const active = useRef<AbortController | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [state, setState] = useState<State>({ status: "idle" });
  const [elapsed, setElapsed] = useState(0);
  const [dragging, setDragging] = useState(false);
  const busy = state.status === "uploading" || state.status === "queued" || state.status === "running";

  useEffect(() => () => active.current?.abort(), []);

  useEffect(() => {
    if (!busy) return;
    const start = performance.now();
    const timer = window.setInterval(() => setElapsed(Math.floor((performance.now() - start) / 1000)), 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  function select(files: FileList | null) {
    if (!files?.length || active.current) return;
    const candidate = files[0];
    const message = files.length > 1
      ? "Selecciona una sola grabación a la vez."
      : !candidate.name.toLowerCase().endsWith(".aoe2record")
        ? errorMessage("bad_extension")
        : candidate.size > maxBytes
          ? "El archivo supera 25 MiB. Elige una grabación más pequeña."
          : null;
    setFile(message ? null : candidate);
    setState(message ? { status: "failed", message } : { status: "idle" });
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    select(event.dataTransfer.files);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || active.current) return;

    const controller = new AbortController();
    const { signal } = controller;
    active.current = controller;
    setElapsed(0);
    setState({ status: "uploading" });
    try {
      const upload = await uploadReplay(file, AbortSignal.any([signal, AbortSignal.timeout(60_000)]));
      if (signal.aborted) return;
      if (upload.duplicate && upload.match_id) {
        router.push(matchPath(upload.match_id));
        return;
      }
      if (!upload.job_id) {
        setState({ status: "failed", message: errorMessage(undefined) });
        return;
      }

      setState({ status: "queued" });
      const deadline = AbortSignal.timeout(pollLimitMs);
      const polling = AbortSignal.any([signal, deadline]);
      try {
        while (!polling.aborted) {
          await wait(1000, polling);
          if (polling.aborted) break;
          const job = await getJob(upload.job_id, AbortSignal.any([polling, AbortSignal.timeout(10_000)]));
          if (polling.aborted) break;
          if (job.status === "done" && job.match_id) {
            setState({ status: "done", matchId: job.match_id });
            await wait(1000, signal);
            if (!signal.aborted) router.push(matchPath(job.match_id));
            return;
          }
          if (job.status === "failed" || job.status === "done") {
            setState({ status: "failed", message: errorMessage(job.error?.code) });
            return;
          }
          setState({ status: job.status });
        }
      } catch (error) {
        if (!polling.aborted) throw error;
      }
      if (!signal.aborted) {
        setState({
          status: "failed",
          message: "Se alcanzó el tiempo de espera de la página. La API puede seguir procesando. Vuelve a subir el archivo más tarde.",
        });
      }
    } catch (error) {
      if (!signal.aborted) setState({ status: "failed", message: requestMessage(error) });
    } finally {
      active.current = null;
    }
  }

  return (
    <form className="upload-form" onSubmit={submit}>
      <section
        className="dropzone"
        aria-labelledby="upload-label"
        data-dragging={dragging}
        onDragOver={(event) => {
          event.preventDefault();
          if (!active.current) setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
        }}
        onDrop={drop}
      >
        <h2 id="upload-label">Arrastra la grabación aquí</h2>
        <p id="upload-help">Un archivo .aoe2record de hasta 25 MiB.</p>
        <input
          ref={input}
          type="file"
          className="sr-only"
          tabIndex={-1}
          aria-label="Grabación de la partida"
          aria-describedby="upload-help"
          accept=".aoe2record"
          disabled={busy || state.status === "done"}
          onChange={(event) => {
            select(event.currentTarget.files);
            event.currentTarget.value = "";
          }}
        />
        <Button
          type="button"
          aria-describedby="upload-help"
          disabled={busy || state.status === "done"}
          onClick={() => input.current?.click()}
        >Elegir archivo</Button>
      </section>
      <div className="upload-actions">
        <Button className="button-primary" type="submit" disabled={!file || busy || state.status === "done"}>
          Analizar grabación
        </Button>
        <span aria-live="polite">{file && state.status === "idle" ? "Grabación seleccionada" : ""}</span>
      </div>
      <div className="upload-status" aria-live="polite" aria-atomic="true">
        {state.status !== "idle" && (
          <p className="status-line">
            {busy && <span className="processing-indicator" aria-hidden="true" data-testid="processing-indicator" />}
            <strong>{labels[state.status]}</strong>
            {state.status === "failed" && <span>{state.message}</span>}
          </p>
        )}
      </div>
      {busy && <p className="elapsed">Tiempo transcurrido: {elapsed} s</p>}
      {state.status === "done" && <Link href={matchPath(state.matchId)}>Ver análisis</Link>}
    </form>
  );
}
