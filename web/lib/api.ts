import type { components, paths } from "./api-types";
import type { PerformanceFilters, PerformanceReport } from "./performance";

const apiUrl = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
type ErrorCode = components["schemas"]["Error"]["code"];

const messages = {
  empty_file: "El archivo está vacío. Selecciona otra grabación.",
  capacity_exceeded: "Espera a que terminen los análisis y vuelve a enviar las grabaciones.",
  upload_timeout: "La recepción del archivo tardó demasiado. Vuelve a intentarlo.",
  bad_extension: "Selecciona un archivo con extensión .aoe2record.",
  too_large: "El archivo supera el límite de subida. Elige una grabación más pequeña.",
  invalid_header: "La cabecera de la grabación no es válida. Prueba con otra copia o con otra grabación.",
  header_too_large: "La cabecera de la grabación es demasiado grande. Prueba con otra grabación.",
  unreadable_recording: "No se pudo leer la grabación. Prueba con una copia íntegra de la partida.",
  analysis_timeout: "El análisis excedió el tiempo permitido. Vuelve a intentar o elige una grabación más corta.",
  analysis_memory: "El análisis alcanzó su límite de memoria. Elige una grabación más pequeña.",
  analysis_failed: "No se pudo completar el análisis. Vuelve a intentar con la grabación.",
  not_found: "El resultado solicitado ya no está disponible. Vuelve a subir la grabación.",
  outdated_analysis: "Esta partida se analizó con una versión anterior del motor. Vuelve a subir la grabación.",
  bad_request: "La solicitud no es válida. Vuelve a seleccionar la grabación e inténtalo de nuevo.",
} satisfies Record<ErrorCode, string>;

const unavailable = "La API local no responde. Inicia run_web.bat y vuelve a intentar.";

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
    const fallback = response.status === 404 ? "not_found" : response.status === 409 ? "outdated_analysis" : undefined;
    throw new ApiError(body?.error || fallback ? errorMessage(body?.error?.code ?? fallback) : unavailable);
  }
  if (response.status === 204) return undefined as T;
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

export type Profile = components["schemas"]["Profile"];
export type BuildPage = components["schemas"]["BuildPage"];
export type HistoryPage = components["schemas"]["HistoryPage"];

export function getHistory(offset: number, signal: AbortSignal) {
  const params = new URLSearchParams({ offset: String(offset), limit: "50" });
  return request<HistoryPage>(`/api/history?${params}`, { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) });
}

export function getPerformance(filters: PerformanceFilters, signal: AbortSignal) {
  const params = new URLSearchParams(filters);
  return request<PerformanceReport>(`/api/performance?${params}`, { signal });
}

function json(body: object) {
  return { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    signal: AbortSignal.timeout(10_000) };
}

export function setIdentity(id: string, player: number | null) {
  return request<MatchAnalysis["identity"]>(`/api${matchPath(id)}/identity`, json({ player }));
}

export function rememberProfile(id: string, player: number) {
  return request<MatchAnalysis["identity"]>(`/api${matchPath(id)}/profile`, json({ player }));
}

export type IconStatus = components["schemas"]["IconStatus"];
export type IconCategory = "civs" | "units" | "buildings" | "techs" | "ui";

export async function getIconStatus(): Promise<IconStatus> {
  return request<IconStatus>("/api/icons/status", { signal: AbortSignal.timeout(1500) })
    .catch(() => ({ enabled: false, attribution: null }));
}

export function iconUrl(category: IconCategory, name: string) {
  return `${apiUrl}/api/icons/${category}?${new URLSearchParams({ name })}`;
}

export function getProfile() {
  return request<Profile>("/api/profile", { signal: AbortSignal.timeout(10_000) });
}

export function saveProfile(profile_id: string) {
  return request<Profile>("/api/profile", json({ profile_id }));
}

export function deleteProfile() {
  return request<void>("/api/profile", { method: "DELETE", signal: AbortSignal.timeout(10_000) });
}

export function getBuildPage(id: string, offset: number, signal: AbortSignal, player?: number) {
  const params = new URLSearchParams({ offset: String(offset), limit: "200" });
  if (player !== undefined) params.set("player", String(player));
  return request<BuildPage>(`/api${matchPath(id)}/build-order?${params}`,
    { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) });
}

export function getVersion() {
  return request<components["schemas"]["Version"]>("/api/version", { signal: AbortSignal.timeout(1500) });
}

export function getMap(id: string, signal: AbortSignal) {
  return request<components["schemas"]["MapResponse"]>(`/api${matchPath(id)}/map`,
    { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) });
}

export function getTactical(id: string, signal: AbortSignal) {
  return request<components["schemas"]["TacticalResponse"]>(`/api${matchPath(id)}/tactical`,
    { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) });
}

export function getProduction(id: string, signal: AbortSignal) {
  return request<components["schemas"]["ProductionResponse"]>(`/api${matchPath(id)}/production`,
    { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) });
}
