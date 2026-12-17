import { createHash, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { fixtureBuildOrders, fixtures, fullBuild, ids } from "./fixtures.mjs";
import { engineFixture, mapIds } from "./map-fixtures.mjs";
import { denseId, denseMatch, showcaseBuild, showcaseId, showcaseMatch } from "./showcase-fixtures.mjs";

fixtures.set(showcaseId, showcaseMatch);
fixtureBuildOrders.set(showcaseId, showcaseBuild);
fixtures.set(denseId, denseMatch);

const completeId = ids.complete;
const performanceFixture = JSON.parse(readFileSync(new URL("./performance-fixture.json", import.meta.url), "utf8"));
const origin = "http://localhost:3000";
const cors = {
  "Access-Control-Allow-Origin": origin,
  "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};
const identity = new Map();
const reads = new Map();
let profile = { configured: false, masked: null };
let iconsEnabled = false;
const syntheticPngs = [
  "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAe0lEQVR4nGNgGAWDDdzeYPeflnjUAUQ7wC5uNlXxqAOGpwNe3DkAxjR3AMwiUvHwCYFRB4w6YGQ5gBRHEOsAkiwnxRHEOIAsy/E5gialH6UhQXWfU+oIqlpOqiNoYjmxjqCp5YQcQRfLcTmCrpajO2JALEd3xIBYPmwAAIWzCnIYOGvJAAAAAElFTkSuQmCC",
  "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAe0lEQVR4nGNgGAWDDdzeYPeflnjUAUQ7YI6DKVXxqAOGpwNe3DkAxjR3AMwiUvHwCYFRB4w6YGQ5gBRHEOsAkiwnxRHEOIAsy/E5gialH6UhQXWfU+oIqlpOqiNoYjmxjqCp5YQcQRfLcTmCrpajO2JALEd3xIBYPmwAAKyM3Ks3lgcsAAAAAElFTkSuQmCC",
].map((value) => Buffer.from(value, "base64"));

async function readJson(request) {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  return JSON.parse(Buffer.concat(chunks).toString());
}

const jobs = new Map();
const completedHashes = new Map();
let historyMode = "data";

const historyMetric = (value, evidence = "observed", unit = null) => ({ value, evidence, unit, note: null });
function historyResponse(offset, limit) {
  if (historyMode === "empty") return { games: [], limit, offset, total: 0, wins: 0, losses: 0, unknown: 0 };
  const games = [{ played_at: "2026-12-13T20:00:00", played_at_source: "file_name", result: "win", result_evidence: "reconstructed",
    map: historyMetric("Arabia"), mode: historyMetric("ranked_1v1", "reconstructed"), my_civ: historyMetric("Britons"),
    opponent_civs: [historyMetric("Franks")], rating: historyMetric(1200), duration_s: historyMetric(1200, "observed", "s"),
    build: historyMetric(188329), me: 1, files: [{ match_id: completeId, player: 1, imported_at: "2026-12-14T00:00:00Z", analysis: "current" }] },
  { played_at: null, played_at_source: null, result: "unknown", result_evidence: "unknown", map: historyMetric(null, "unknown"),
    mode: historyMetric(null, "unknown"), my_civ: historyMetric(null, "unknown"), opponent_civs: null, rating: historyMetric(null, "unknown"),
    duration_s: historyMetric(null, "unknown"), build: historyMetric(null, "unknown"), me: null,
    files: [{ match_id: ids.outdated, player: null, imported_at: "2026-12-14T00:00:00Z", analysis: historyMode === "outdated" ? "outdated" : "current" }] }];
  return { games: games.slice(offset, offset + limit), limit, offset, total: games.length, wins: 1, losses: 0, unknown: 1 };
}

function send(response, status, data) {
  response.writeHead(status, { "Content-Type": "application/json", ...cors });
  response.end(JSON.stringify(data));
}

function error(response, status, code) {
  send(response, status, { error: { code, message: "Mensaje interno del servidor simulado." } });
}

async function upload(request, response) {
  const contentType = request.headers["content-type"] || "";
  const boundary = /boundary=(?:"([^"]+)"|([^;\s]+))/i.exec(contentType);
  if (!contentType.startsWith("multipart/form-data") || !boundary) return error(response, 400, "bad_request");
  const chunks = [];
  let bytes = 0;
  for await (const chunk of request) {
    bytes += chunk.length;
    if (bytes <= 25 * 1024 * 1024 + 4096) chunks.push(chunk);
  }
  if (bytes > 25 * 1024 * 1024 + 4096) return error(response, 413, "too_large");

  const body = Buffer.concat(chunks);
  const headerEnd = body.indexOf("\r\n\r\n");
  const end = body.indexOf("\r\n--" + (boundary[1] || boundary[2]), headerEnd + 4);
  const disposition = /name="file"; filename="([^"]*)"/i.exec(body.subarray(0, headerEnd).toString());
  if (headerEnd < 0 || end < 0 || !disposition) return error(response, 400, "bad_request");
  if (!disposition[1].toLowerCase().endsWith(".aoe2record")) return error(response, 415, "bad_extension");
  const file = body.subarray(headerEnd + 4, end);
  if (file.length === 0) return error(response, 400, "empty_file");
  const scenario = file.toString();
  if (scenario === "too_large" || file.length > 25 * 1024 * 1024) return error(response, 413, "too_large");
  if (scenario === "invalid_header") return error(response, 422, "invalid_header");

  const hash = createHash("sha256").update(file).digest("hex");
  if (completedHashes.has(hash)) {
    return send(response, 200, { duplicate: true, job_id: null, match_id: completedHashes.get(hash), status: "done" });
  }
  const jobId = randomUUID().replaceAll("-", "");
  jobs.set(jobId, { scenario, hash, start: Date.now() });
  send(response, 202, { duplicate: false, job_id: jobId, match_id: null, status: "queued" });
}

