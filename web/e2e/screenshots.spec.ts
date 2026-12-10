import { expect, test } from "@playwright/test";
import { coachIds, ids } from "./fixtures.mjs";

const sections = [
  ["resumen", "/resumen", "Resumen"], ["economia", "/economia", "Economía"], ["militar", "/militar", "Militar"],
  ["build-order", "/build-order", "Build order"], ["timeline", "/timeline", "Timeline"],
  ["actividad", "/actividad", "Actividad"], ["tecnica", "/tecnica", "Técnica"],
] as const;

for (const [width, height, columns] of [
  [1280, 720, 1], [1920, 1080, 2], [2560, 1440, 3], [3440, 1440, 4], [3840, 2160, 4],
]) {
  test(`siete secciones sin desbordamiento a ${width}×${height}`, async ({ page }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ reducedMotion: "reduce" });
    for (const [name, route, heading] of sections) {
      await page.goto(`/matches/${ids.complete}${route}`);
      await expect(page.getByRole("heading", { name: heading, exact: true, level: 1 })).toHaveCSS("font-size", "32px");
      if (name === "build-order") await expect(page.getByRole("status")).toContainText(/^200 de /);
      if (name === "resumen" || name === "timeline") await expect(page.locator(".timeline-svg")).toBeVisible();
      const blocks = page.locator(".blocks");
      if (await blocks.count()) {
        expect(await blocks.evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(" ").length)).toBe(columns);
        for (const block of await blocks.locator(":scope > *").all()) await expect(block).toBeVisible();
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
      if (width !== 1280) await page.screenshot({ path: `test-results/screens/${width}/${name}.png` });
    }
    for (const route of ["/", "/ajustes"]) {
      await page.goto(route);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
    }
    for (const enabled of width === 1280 ? [false] : [false, true]) {
      const setIcons = (value: boolean) => page.request.put(`http://localhost:8100/__test/icons?enabled=${Number(value)}`,
        { headers: { Origin: "http://localhost:3000" } });
      await setIcons(enabled);
      try {
        await page.goto(`/matches/${coachIds.realShape}`);
        const verdict = page.getByRole("heading", { level: 1 });
        await expect(verdict).toHaveText("Victoria");
        await expect(page.getByRole("heading", { name: "Para la próxima partida" })).toBeVisible();
        // El veredicto es el elemento principal: en pantallas grandes crece, nunca se reduce (corrección 2026-12-10).
        const verdictPx = await verdict.evaluate((el) => parseFloat(getComputedStyle(el).fontSize));
        expect(verdictPx).toBeGreaterThanOrEqual(width >= 3400 ? 96 : width >= 2560 ? 70 : 37);
        if (width >= 2560) {
          await expect(page.locator(".coach-report")).toHaveCSS("width", width >= 3400 ? "1800px" : "1500px");
        }
        const crests = page.locator(".coach-crest");
        await expect(crests.locator(enabled ? "img" : "svg")).toHaveCount(2);
        if (enabled) {
          await expect.poll(() => crests.locator("img").evaluateAll((images) =>
            images.every((img) => (img as HTMLImageElement).naturalWidth > 0))).toBe(true);
          await expect(page.getByText(/Iconos sintéticos. Microsoft/)).toBeVisible();
        }
        expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
        if (width !== 1280) await page.screenshot({ fullPage: true,
          path: `test-results/screens/${width}/informe-${enabled ? "con-iconos" : "sin-iconos"}.png` });
      } finally {
        await setIcons(false);
      }
    }
  });
}
