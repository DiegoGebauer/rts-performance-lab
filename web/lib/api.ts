import type { components, paths } from "./api-types";

const apiUrl = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
type ErrorCode = components["schemas"]["Error"]["code"];

const messages = {
  empty_file: "El archivo está vacío. Selecciona otra grabación.",
  bad_extension: "Selecciona un archivo con extensión .aoe2record.",
  too_large: "El archivo supera el límite de subida. Elige una grabación más pequeña.",
  invalid_header: "La cabecera de la grabación no es válida. Prueba con otra copia o con otra grabación.",
  header_too_large: "La cabecera de la grabación es demasiado grande. Prueba con otra grabación.",
  unreadable_recording: "No se pudo leer la grabación. Prueba con una copia íntegra de la partida.",
  analysis_timeout: "El análisis excedió el tiempo permitido. Vuelve a intentar o elige una grabación más corta.",
  analysis_memory: "El análisis alcanzó su límite de memoria. Elige una grabación más pequeña.",
  analysis_failed: "No se pudo completar el análisis. Vuelve a intentar con la grabación.",
  not_found: "El resultado solicitado ya no está disponible. Vuelve a subir la grabación.",
  bad_request: "La solicitud no es válida. Vuelve a seleccionar la grabación e inténtalo de nuevo.",
} satisfies Record<ErrorCode, string>;

const unavailable = "No se pudo contactar con la API local. Comprueba que esté iniciada y vuelve a intentar.";

export function errorMessage(code: ErrorCode | undefined) {
  return code && Object.hasOwn(messages, code) ? messages[code] : messages.analysis_failed;
}

class ApiError extends Error {}

export function requestMessage(error: unknown) {
  return error instanceof ApiError ? error.message : unavailable;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${apiUrl}${path}`, { ...options, cache: "no-store" });
  if (!response.ok) {
    const body: components["schemas"]["ErrorResponse"] | null = await response.json().catch(() => null);
    throw new ApiError(body?.error ? errorMessage(body.error.code) : unavailable);
  }
  return response.json() as Promise<T>;
}

type UploadResult = paths["/api/uploads"]["post"]["responses"][202]["content"]["application/json"];
type JobStatus = paths["/api/jobs/{job_id}"]["get"]["responses"][200]["content"]["application/json"];
export type MatchAnalysis = paths["/api/matches/{match_id}"]["get"]["responses"][200]["content"]["application/json"];

export function uploadReplay(file: File, signal: AbortSignal) {
  const body = new FormData();
  body.set("file", file);
  return request<UploadResult>("/api/uploads", { method: "POST", body, signal });
}

export function getJob(id: string, signal: AbortSignal) {
  return request<JobStatus>(`/api/jobs/${encodeURIComponent(id)}`, { signal });
}

export function getMatch(id: string) {
  return request<MatchAnalysis>(`/api/matches/${encodeURIComponent(id)}`, { signal: AbortSignal.timeout(10_000) });
}

export function matchPath(id: string) {
  return `/matches/${encodeURIComponent(id)}`;
}
