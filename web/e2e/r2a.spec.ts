import { expect, test } from "@playwright/test";

test("procesa una tanda secuencial con fallo y duplicado sin redirigir", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Grabación de la partida").setInputFiles([
    { name: "fallida.aoe2record", mimeType: "application/octet-stream", buffer: Buffer.from("analysis_timeout") },
    { name: "correcta.aoe2record", mimeType: "application/octet-stream", buffer: Buffer.from("multi-success") },
    { name: "duplicada.aoe2record", mimeType: "application/octet-stream", buffer: Buffer.from("multi-success") },
  ]);
  const posts: string[] = [];
  page.on("request", (request) => { if (request.method() === "POST" && request.url().endsWith("/api/uploads")) posts.push(request.url()); });
  await page.getByRole("button", { name: "Analizar grabación" }).click();
  await expect(page.getByText("Falló", { exact: true })).toBeVisible({ timeout: 12_000 });
  await expect(page.getByText("Listo", { exact: true })).toBeVisible({ timeout: 12_000 });
  await expect(page.getByText("Ya estaba", { exact: true })).toBeVisible({ timeout: 12_000 });
  await expect(page.getByText(/El análisis excedió el tiempo permitido/)).toBeVisible();
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("link", { name: "Ver análisis" })).toHaveCount(2);
  await expect(page.getByRole("link", { name: "Ver historial" })).toBeVisible();
  expect(posts).toHaveLength(3);
  await expect(page.getByText(/Mantén esta página abierta/)).toBeVisible();
  // Una segunda pulsación solo reintenta lo que no terminó.
  await page.getByRole("button", { name: "Analizar grabación" }).click();
  await expect.poll(() => posts.length).toBe(4);
  await expect(page.getByText("Falló", { exact: true })).toBeVisible({ timeout: 12_000 });
  expect(posts).toHaveLength(4);
});

test("muestra datos, identidad pendiente y archivo desactualizado en el historial", async ({ page, request }) => {
  await request.put("http://localhost:8100/__test/history?mode=outdated");
  await page.goto("/historial");
  await expect(page.getByRole("heading", { name: "Historial" })).toBeVisible();
  await expect(page.getByText("Victorias")).toContainText("1");
  await expect(page.getByText("Arabia")).toBeVisible();
  await expect(page.getByText("Franks")).toBeVisible();
  await expect(page.getByText("1v1 clasificatoria")).toBeVisible();
  await expect(page.getByText("Fecha desconocida")).toBeVisible();
  await expect(page.getByText(/elige tu perspectiva en la página/)).toBeVisible();
  await expect(page.getByText(/Vuelve a subir la grabación/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Ver análisis" })).toHaveCount(1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(await page.evaluate(() => window.innerWidth));
});

test("muestra el estado vacío con enlace para subir y la cabecera enlaza al historial", async ({ page, request }) => {
  await request.put("http://localhost:8100/__test/history?mode=empty");
  await page.goto("/historial");
  await expect(page.getByText(/todavía no hay partidas/i)).toBeVisible();
  await expect(page.getByRole("link", { name: "Subir una grabación" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Historial" })).toBeVisible();
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Historial" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Navegación principal" })).toBeVisible();
});
