import { resolve } from "node:path";
import { expect, test } from "@playwright/test";
import { showcaseId } from "./showcase-fixtures.mjs";

const base = `/matches/${showcaseId}`;
const views = [
  ["review", base, "What to improve"],
  ["economy", `${base}/economy`, "Resources invested"],
  ["military", `${base}/military`, /Units ordered/],
  ["strategy", `${base}/strategy`, "Build order"],
  ["execution", `${base}/performance`, "Activity"],
  ["player-performance", "/performance", "Player Performance"],
  ["history", "/historial", "Historial"],
  ["home", "/", "Analizar grabación"],
] as const;

const directory = process.env.SHOWCASE_DIR;
test.skip(!directory, "Set SHOWCASE_DIR to generate comparison images");

for (const [width, height] of [[1920, 1080], [2560, 1440]]) {
  test(`Showcase at ${width}×${height}`, async ({ page }) => {
    test.setTimeout(150_000);
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.request.put("http://localhost:8100/__test/icons?enabled=0", { headers: { Origin: "http://localhost:3000" } });
    await page.request.put("http://localhost:8100/__test/history?mode=data");
    for (const [view, route, heading] of views) {
      await page.goto(route);
      await expect(page.getByRole("heading", { name: heading, exact: typeof heading === "string" }).first()).toBeVisible();
      if (view === "player-performance") await expect(page.getByRole("heading", { name: "What to work on" })).toBeVisible();
      if (view === "review") await expect(page.getByRole("heading", { name: "Match map" })).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1500); // gráficos y tablas que cargan aparte
      await page.screenshot({ path: resolve(directory!, `${view}-${width}.png`), animations: "disabled" });
    }
  });
}
