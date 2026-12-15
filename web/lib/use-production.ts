"use client";

import { useEffect, useState } from "react";
import { getProduction } from "./api";

type Response = Awaited<ReturnType<typeof getProduction>>;
const requests = new Map<string, Promise<Response>>();

function loadProduction(id: string) {
  const pending = requests.get(id);
  if (pending) return pending;

  const request = getProduction(id, AbortSignal.timeout(10_000)).catch((error: unknown) => {
    requests.delete(id);
    throw error;
  });
  requests.set(id, request);
  // Solo evita peticiones duplicadas al montar varias vistas; no debe servir datos viejos tras volver a subir.
  setTimeout(() => requests.delete(id), 5_000);
  return request;
}

export function useProduction(id: string) {
  const [result, setResult] = useState<{ id: string; response: Response }>();
  useEffect(() => {
    let active = true;
    void loadProduction(id).then((response) => {
      if (active) setResult({ id, response });
    }, () => {});
    return () => { active = false; };
  }, [id]);

  const response = result?.id === id ? result.response : undefined;
  const gate = response?.capabilities.find(({ id }) => id === "production.ordered");
  return response && response.status !== "gated" && gate && gate.state !== "gated" ? { response, gate } : null;
}
