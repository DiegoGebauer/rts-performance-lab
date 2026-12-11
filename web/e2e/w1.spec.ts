import { expect, test, type Page } from "@playwright/test";

const complete = `/matches/${"a".repeat(32)}`;
async function selectReplay(page: Page, scenario: string, filename = "sintetica.aoe2record") {
  await page.getByLabel("Grabación de la partida").setInputFiles({
    name: filename, mimeType: "application/octet-stream", buffer: Buffer.from(scenario),
  });
}

test("sube directo, muestra progreso y abre un análisis que se puede volver a visitar", async ({ page }) => {
  const scenario = "slow-" + Date.now();
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(`${message.location().url} ${message.text()}`);
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await selectReplay(page, scenario);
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
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Victory");
  await page.getByText("Report and summary details", { exact: true }).click();
  await expect(page.getByText("31 TC-segundos", { exact: true })).toBeVisible();
  await expect(page.getByText(/sin afiliación con Microsoft/)).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Victory");
  await page.goto("/");
  await selectReplay(page, scenario);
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
  await expect(page.getByText(/La API local no responde/)).toBeVisible();
});

test("foco visible, selector por teclado e indicador sin animación al reducir movimiento", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "RTS Performance Lab" })).toBeFocused();
  const choose = page.getByRole("button", { name: "Elegir archivo" });
  for (let i = 0; i < 4; i++) await page.keyboard.press("Tab");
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