function jobStatus(response, id) {
  const job = jobs.get(id);
  if (!job) return error(response, 404, "not_found");
  const elapsed = Date.now() - job.start;
  const running = elapsed >= 1700;
  const finished = elapsed >= (job.scenario.startsWith("slow") ? 6500 : 3800);
  const failed = finished && job.scenario === "analysis_timeout";
  if (finished && !failed) completedHashes.set(job.hash, completeId);
  send(response, 200, {
    job_id: id,
    status: failed ? "failed" : finished ? "done" : running ? "running" : "queued",
    match_id: finished && !failed ? completeId : null,
    error: failed ? { code: "analysis_timeout", message: "Mensaje interno del servidor simulado." } : null,
    created_at: new Date(job.start).toISOString(),
    finished_at: finished ? new Date(job.start + (job.scenario.startsWith("slow") ? 6500 : 3800)).toISOString() : null,
  });
}

async function route(request, response) {
  const url = new URL(request.url, "http://localhost:8100");
  const method = request.method;
  if (method === "OPTIONS") {
    response.writeHead(204, cors);
    return response.end();
  }
  if (url.pathname === "/__test/history" && method === "PUT") {
    historyMode = url.searchParams.get("mode") || "data";
    return send(response, 200, { mode: historyMode });
  }
  if (method === "GET" && url.pathname === "/api/history") {
    return send(response, 200, historyResponse(Number(url.searchParams.get("offset") || 0), Number(url.searchParams.get("limit") || 50)));
  }
  if (method === "GET" && url.pathname === "/api/performance") {
    url.searchParams.sort();
    return send(response, 200, performanceFixture.reports[url.searchParams.toString()] ?? performanceFixture.empty);
  }
  if (["POST", "PUT", "DELETE"].includes(method) && request.headers.origin !== origin) return error(response, 400, "bad_request");
  if (method === "POST" && url.pathname === "/api/uploads") return upload(request, response);
  if (url.pathname === "/api/health") return send(response, 200, { status: "ok" });
  if (url.pathname === "/__test/match-reads") return send(response, 200, { count: reads.get(url.searchParams.get("match")) ?? 0 });
  if (url.pathname === "/__test/icons" && method === "PUT") {
    iconsEnabled = url.searchParams.get("enabled") === "1";
    return send(response, 200, { enabled: iconsEnabled });
  }
  if (url.pathname === "/api/icons/status") return send(response, 200,
    { enabled: iconsEnabled, attribution: iconsEnabled ? "Iconos sintéticos. Microsoft · Atribución de prueba." : null });
  if (url.pathname.startsWith("/api/icons/")) {
    if (!iconsEnabled) return error(response, 404, "not_found");
    response.writeHead(200, { "Content-Type": "image/png", "Cache-Control": "no-store", ...cors });
    return response.end(syntheticPngs[url.searchParams.get("name") === "Britons" ? 1 : 0]);
  }
  if (url.pathname === "/api/version") {
    return send(response, 200, { api: "test", contract: "9", engine: "test", parser: "test", result_schema: 2, idle_tc_version: 4 });
  }
  if (url.pathname === "/api/profile") {
    if (method === "DELETE") {
      profile = { configured: false, masked: null };
      response.writeHead(204, cors);
      return response.end();
    }
    if (method === "PUT") {
      const { profile_id: id } = await readJson(request);
      if (typeof id !== "string" || !/^[0-9]{1,12}$/.test(id)) return error(response, 422, "bad_request");
      profile = { configured: true, masked: "…" + id.slice(-3) };
    }
    return send(response, 200, profile);
  }

  const match = /^\/api\/(jobs|matches)\/([^/]+)(?:\/([^/]+))?$/.exec(url.pathname);
  if (!match) return error(response, 404, "not_found");
  const [, resource, id, subroute] = match;
  if (!/^[a-f0-9]{32}$/.test(id)) return error(response, 422, "bad_request");
  if (resource === "jobs") return jobStatus(response, id);
  if (id === ids.outdated) return error(response, 409, "outdated_analysis");
  const result = fixtures.get(id);
  if (!result) return error(response, 404, "not_found");

  if (method === "GET" && (subroute === "map" || subroute === "tactical")) {
    const payload = engineFixture(id === showcaseId ? mapIds.semantic : id, subroute);
    return payload ? send(response, 200, payload) : error(response, 500, "analysis_failed");
  }
  if (method === "GET" && subroute === "production") {
    return send(response, 200, {
      engine: "production", engine_version: 3, configuration: "synthetic", build: 188329, save_version: 68.9,
      catalog_id: null, status: "gated", reason: null, limitations: [], data: {},
      capabilities: ["producers", "ordered", "estimates", "lower_bounds", "population_capacity"]
        .map((key) => ({ id: "production." + key, state: "gated" })),
    });
  }

  if ((subroute === "identity" || subroute === "profile") && method === "PUT") {
    const { player } = await readJson(request);
    if (player !== null && !result.players.some((p) => p.number === player)) return error(response, 422, "bad_request");
    if (player === null) identity.delete(id);
    else identity.set(id, { ...result.identity, state: "manual", me: player, note: null });
    if (subroute === "profile") profile = { configured: true, masked: null, remembered: true };
    return send(response, 200, identity.get(id) ?? result.identity);
  }
  if (subroute === "build-order" && method === "GET") {
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const limit = Number(url.searchParams.get("limit") ?? 200);
    const player = url.searchParams.get("player");
    if (!Number.isInteger(offset) || offset < 0 || !Number.isInteger(limit) || limit < 1 || limit > 500) {
      return error(response, 422, "bad_request");
    }
    let all = fixtureBuildOrders.get(id) ?? (Object.keys(result.build_order_totals).length ? fullBuild : []);
    if (id === ids.noMilitary) all = all.filter((r) => r.kind !== "train" || r.what.startsWith("Villager"));
    if (player !== null) all = all.filter((r) => r.player === Number(player));
    return send(response, 200, { total: all.length, offset, limit, rows: all.slice(offset, offset + limit) });
  }
  if (method !== "GET" || subroute) return error(response, 404, "not_found");
  reads.set(id, (reads.get(id) ?? 0) + 1);
  if (id === ids.loading) await new Promise((resolve) => setTimeout(resolve, 2000));
  return send(response, 200, { ...result, identity: identity.get(id) ?? result.identity });
}

createServer((request, response) => {
  route(request, response).catch(() => error(response, 500, "analysis_failed"));
}).listen(8100, "localhost");
