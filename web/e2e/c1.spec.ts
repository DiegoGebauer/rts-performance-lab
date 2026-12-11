import { expect, test } from "@playwright/test";
import { coachIds } from "./fixtures.mjs";

const match = (name: string) => `/matches/${coachIds[name]}`;
const api = "http://localhost:8100/api";
const headers = { Origin: "http://localhost:3000" };

test("victoria por perfil, nombres y veredicto en la ruta por defecto", async ({ page }) => {
  await page.goto(match("victory"));
  await expect(page.getByRole("heading", { name: /Victory/, level: 1 })).toBeVisible();
  await expect(page.locator(".match-center .evidence-tag")).toHaveText("◐ Reconstructed");
  await expect(page.locator(".match-meta")).toContainText("Demo Rojo resigned");
  await expect(page.getByRole("button", { name: "Sí, soy yo" })).toHaveCount(0);
  await expect(page.locator(".identity-player svg")).toHaveCount(2);
});

test("derrota desde el recorder, elección manual y perfil recordado sin ID", async ({ page }) => {
  const profile = `${api}${match("recorder")}/profile`;
  const identity = `${api}${match("recorder")}/identity`;
  await page.request.put(identity, { data: { player: null }, headers });
  try {
    await page.goto(match("recorder"));
    await expect(page.getByRole("heading", { name: /Defeat/, level: 1 })).toBeVisible();
    await expect(page.getByText("Te identificamos como Demo Rojo porque la grabación se guardó desde su partida")).toBeVisible();
    await page.getByRole("button", { name: "No soy yo" }).click();
    await expect(page.getByRole("button", { name: "Soy Demo Azul" })).toBeVisible();
    await page.getByRole("button", { name: "Soy Demo Azul" }).click();
    await expect(page.getByRole("heading", { name: /Victory/, level: 1 })).toBeVisible();
    await page.request.put(identity, { data: { player: null }, headers });
    await page.reload();
    const request = page.waitForRequest((r) => r.method() === "PUT" && r.url() === profile);
    await page.getByRole("button", { name: "Sí, soy yo" }).click();
    expect((await request).postDataJSON()).toEqual({ player: 2 });
    await expect(page.getByRole("button", { name: "Sí, soy yo" })).toHaveCount(0);
    await page.goto("/ajustes");
    await expect(page.getByRole("status")).toHaveText("Perfil recordado desde una partida");
  } finally {
    await page.request.put(identity, { data: { player: null }, headers });
    await page.request.delete(`${api}/profile`, { headers });
  }
});

