import { expect, test, type Page } from "@playwright/test";
import { fullBuild, ids } from "./fixtures.mjs";

const path = (id: string, section = "") => `/matches/${id}${section ? "/" + section : ""}`;
const base = path(ids.complete, "resumen");
const api = "http://localhost:8100";

async function openSection(page: Page, id = ids.complete, section = "") {
  await page.goto(path(id, section));
  await expect(page.getByRole("navigation", { name: "Secciones de la partida" })).toBeVisible();
}

test("la cabecera persiste al navegar las ocho secciones y la leyenda se abre con teclado", async ({ page }) => {
  const matchReads = async () => (await (await page.request.get(`${api}/__test/match-reads?match=${ids.complete}`)).json()).count;
  const initialReads = await matchReads();
  const errors: string[] = [];
  const external: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("request", (request) => {
    if (!["http://localhost:3000", api].includes(new URL(request.url()).origin)) external.push(request.url());
  });
  await openSection(page);
  const nav = page.getByRole("navigation", { name: "Secciones de la partida" });
  const legend = page.getByText("Cómo leer la evidencia");
  await legend.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Registrado en la grabación.")).toBeVisible();
  for (const label of ["Economía", "Militar", "Build order", "Timeline", "Actividad", "Técnica", "Resumen"]) {
    await nav.getByRole("link", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { name: label, exact: true, level: 1 })).toBeVisible();
    await expect(nav.getByRole("link", { name: label, exact: true })).toHaveAttribute("aria-current", "page");
    await expect(page.getByText("Victoria", { exact: true })).toBeVisible();
    await expect(page.getByText("Registrado en la grabación.")).toBeVisible();
    await expect(page.getByText("1474", { exact: true })).toBeVisible();
  }
  await nav.getByRole("link", { name: "Informe", exact: true }).click();
  await expect(nav.getByRole("link", { name: "Informe", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("heading", { name: "Victoria", level: 1 })).toBeVisible();
  expect(external).toEqual([]);
  expect(errors).toEqual([]);
  expect(await matchReads()).toBe(initialReads + 1);
});

test("aplica la selección manual al resultado y al orden de carriles", async ({ page }) => {
  // Restaura el estado si se ejecuta la prueba más de una vez sobre el mismo servidor.
  await page.request.put(`${api}${path(ids.unknown).replace("/matches", "/api/matches")}/identity`,
    { headers: { Origin: "http://localhost:3000" }, data: { player: null } });
  await openSection(page, ids.unknown, "resumen");
  await expect(page.getByText("No sé cuál eres")).toBeVisible();
  await expect(page.getByText("Ganó Jugador 1", { exact: true })).toBeVisible();
  await expect(page.getByText("Jugador 1 llegó a Feudal 28 s antes que Jugador 2.", { exact: true })).toBeVisible();
  await expect(page.getByText("Jugador 2 llegó a Castillos 79 s antes que Jugador 1.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Soy Jugador 2" }).click();
  await expect(page.getByText("Derrota", { exact: true })).toBeVisible();
  await expect(page.locator(".participant-seal").first()).toContainText("Britons");
  await expect(page.locator(".lane-label").first()).toHaveText("Tú");
  await page.reload();
  await expect(page.getByText("Derrota", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Cambiar" }).click();
  await page.getByRole("button", { name: "Quitar selección" }).click();
  await expect(page.getByText("No sé cuál eres")).toBeVisible();
});

test("el Resumen personaliza los hallazgos del duelo y mantiene cerrado el detalle del timeline", async ({ page }) => {
  await openSection(page, ids.complete, "resumen");
  await expect(page.getByText("Llegaste a Feudal 28 s antes que tu rival.", { exact: true })).toBeVisible();
  await expect(page.getByText("Tu rival llegó a Castillos 79 s antes que tú.", { exact: true })).toBeVisible();
  await expect(page.getByText(/El replay no registra bloqueos de población/)).toBeVisible();
  const detail = page.locator("details").filter({ has: page.getByText("Eventos en texto", { exact: true }) });
  await expect(detail).not.toHaveAttribute("open");
  await expect(detail.locator(".event-column")).toHaveCount(0);
  await detail.locator("summary").click();
  await expect(detail.locator(".event-column")).toHaveCount(2);
});

test("pagina build order de 200 en 200, conserva filtros y agrupa sin ocultar filas en un scroll interno", async ({ page }) => {
  await openSection(page, ids.complete, "build-order");
  const columns = page.locator(".event-column");
  await expect(columns).toHaveCount(2);
  await expect(page.getByRole("status")).toHaveText(`200 de ${fullBuild.length} órdenes`);
  const villagers = page.getByLabel("Agrupar aldeanos");
  const houses = page.getByLabel("Compactar casas");
  await expect(villagers).toBeChecked();
  await expect(houses).toBeChecked();
  await expect(columns.getByText(/Aldeanos pedidos ×/).first()).toBeVisible();
  await expect(columns.getByText(/Casas ×2/).first()).toBeVisible();
  await villagers.uncheck();
  await houses.uncheck();
  await expect(columns.locator("li")).toHaveCount(200);
  await page.getByLabel("Edad", { exact: true }).selectOption("Dark Age");
  await page.getByLabel("Tipo", { exact: true }).selectOption("train");
  await page.getByLabel("Agrupar aldeanos").check();
  await expect(page.getByText(/Aldeanos pedidos ×/).first()).toBeVisible();
  await expect(columns.getByText(/Feudal ·|Construcción/)).toHaveCount(0);
  const next = page.waitForResponse((r) => r.url().includes("offset=200&limit=200"));
  await page.getByRole("button", { name: "Cargar más" }).click();
  expect((await next).ok()).toBe(true);
  await expect(page.getByRole("status")).toHaveText(`${fullBuild.length} de ${fullBuild.length} órdenes`);
  await expect(page.getByLabel("Edad", { exact: true })).toHaveValue("Dark Age");
  await expect(page.getByRole("button", { name: "Cargar más" })).toHaveCount(0);
  await page.getByLabel("Edad", { exact: true }).selectOption("");
  await page.getByLabel("Tipo", { exact: true }).selectOption("build");
  await page.getByLabel("Compactar casas").check();
  await expect(page.getByText(/Casas ×2/).first()).toBeVisible();
  await page.getByLabel("Tipo", { exact: true }).selectOption("");
  await page.getByLabel("Compactar casas").uncheck();
  await page.getByLabel("Agrupar aldeanos").uncheck();
  await expect(columns.locator("li")).toHaveCount(fullBuild.length);
  expect(await columns.first().evaluate((el) => getComputedStyle(el).overflowY)).toBe("visible");
});

test("timeline filtra granjas, tipos y edades y ofrece foco, tooltip y alternativa textual", async ({ page }) => {
  await openSection(page, ids.complete, "timeline");
  const graphic = page.getByRole("group", { name: /Timeline en minutos/ });
  await expect(graphic).toBeVisible();
  await expect(graphic.getByText("Feudal 9:35", { exact: false })).toBeVisible();
  await expect(graphic.getByText("28 s antes", { exact: true })).toBeVisible();
  const firstMark = graphic.locator("[tabindex='0']");
  await firstMark.focus();
  await expect(page.getByRole("tooltip")).toContainText("Inicio en Oscura");
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tooltip")).toContainText("House");
  await page.getByLabel("Tipo", { exact: true }).selectOption("build");
  const detail = page.locator("details").filter({ has: page.getByText("Eventos en texto", { exact: true }) });
  await expect(detail).toHaveAttribute("open", "");
  const columns = detail.locator(".event-column");
  await expect(columns.getByRole("heading")).toHaveText(["Tú", "Rival"]);
  await expect(columns.first().locator("li").first()).toContainText("0:31");
  await expect(columns.first().locator("li").first()).toContainText("House");
  await expect(columns.nth(1).locator("li").first()).toContainText("0:42");
  await expect(detail.getByRole("table")).toHaveCount(0);
  const farms = detail.getByText(/^Farm\b/);
  await expect(farms).toHaveCount(0);
  await page.getByLabel("Mostrar granjas y muros").check();
  await expect(farms.first()).toBeVisible();
  await page.getByLabel("Edad", { exact: true }).selectOption("Dark Age");
  await expect(detail.getByText("Castillos · Construcción", { exact: true })).toHaveCount(0);
  await expect(farms.first()).toBeVisible();
  const toggle = detail.locator("summary");
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(detail).not.toHaveAttribute("open");
  await page.getByLabel("Tipo", { exact: true }).selectOption("research");
  await expect(detail).not.toHaveAttribute("open");
  await toggle.press("Enter");
  await expect(detail.getByText("Loom").first()).toBeVisible();
});

test("Ajustes valida dígitos y permite guardar y quitar el perfil sin mostrar el valor completo", async ({ page }) => {
  await page.request.delete(`${api}/api/profile`, { headers: { Origin: "http://localhost:3000" } });
  await page.goto("/ajustes");
  await expect(page.getByRole("status")).toHaveText("Perfil sin configurar");
  const input = page.getByLabel("Profile ID");
  await input.fill("ficticio");
  expect(await input.evaluate((el: HTMLInputElement) => el.validity.patternMismatch)).toBe(true);
  await input.fill("0".repeat(7));
  await page.getByRole("button", { name: "Guardar perfil" }).click();
  await expect(page.getByRole("status")).toHaveText("Perfil configurado · …000");
  await expect(input).toHaveValue("");
  await expect(page.getByText("0".repeat(7), { exact: false })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("status")).toHaveText("Perfil configurado · …000");
  await page.getByRole("button", { name: "Quitar perfil" }).click();
  await expect(page.getByRole("status")).toHaveText("Perfil sin configurar");
});

test("muestra un esqueleto de análisis y conserva la navegación principal", async ({ page }) => {
  await page.goto(path(ids.loading), { waitUntil: "commit" });
  await expect(page.getByRole("heading", { name: "Cargando análisis" })).toBeVisible();
  await expect(page.getByRole("link", { name: "RTS Performance Lab" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Victoria", exact: true })).toBeVisible();
});

for (const [id, message] of [
  [ids.missing, "El resultado solicitado ya no está disponible."],
  [ids.outdated, "Esta partida se analizó con una versión anterior del motor."],
]) {
  test(`explica el error: ${message}`, async ({ page }) => {
    await page.goto(path(id));
    await expect(page.getByRole("heading", { name: "Análisis no disponible" })).toBeVisible();
    const notice = page.getByRole("main").getByRole("alert");
    await expect(notice).toContainText(message);
    await expect(notice).toContainText("Vuelve a subir la grabación.");
    await expect(page.getByRole("link", { name: "Subir una grabación" })).toBeVisible();
  });
}

for (const [id, section, message] of [
  [ids.noAges, "timeline", "No se detectaron llegadas a edades."],
  [ids.noMilitary, "militar", "No se registraron órdenes militares disponibles para el análisis."],
  [ids.unconfirmed, "", "Falta evidencia de cierre."],
  [ids.awaiting, "", "Aún no se encontró el postgame."],
  [ids.unvalidated, "economia", "La versión de guardado no está validada para usar el catálogo."],
]) {
  test(`muestra el estado alternativo: ${message}`, async ({ page }) => {
    await openSection(page, id, section);
    await expect(page.getByText(message, { exact: false }).first()).toBeVisible();
    if (id === ids.noAges) await expect(page.locator(".age-roman")).toHaveText(["I", "I"]);
    if (id === ids.noMilitary) await expect(page.locator(".recharts-wrapper")).toHaveCount(0);
    if (id === ids.unconfirmed || id === ids.awaiting) {
      await expect(page.getByText("Ganador no determinado")).toBeVisible();
      await expect(page.getByText("0:00", { exact: true })).toHaveCount(0);
    }
    if (id === ids.unvalidated) {
      const header = page.locator(".match-header");
      await expect(page.getByText("Versión sin validar", { exact: true })).toHaveCount(1);
      await expect(header.getByText(message, { exact: true })).toHaveCount(1);
      await expect(header.getByText("Datos no disponibles en esta versión", { exact: true })).toHaveCount(1);
      await expect(header.getByText("El análisis no incluye este dato.")).toHaveCount(0);
      await expect(header.getByText("El postgame no incluye rating.")).toHaveCount(0);
      await expect(header.locator(".metric[data-evidence='unknown']")).toHaveText(["—", "—", "—", "—", "—"]);
      await expect(header.locator(".civilization .metric").first()).toHaveAttribute("title", new RegExp(message));
      await expect(header.locator(".participant-meta .metric").first()).toHaveAttribute("title", /El postgame no incluye rating/);
      await expect(header.locator(".match-meta .metric").first()).toHaveAttribute("title", /Mapa no disponible para esta versión/);
    }
  });
}

test("muestra Idle TC no comparable de un solo participante con sus incidencias", async ({ page }) => {
  await openSection(page, ids.incompatibleIdle, "economia");
  const idle = page.locator(".analysis-block").filter({ has: page.getByRole("heading", { name: /Idle TC por edad/ }) });
  await expect(idle.getByText("31 TC-segundos", { exact: true })).toBeVisible();
  await expect(idle.getByText(/dirigidas a varios TC/)).toBeVisible();
  await expect(idle.getByText("48 TC-segundos", { exact: true })).toHaveCount(0);
  await idle.getByLabel("Participante").selectOption({ label: "Rival" });
  await expect(idle.getByText("48 TC-segundos", { exact: true })).toBeVisible();
  await expect(idle.getByText(/duración desconocida/).first()).toBeVisible();
  await expect(idle.getByText("31 TC-segundos", { exact: true })).toHaveCount(0);
});

for (const [id, version] of [[ids.complete, 2], [ids.staleIdle, 1]] as const) {
  test(`muestra la versión ${version} de Idle TC y su sensibilidad`, async ({ page }) => {
    const label = `Versión ${version} del algoritmo de Idle TC.`;
    const stale = "Calculado con la versión 1 del algoritmo. Vuelve a analizar la partida para usar la versión 2.";
    for (const [section, title] of [["economia", "Idle TC por edad"], ["tecnica", "Sensibilidad de Idle TC"]]) {
      await openSection(page, id, section);
      const block = page.locator(".analysis-block").filter({ has: page.getByRole("heading", { name: new RegExp(title) }) });
      await expect(block.getByText(label)).toBeVisible();
      await expect(block.locator(".evidence-mark")).toHaveText(/estimado/i);
      await expect(block.getByText(/cota inferior/i)).toHaveCount(0);
      if (version === 1) {
        await expect(block.getByText(stale)).toBeVisible();
      } else {
        await expect(block.getByText(stale)).toHaveCount(0);
        await expect(block.getByText(/build 175278.*bonificaciones de producción de civilización/)).toBeVisible();
      }
      if (section === "tecnica") {
        await expect(block.getByText("Exp. 0,8", { exact: true })).toHaveCount(8);
        await expect(block.getByText("999", { exact: true })).toHaveCount(0);
      }
    }
  });
}

test("mantiene la cabecera del análisis al cambiar de ancho en la misma vista", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto(base);
  const graphic = page.locator(".timeline-svg");
  await expect(graphic).toBeVisible();
  const before = await graphic.getAttribute("width");
  await page.setViewportSize({ width: 1920, height: 1080 });
  await expect(graphic).not.toHaveAttribute("width", before!);
});
