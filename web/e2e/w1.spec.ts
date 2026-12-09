import { expect, test, type Page } from "@playwright/test";

const complete = `/matches/${"a".repeat(32)}`;
const awaiting = `/matches/${"b".repeat(32)}`;
const unvalidated = `/matches/${"c".repeat(32)}`;
const noAges = `/matches/${"d".repeat(32)}`;
const unverified = `/matches/${"e".repeat(32)}`;
const incomparableIdle = `/matches/${"f".repeat(32)}`;

async function selectReplay(page: Page, scenario: string, filename = "sintetica.aoe2record") {
  await page.getByLabel("Grabación de la partida").setInputFiles({
    name: filename, mimeType: "application/octet-stream", buffer: Buffer.from(scenario),
  });
}

function analysisCard(page: Page, heading: string) {
  return page.locator(".card").filter({ has: page.getByRole("heading", { name: heading, exact: true }) });
}

test("sube directo, muestra progreso y abre un análisis que se puede volver a visitar", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(`${message.location().url} ${message.text()}`);
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await selectReplay(page, "slow");
  const post = page.waitForRequest((request) => request.method() === "POST" && request.url().endsWith("/api/uploads"));
  await page.getByRole("button", { name: "Analizar grabación" }).click();
  const upload = await post;
  expect(upload.url()).toBe("http://localhost:8100/api/uploads");
  expect(upload.headers()["content-type"]).toMatch(/^multipart\/form-data; boundary=/);
  await expect(page.getByText("En cola", { exact: true })).toBeVisible();
  await expect(page.getByTestId("processing-indicator")).toBeVisible();
  await expect(page.getByText("Analizando", { exact: true })).toBeVisible();
  await expect(page.getByText(/Tiempo transcurrido: [1-9]/)).toBeVisible();
  await expect(page.getByTestId("processing-indicator")).toBeVisible();
  await expect(page.getByText("Listo", { exact: true })).toBeVisible();
  await expect(page).toHaveURL(complete);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Análisis de la partida");
  await expect(page.getByText("observado", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("reconstruido", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("estimado", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("31 TC-segundos", { exact: true })).toBeVisible();
  const production = analysisCard(page, "Órdenes de aldeanos y casas");
  const ordersNote = production.getByText("órdenes emitidas, no unidades producidas", { exact: true });
  await expect(ordersNote).toBeVisible();
  await expect(ordersNote).toHaveCount(1);
  await expect(production.getByText("observado", { exact: true })).toHaveCount(8);
  await expect(page.getByText(/Build order truncado/)).toBeVisible();
  await expect(page.getByText(/texto legal por validar/)).toBeVisible();
  const rating = analysisCard(page, "Participantes").getByRole("row", { name: /Jugador 2/ }).getByRole("cell").last();
  await expect(rating.getByText("no disponible", { exact: true })).toBeVisible();
  await expect(rating.getByText("El postgame no incluye rating.")).toBeVisible();
  await expect(rating.locator(".metric-value")).toHaveCount(0);
  await page.reload();
  await expect(page.getByText("Grabación completa", { exact: true })).toBeVisible();

  await page.goto("/");
  await selectReplay(page, "slow");
  const duplicate = page.waitForResponse((response) => response.url().endsWith("/api/uploads") && response.status() === 200);
  await page.getByRole("button", { name: "Analizar grabación" }).click();
  expect(await (await duplicate).json()).toMatchObject({ duplicate: true });
  await expect(page).toHaveURL(complete);
  expect(errors).toEqual([]);
});

for (const [scenario, message] of [
  ["invalid_header", "La cabecera de la grabación no es válida."],
  ["too_large", "El archivo supera el límite de subida."],
  ["analysis_timeout", "El análisis excedió el tiempo permitido."],
]) {
  test(`muestra un mensaje accionable para ${scenario}`, async ({ page }) => {
    await page.goto("/");
    await selectReplay(page, scenario);
    await page.getByRole("button", { name: "Analizar grabación" }).click();
    await expect(page.getByText("Falló", { exact: true })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(message, { exact: false })).toBeVisible();
    await expect(page.getByText(/Mensaje interno del servidor/)).toHaveCount(0);
  });
}

test("valida extensión y tamaño antes de subir", async ({ page }) => {
  await page.goto("/");
  await selectReplay(page, "sintética", "sintetica.txt");
  await expect(page.getByText(/Selecciona un archivo con extensión/)).toBeVisible();
  await page.getByLabel("Grabación de la partida").setInputFiles({
    name: "grande.aoe2record", mimeType: "application/octet-stream", buffer: Buffer.alloc(25 * 1024 * 1024 + 1),
  });
  await expect(page.getByText(/El archivo supera 25 MiB/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Analizar grabación" })).toBeDisabled();
});

test("acepta una grabación arrastrada y explica cuando la API está caída", async ({ page }) => {
  await page.route("http://localhost:8100/api/uploads", (route) => route.abort("connectionrefused"));
  await page.goto("/");
  const dataTransfer = await page.evaluateHandle(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["sintética"], "sintetica.aoe2record"));
    return transfer;
  });
  await page.getByRole("region", { name: "Arrastra la grabación aquí" }).dispatchEvent("drop", { dataTransfer });
  await expect(page.getByText("Grabación seleccionada")).toBeVisible();
  await page.getByRole("button", { name: "Analizar grabación" }).click();
  await expect(page.getByText(/No se pudo contactar con la API local/)).toBeVisible();
});

for (const [url, heading, reason] of [
  [awaiting, "Grabación incompleta", "Aún no se encontró el postgame."],
  [unverified, "Final no verificable", "Falta evidencia de cierre."],
]) {
  test(`anuncia ${heading} antes de las cifras`, async ({ page }) => {
    await page.goto(url);
    const notice = page.getByRole("heading", { name: heading });
    await expect(notice).toBeVisible();
    await expect(page.getByText(heading, { exact: true })).toHaveCount(1);
    await expect(page.getByText(reason, { exact: true })).toBeVisible();
    expect(await notice.evaluate((element) => Boolean(
      element.compareDocumentPosition(document.querySelector(".metric")!) & Node.DOCUMENT_POSITION_FOLLOWING,
    ))).toBe(true);
    await expect(page.getByText("Grabación completa", { exact: true })).toHaveCount(0);
    const duration = page.locator(".match-facts div").filter({ hasText: "Duración" });
    await expect(duration.getByText("no disponible", { exact: true })).toBeVisible();
    await expect(duration.getByText("No se dispone de duración final.")).toBeVisible();
    await expect(duration.locator(".metric-value")).toHaveCount(0);
  });
}

test("localiza el modo, formatea la duración y explica los campos suprimidos una sola vez", async ({ page }) => {
  await page.goto(unvalidated);
  const notice = page.getByRole("region", { name: "Versión sin validar" });
  const reason = "La versión de guardado no está validada para usar el catálogo.";
  await expect(notice.getByText(reason, { exact: true })).toBeVisible();
  await expect(page.getByText(reason, { exact: true })).toHaveCount(1);
  await expect(notice.getByRole("listitem")).toHaveText([
    "Civilizaciones", "Mapa", "Build del juego", "Orden de avance de edad",
    "Inicio efectivo del avance de edad", "Órdenes de aldeanos y casas", "Idle TC", "Build order",
  ]);
  await expect(page.getByText("Aviso adicional de prueba.", { exact: true })).toBeVisible();
  const mode = page.locator(".metric").filter({ hasText: "Equipos clasificatoria" });
  await expect(mode.getByText("reconstruido", { exact: true })).toBeVisible();
  await expect(page.getByText("17:49", { exact: true })).toBeVisible();
});

test("limita Idle TC no comparable a un participante", async ({ page }) => {
  await page.goto(incomparableIdle);
  const idle = analysisCard(page, "Idle TC por edad");
  await expect(idle.getByText(/Idle TC no comparable/)).toBeVisible();
  await expect(idle.getByText("31 TC-segundos")).toBeVisible();
  await expect(idle.getByText(/órdenes simultáneas/)).toBeVisible();
  await expect(idle.getByText("48 TC-segundos")).toHaveCount(0);
  await idle.getByLabel("Participante").selectOption({ label: "Jugador 2" });
  await expect(idle.getByText("48 TC-segundos")).toBeVisible();
  await expect(idle.getByText(/duración desconocida/)).toBeVisible();
  await expect(idle.getByText("31 TC-segundos")).toHaveCount(0);
});

test("sin llegadas detectadas muestra la nota de la API y ninguna fila", async ({ page }) => {
  await page.goto(noAges);
  const ages = analysisCard(page, "Llegadas a cada edad");
  await expect(ages.getByText("No se detectaron llegadas a edades.")).toBeVisible();
  await expect(ages.getByRole("row")).toHaveCount(0);
});

test("foco visible, selector por teclado e indicador sin animación al reducir movimiento", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "RTS Performance Lab" })).toBeFocused();
  await page.keyboard.press("Tab");
  const choose = page.getByRole("button", { name: "Elegir archivo" });
  await expect(choose).toBeFocused();
  await expect(choose).toHaveCSS("outline-style", "solid");
  await expect(choose).toHaveCSS("outline-width", "3px");
  const chooser = page.waitForEvent("filechooser");
  await page.keyboard.press("Enter");
  await (await chooser).setFiles({
    name: "sintetica.aoe2record", mimeType: "application/octet-stream", buffer: Buffer.from("keyboard"),
  });
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Analizar grabación" })).toBeFocused();
  await page.keyboard.press("Enter");
  const indicator = page.getByTestId("processing-indicator");
  await expect(indicator).toBeVisible();
  await expect(indicator).toHaveCSS("animation-name", "none");
});

test("las dos rutas ajustan ancho y columnas sin ocultar bloques", async ({ page }) => {
  for (const [width, height, columns] of [
    [960, 540, 1], [1280, 720, 1], [1920, 1080, 2],
    [2560, 1440, 3], [3440, 1440, 4], [3840, 2160, 4],
  ]) {
    await page.setViewportSize({ width, height });
    for (const url of ["/", complete]) {
      await page.goto(url);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
        await page.evaluate(() => document.documentElement.clientWidth),
      );
      await expect(page.getByRole("heading", { level: 1 })).toHaveCSS("font-size", "36px");
      if (url === complete) {
        const grid = page.getByTestId("analysis-blocks");
        expect(await grid.evaluate((element) => getComputedStyle(element).gridTemplateColumns.split(" ").length)).toBe(columns);
        const cards = grid.locator(".card");
        await expect(cards).toHaveCount(5);
        for (const card of await cards.all()) await expect(card).toBeVisible();
      }
    }
  }
});