test("perfil ausente mantiene visible al ganador y no toma al recorder por el usuario", async ({ page }) => {
  await page.goto(match("absent"));
  await expect(page.getByRole("heading", { name: /Demo Azul won/, level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: "Soy Demo Rojo" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sí, soy yo" })).toHaveCount(0);
  await expect(page.locator(".coach-report")).toHaveAttribute("data-state", "limited");
});

test("sin rendición conserva el motivo del ganador desconocido", async ({ page }) => {
  await page.goto(match("noResign"));
  await expect(page.getByRole("heading", { name: /Result unknown/, level: 1 })).toBeVisible();
  await page.getByRole("link", { name: "Data & Methodology" }).click();
  await expect(page.getByText(/Se requiere una única rendición/).first()).toBeVisible();
  await expect(page.locator('[data-type="recommendation"]')).toHaveCount(0);
});

test("versión sin validar y datos faltantes no generan valores ni recomendaciones", async ({ page }) => {
  await page.goto(match("unvalidated"));
  await page.getByText("Report and summary details", { exact: true }).click();
  await expect(page.locator(".coach-report")).toHaveAttribute("data-state", "insufficient");
  await expect(page.getByText(/Sin recomendaciones porque la versión de guardado no está validada/)).toBeVisible();
  await expect(page.locator('[data-type="verified_error"], [data-type="recommendation"]')).toHaveCount(0);
  await page.goto(match("limitedData"));
  await page.getByText("Report and summary details", { exact: true }).click();
  await expect(page.locator(".coach-report")).toHaveAttribute("data-state", "limited");
  await expect(page.getByText("Demo Rojo: sin lectura clara.")).toBeVisible();
  await expect(page.locator(".coach-report").getByText("Llegada a Feudal", { exact: true })).toHaveCount(0);
  await expect(page.locator('[data-type="verified_error"], [data-type="recommendation"]')).toHaveCount(0);
});

test("Fast Castle frente a Feudal omite el delta de Feudal y conserva Castillos", async ({ page }) => {
  await page.goto(match("fastCastle"));
  await page.getByText("Report and summary details", { exact: true }).click();
  await expect(page.getByText("Demo Azul: Fast Castle.")).toBeVisible();
  await expect(page.locator(".coach-report").getByRole("heading", { name: "Llegada a Feudal", exact: true })).toHaveCount(0);
  await expect(page.locator(".coach-report").getByRole("heading", { name: "Llegada a Castillos", exact: true }).first()).toBeVisible();
});

test("Wheelbarrow sin ordenar es un hecho contextual con práctica y el catálogo filtra las alternativas militares", async ({ page }) => {
  await page.goto(match("wheelbarrow"));
  await page.getByText("Report and summary details", { exact: true }).click();
  const omission = page.locator('[data-type="fact"]').filter({ has: page.getByRole("heading", { name: "Sin orden de Wheelbarrow" }) });
  await expect(page.locator('[data-type="verified_error"]')).toHaveCount(0);
  await expect(omission.getByRole("heading", { name: "Sin orden de Wheelbarrow" })).toBeVisible();
  await omission.getByText("Cómo se calculó", { exact: true }).click();
  await expect(omission.getByRole("link", { name: "Build order" })).toBeVisible();
  await expect(page.locator('[data-type="recommendation"]')).toContainText("Si fue así, incluye Wheelbarrow durante Feudal");
  await expect(page.getByText(/disponible para Franks en la build 188329.*14:05/).first()).toBeVisible();
  const firstMark = page.locator(".coach-track a").first();
  await firstMark.click();
  await expect(page).toHaveURL(/#momento-1$/);
  await page.goto(match("missingCounter"));
  await expect(page.getByRole("heading", { name: /Victory/, level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Escaramuzadores frente a órdenes de Arqueros" })).toHaveCount(0);
});

test("sin catálogo el informe indica qué reglas quedaron sin verificar", async ({ page }) => {
  await page.goto(match("noCatalog"));
  await page.getByText("Report and summary details", { exact: true }).click();
  await expect(page.getByRole("heading", { name: "Sin orden de Wheelbarrow" })).toHaveCount(0);
  await expect(page.locator('[data-type="verified_error"], [data-type="recommendation"]')).toHaveCount(0);
  await expect(page.getByText(/reglas de desbloqueo o requisitos sin verificar/)).toBeVisible();
});

test("el Informe presenta las órdenes de forma real y coloca los centros urbanos en la lectura", async ({ page }) => {
  await page.goto(match("realShape"));
  await page.getByText("Report and summary details", { exact: true }).click();
  const report = page.locator(".coach-report");
  const reading = page.getByRole("region", { name: "Lectura de la partida" });
  const hypotheses = report.locator("section").filter({ has: page.getByRole("heading", { name: "Hipótesis por explorar" }) });
  await expect(reading.getByText("Demo Rojo: Arqueros.")).toBeVisible();
  await expect(reading.locator('[data-type="fact"]')).toContainText("sin clasificar en la tabla genérica");
  await expect(reading.locator('[data-type="difference"]').filter({ hasText: "Centros urbanos adicionales en Castillos" })).toHaveCount(1);
  await expect(hypotheses.locator('[data-type="difference"]')).toHaveCount(0);
  await expect(hypotheses.locator('[data-type="hypothesis"]')).toHaveCount(2);
  await expect(hypotheses).not.toContainText("Mangonel");
  await expect(reading).toContainText("Ordenaste Wheelbarrow en el 13:00; Demo Rojo no la ordenó.");
  await expect(report.locator('[data-type="verified_error"]')).toHaveCount(0);
  await expect(report).toContainText("13 min en Castillos sin ordenar Bow Saw");
  await expect(report).toContainText("Nuestro motor actual no puede reconstruir la recolección ni los recursos disponibles de forma fiable");
  await expect(report.locator('[data-type="recommendation"]')).toContainText("Revisa Bow Saw en tu plan de Castillos");
  await expect(report).not.toContainText("Hombres de armas");
  await expect(report).not.toContainText(/Villager|Hand Cart/);
  await expect(report.locator(".coach-moments")).toContainText("Primera orden de Escaramuzadores frente a Arqueros. Ver hipótesis.");
  await expect(report.locator(".coach-moments")).not.toContainText("disponible para Franks");
  expect(await reading.locator(".evidence-mark").first().evaluate((el) => getComputedStyle(el, "::before").content)).toBe("none");
});
