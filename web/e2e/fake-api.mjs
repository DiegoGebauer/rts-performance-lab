import { createHash, randomUUID } from "node:crypto";
import { createServer } from "node:http";

const completeId = "a".repeat(32);
const awaitingId = "b".repeat(32);
const unvalidatedId = "c".repeat(32);
const noAgesId = "d".repeat(32);
const unverifiedId = "e".repeat(32);
const incomparableIdleId = "f".repeat(32);
const metric = (value, evidence = "observed", unit = null, note = null) => ({
  value, evidence, note, unit,
});
const missing = (note) => metric(null, "unknown", null, note);
const estimated = (value, unit) => metric(value, "estimated", unit);
const orders = (value) => metric(value, "observed", null, "órdenes emitidas, no unidades producidas");
const noCatalog = "La versión de guardado no está validada para usar el catálogo.";

const complete = {
  contract_version: "1",
  completeness: { state: "complete", label: "Grabación completa", reasons: [] },
  compatibility: { catalog: "validated", notes: [], suppressed: [] },
  header: {
    mode: metric("ranked_1v1", "reconstructed"),
    map: metric("Mapa de prueba"),
    duration_s: metric(1830, "observed", "s"),
    game_build: metric(12345),
    game_version: metric("1.0.12345"),
    save_version: metric(68.9),
    header_validated: true,
  },
  players: [
    { number: 1, alias: "Jugador 1", civ: metric("Civilización A"), rating: metric(1450) },
    { number: 2, alias: "Jugador 2", civ: metric("Civilización B"), rating: missing("El postgame no incluye rating.") },
  ],
  age_ups: [{
    player: 1, age: "Feudal Age", order_s: metric(490, "observed", "s"),
    arrival_s: metric(610, "observed", "s"), effective_start_s: metric(480, "reconstructed", "s"),
  }],
  age_ups_status: "available",
  age_ups_note: null,
  production: [
    {
      player: 1, villager_orders: orders(24), house_orders: orders(6),
      by_age: [{ age: "Feudal Age", villager_orders: orders(10), house_orders: orders(2) }],
    },
    {
      player: 2, villager_orders: orders(20), house_orders: orders(4),
      by_age: [{ age: "Feudal Age", villager_orders: orders(8), house_orders: orders(1) }],
    },
  ],
  idle_tc: [
    {
      player: 1, age: "Feudal Age", comparable: true, idle_s: estimated(31, "TC-s"),
      n_tcs: metric(1, "reconstructed"), issues: [],
    },
    {
      player: 2, age: "Feudal Age", comparable: true, idle_s: estimated(48, "TC-s"),
      n_tcs: metric(1, "reconstructed"), issues: [],
    },
  ],
  build_order: [
    { player: 1, t_s: metric(13, "observed", "s"), kind: "build", what: metric("Casa"), evidence: "observed" },
  ],
  build_order_truncated: true,
  warnings: [],
};
const partial = {
  ...complete,
  header: { ...complete.header, duration_s: missing("No se dispone de duración final.") },
  age_ups: [], age_ups_status: "none_detected", age_ups_note: "Sin análisis de llegadas para esta grabación.",
  production: [], idle_tc: [], build_order: [], build_order_truncated: false,
};
const fixtures = new Map([
  [completeId, complete],
  [awaitingId, {
    ...partial,
    completeness: {
      state: "awaiting_end", label: "Grabación incompleta",
      reasons: ["Aún no se encontró el postgame."],
    },
  }],
  [unverifiedId, {
    ...partial,
    completeness: { state: "end_unverified", label: "Final no verificable", reasons: ["Falta evidencia de cierre."] },
  }],
  [noAgesId, { ...complete, age_ups_status: "none_detected", age_ups: [], age_ups_note: "No se detectaron llegadas a edades." }],
  [unvalidatedId, {
    ...partial,
    header: {
      ...complete.header,
      header_validated: false,
      mode: metric("ranked_team", "reconstructed"),
      duration_s: metric(1069.203, "observed", "s"),
      map: missing(null),
      game_build: missing(null),
    },
    players: complete.players.map((player) => ({ ...player, civ: missing(null) })),
    compatibility: {
      catalog: "unvalidated", notes: [noCatalog],
      suppressed: ["civ", "map", "game_build", "age_ups.order_s", "age_ups.effective_start_s",
        "production", "idle_tc", "build_order"].map((field) => ({ field, reason: noCatalog })),
    },
    warnings: [noCatalog, "Aviso adicional de prueba."],
  }],
  [incomparableIdleId, {
    ...complete,
    idle_tc: [
      { ...complete.idle_tc[0], comparable: false, issues: ["Tiene órdenes simultáneas a varios TC."] },
      { ...complete.idle_tc[1], comparable: false, issues: ["Tiene órdenes de duración desconocida."] },
    ],
  }],
]);

const jobs = new Map();
const completedHashes = new Map();

function send(response, status, data) {
  response.writeHead(status, { "Content-Type": "application/json", "Access-Control-Allow-Origin": "http://localhost:3000" });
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
  const finished = elapsed >= (job.scenario === "slow" ? 6500 : 3800);
  const failed = finished && job.scenario === "analysis_timeout";
  if (finished && !failed) completedHashes.set(job.hash, completeId);
  send(response, 200, {
    job_id: id,
    status: failed ? "failed" : finished ? "done" : running ? "running" : "queued",
    match_id: finished && !failed ? completeId : null,
    error: failed ? { code: "analysis_timeout", message: "Mensaje interno del servidor simulado." } : null,
    created_at: new Date(job.start).toISOString(),
    finished_at: finished ? new Date(job.start + (job.scenario === "slow" ? 6500 : 3800)).toISOString() : null,
  });
}

async function route(request, response) {
  if (request.method === "POST" && request.url === "/api/uploads") return upload(request, response);
  if (request.method !== "GET") return error(response, 404, "not_found");
  if (request.url === "/api/health") return send(response, 200, { status: "ok" });
  if (request.url === "/api/version") {
    return send(response, 200, { api: "test", contract: "1", engine: "test", parser: "test", result_schema: 1 });
  }
  const match = /^\/api\/(jobs|matches)\/([^/]+)$/.exec(request.url ?? "");
  if (!match) return error(response, 404, "not_found");
  const [, resource, id] = match;
  if (!/^[a-f0-9]{32}$/.test(id)) return error(response, 422, "bad_request");
  if (resource === "jobs") return jobStatus(response, id);
  const result = fixtures.get(id);
  return result ? send(response, 200, result) : error(response, 404, "not_found");
}

createServer((request, response) => {
  route(request, response).catch(() => error(response, 500, "analysis_failed"));
}).listen(8100, "localhost");
