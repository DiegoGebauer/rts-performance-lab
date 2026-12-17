import { expect, test, type Page } from "@playwright/test";
import { fullBuild, ids } from "./fixtures.mjs";

const path = (id: string, section = "") => `/matches/${id}${section ? "/" + section : ""}`;
const api = "http://localhost:8100";

async function openSection(page: Page, id = ids.complete, section = "") {
  await page.goto(path(id, section));
  await expect(page.getByRole("navigation", { name: "Match sections" })).toBeVisible();
}

test("la cabecera persiste al navegar las seis pestañas y la leyenda se abre con teclado", async ({ page }) => {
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
  const nav = page.getByRole("navigation", { name: "Match sections" });
  for (const [label, heading] of [["Tactical Map", "Match map"], ["Economy", "Resources invested"], ["Military", /Units ordered/], ["Strategy", "Build order"],
    ["Execution", "Villager orders"], ["Match Review", "What you did well"]]) {
    await nav.getByRole("link", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { name: heading, exact: true }).first()).toBeVisible();
    await expect(nav.getByRole("link", { name: label, exact: true })).toHaveAttribute("aria-current", "page");
    await expect(page.getByRole("heading", { name: /Victory/, level: 1 })).toBeVisible();
  }
  await page.getByRole("link", { name: "Data & Methodology" }).click();
  await expect(page.getByRole("heading", { name: "Data & Methodology", exact: true })).toBeVisible();
  await page.getByText("Metric methodology", { exact: true }).click();
  const legend = page.getByText("Reading the evidence", { exact: true });
  await legend.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Recorded in the replay.")).toBeVisible();
  await page.getByText("Match context", { exact: true }).click();
  await expect(page.getByRole("table", { name: "Rating" })).toContainText("1,474");
  expect(external).toEqual([]);
  expect(errors).toEqual([]);
  expect(await matchReads()).toBe(initialReads + 1);
});

test("aplica la selección manual al resultado y al orden de carriles", async ({ page }) => {
  // Restaura el estado si se ejecuta la prueba más de una vez sobre el mismo servidor.
  await page.request.put(`${api}${path(ids.unknown).replace("/matches", "/api/matches")}/identity`,
    { headers: { Origin: "http://localhost:3000" }, data: { player: null } });
  await openSection(page, ids.unknown);
  await expect(page.getByText("Choose your participant")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Player 1 won/ })).toBeVisible();
  await page.getByRole("button", { name: "I’m Player 2" }).click();
  await expect(page.getByRole("heading", { name: /Defeat/ })).toBeVisible();
  await expect(page.locator(".identity-player").first()).toContainText("Britons");
  await expect(page.locator('.review-track[data-player="You"] .review-track-heading').getByText("You", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: /Defeat/ })).toBeVisible();
  await page.getByRole("button", { name: "Change" }).click();
  await page.getByRole("button", { name: "Clear selection" }).click();
  await expect(page.getByText("Choose your participant")).toBeVisible();
});

test("pagina build order de 200 en 200, conserva filtros y agrupa sin ocultar filas en un scroll interno", async ({ page }) => {
  await openSection(page, ids.complete, "strategy");
  const columns = page.locator(".event-column");
  await expect(columns).toHaveCount(2);
  await expect(page.getByRole("status")).toHaveText(`200 of ${fullBuild.length} orders`);
  const villagers = page.getByLabel("Group villager orders");
  const houses = page.getByLabel("Group house orders");
  await expect(villagers).toBeChecked();
  await expect(houses).toBeChecked();
  await expect(columns.getByText(/Villagers ordered ×/).first()).toBeVisible();
  await expect(columns.getByText(/Houses ×2/).first()).toBeVisible();
  await villagers.uncheck();
  await houses.uncheck();
  await expect(columns.locator("li")).toHaveCount(200);
  await page.getByLabel("Age", { exact: true }).selectOption("Dark Age");
  await page.getByLabel("Order type", { exact: true }).selectOption("train");
  await page.getByLabel("Group villager orders").check();
  await expect(page.getByText(/Villagers ordered ×/).first()).toBeVisible();
  await expect(columns.getByText(/Feudal Age ·|Construction/)).toHaveCount(0);
  const next = page.waitForResponse((r) => r.url().includes("offset=200&limit=200"));
  await page.getByRole("button", { name: "Load more" }).click();
  expect((await next).ok()).toBe(true);
  await expect(page.getByRole("status")).toHaveText(`${fullBuild.length} of ${fullBuild.length} orders`);
  await expect(page.getByLabel("Age", { exact: true })).toHaveValue("Dark Age");
  await expect(page.getByRole("button", { name: "Load more" })).toHaveCount(0);
  await page.getByLabel("Age", { exact: true }).selectOption("");
  await page.getByLabel("Order type", { exact: true }).selectOption("build");
  await page.getByLabel("Group house orders").check();
  await expect(page.getByText(/Houses ×2/).first()).toBeVisible();
  await page.getByLabel("Order type", { exact: true }).selectOption("");
  await page.getByLabel("Group house orders").uncheck();
  await page.getByLabel("Group villager orders").uncheck();
  await expect(columns.locator("li")).toHaveCount(fullBuild.length);
  expect(await columns.first().evaluate((el) => getComputedStyle(el).overflowY)).toBe("visible");
});

test("timeline filtra granjas, tipos y edades y ofrece foco, tooltip y alternativa textual", async ({ page }) => {
  await openSection(page, ids.complete, "data");
  await page.getByText("Full event timeline", { exact: true }).click();
  const graphic = page.getByRole("group", { name: /Match timeline in minutes/ });
  await expect(graphic).toBeVisible();
  await expect(graphic.getByText("Feudal Age 09:35", { exact: false })).toBeVisible();
  await expect(graphic.getByText("28 s earlier", { exact: true })).toBeVisible();
  const firstMark = graphic.locator("[tabindex='0']");
  await firstMark.focus();
  await expect(page.getByRole("tooltip")).toContainText("Start in Dark Age");
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tooltip")).toContainText("House");
  await page.getByLabel("Order type", { exact: true }).selectOption("build");
  const detail = page.locator("details.detail").filter({ has: page.getByText("Events as text", { exact: true }) });
  await expect(detail).toHaveAttribute("open", "");
  const columns = detail.locator(".event-column");
  await expect(columns.getByRole("heading")).toHaveText(["You", "Opponent"]);
  await expect(columns.first().locator("li").first()).toContainText("00:31");
  await expect(columns.first().locator("li").first()).toContainText("House");
  await expect(columns.nth(1).locator("li").first()).toContainText("00:42");
  await expect(detail.getByRole("table")).toHaveCount(0);
  const farms = detail.getByText(/^Farm\b/);
  await expect(farms).toHaveCount(0);
  await page.getByLabel("Show farms and walls").check();
  await expect(farms.first()).toBeVisible();
  await page.getByLabel("Age", { exact: true }).selectOption("Dark Age");
  await expect(detail.getByText("Castle Age · Construction", { exact: true })).toHaveCount(0);
  await expect(farms.first()).toBeVisible();
  const toggle = detail.locator("summary");
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(detail).not.toHaveAttribute("open");
  await page.getByLabel("Order type", { exact: true }).selectOption("research");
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
  await expect(page.getByRole("heading", { name: /Victory/ })).toBeVisible();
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
