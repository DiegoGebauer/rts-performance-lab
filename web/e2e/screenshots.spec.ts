import { expect, test, type Page } from "@playwright/test";
import { coachIds, ids } from "./fixtures.mjs";

const sections = [
  ["review", "", "What you did well"], ["economy", "/economy", "Resources invested"],
  ["military", "/military", /Units ordered/], ["strategy", "/strategy", "Build order"],
  ["performance", "/performance", "Macro"], ["data", "/data", "Data & Methodology"],
] as const;
// RTSLAB_SHOTS=economy,military,performance (or 4v4) runs a subset; unset runs everything.
const only = process.env.RTSLAB_SHOTS?.split(",").map((item) => item.trim()).filter(Boolean);
const wanted = (name: string) => !only || only.includes(name);

async function verifyLayout(page: Page, width: number) {
  const main = await page.getByRole("main").boundingBox();
  expect(main).not.toBeNull();
  if (width >= 1600) expect(main!.width).toBeGreaterThanOrEqual((width - 40) * .88);
  else expect(main!.width).toBe(width - 40);
  expect(Math.abs(main!.x - (width - main!.width) / 2)).toBeLessThanOrEqual(1);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  for (const chart of await page.locator(".metric-chart").all()) {
    await expect(chart).toHaveCSS("height", "224px");
    await expect(chart.locator("svg.recharts-surface").filter({ visible: true }).first()).toBeVisible();
  }
}

for (const [width, height] of [[1920, 1080], [2560, 1440], [1366, 768]]) {
  test(`Obsidian fits the 1v1 viewport at ${width}×${height}`, async ({ page }, info) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ reducedMotion: "reduce" });
    for (const [view, route, heading] of sections.filter(([view]) => wanted(view))) {
      const match = view === "economy" ? coachIds.investReady
        : view === "military" ? ids.complete : coachIds.strategyComparable;
      await page.goto(`/matches/${match}${route}`);
      await expect(page.getByRole("heading", { name: heading, exact: typeof heading === "string" }).first()).toBeVisible();
      if (view === "performance") await expect(page.getByRole("heading", { name: "Commands per minute", exact: true })).toBeVisible();
      if (view === "economy" || view === "performance") {
        await expect(page.locator(".metric-chart .recharts-line")).toHaveCount(2); // Macro: only the CPM lines; this fixture has no villager-order points (visual-3.spec covers that chart)
      }
      if (view === "performance" && width === 1920) {
        await expect(page.getByRole("heading", { name: "Commands per minute", exact: true })).toHaveCount(1);
        await expect(page.getByText(/commands\/min · Not eAPM/).first()).toBeVisible();
      }
      if (view === "military" && width === 1920) {
        await expect(page.getByText("Per building", { exact: true })).toHaveCount(0);
      }
      await verifyLayout(page, width);
      if (width !== 1366) {
        await page.screenshot({ path: info.outputPath(`${view}-${width}.png`), animations: "disabled" });
      }
    }
  });
}

test("Obsidian fits the 4v4 Review and Strategy at 1920×1080", async ({ page }, info) => {
  test.skip(!wanted("4v4"), "RTSLAB_SHOTS excludes 4v4");
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const [view, route, heading] of sections.filter(([view]) => view === "review" || view === "strategy")) {
    await page.goto(`/matches/${coachIds.investTeam}${route}`);
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
    await expect(page.getByRole("list", { name: "Participants" }).getByRole("listitem")).toHaveCount(8);
    await verifyLayout(page, 1920);
    await page.screenshot({ path: info.outputPath(`${view}-4v4-1920.png`), animations: "disabled" });
  }
});

test("the header displays local crests and a fallback", async ({ page }) => {
  const setIcons = (value: boolean) => page.request.put(`http://localhost:8100/__test/icons?enabled=${Number(value)}`,
    { headers: { Origin: "http://localhost:3000" } });
  try {
    await setIcons(true);
    await page.goto(`/matches/${coachIds.realShape}`);
    await expect(page.locator(".identity-player img")).toHaveCount(2);
    await expect.poll(() => page.locator(".identity-player img").evaluateAll((images) =>
      images.every((img) => (img as HTMLImageElement).naturalWidth > 0))).toBe(true);
    await expect(page.getByText(/Iconos sintéticos. Microsoft/)).toBeVisible();
  } finally {
    await setIcons(false);
  }
  await page.reload();
  await expect(page.locator(".identity-player svg")).toHaveCount(2);
});
