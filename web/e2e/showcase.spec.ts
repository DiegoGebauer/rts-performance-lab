import { resolve } from "node:path";
import { expect, test } from "@playwright/test";
import { coachIds } from "./fixtures.mjs";
import { showcaseId } from "./showcase-fixtures.mjs";

const base = `/matches/${showcaseId}`;
const views = [
  ["review", base, "What to improve"],
  ["tactical-map-overview", `${base}/map?from=750&to=1010&t=1010`, "Match map"],
  ["tactical-map-detail", `${base}/map?from=750&to=1010&t=1010`, "Match map"],
  ["tactical-map-gated", `/matches/${coachIds.timedCounter}/map?from=750&to=1010`, "Match map"],
  ["data-coverage", `${base}/data`, "Data Coverage"],
  ["economy", `${base}/economy`, "Resources invested"],
  ["economic-technology-timings", `${base}/economy`, "Economic technology timings"],
  ["military", `${base}/military`, /Units ordered/],
  ["strategy", `${base}/strategy`, "Build order"],
  ["macro", `${base}/performance`, "Macro"],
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
      if (view === "tactical-map-overview" || view === "tactical-map-detail") {
        const canvas = page.locator("canvas.match-map-canvas");
        await expect(canvas).toBeVisible();
        if (view === "tactical-map-detail") {
          const zoom = page.getByRole("button", { name: "Zoom in" });
          await zoom.click();
          await zoom.click();
        }
        await expect(canvas).toHaveAttribute("data-detail-level", view === "tactical-map-detail" ? "detail" : "overview");
        await page.getByText("Order destination key", { exact: true }).click();
      }
      if (view === "tactical-map-gated") await expect(page.getByText(/A Capability Gate blocks these layers/)).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1500); // gráficos y tablas que cargan aparte
      const path = resolve(directory!, `${view}-${width}.png`);
      if (view === "economic-technology-timings") {
        await page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: heading }) })
          .screenshot({ path, animations: "disabled" });
      } else {
        if (view.startsWith("tactical-map-") && view !== "tactical-map-gated") {
          await page.locator(".map-stage").scrollIntoViewIfNeeded();
        }
        await page.screenshot({ path, animations: "disabled", fullPage: view === "macro" || view.startsWith("tactical-map") });
      }
    }
  });
}
