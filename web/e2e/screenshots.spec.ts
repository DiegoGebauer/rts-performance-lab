import { expect, test } from "@playwright/test";
import { coachIds, ids } from "./fixtures.mjs";

const sections = [
  ["", "What stood out"], ["/economy", "Economía"], ["/military", "Militar"],
  ["/strategy", "Build order"], ["/performance", "Actividad"], ["/data", "Data & Methodology"],
] as const;

for (const width of [390, 1440, 1920, 2560, 3440]) {
  test(`Obsidian is centred and fits at ${width}px`, async ({ page }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    for (const [route, heading] of sections) {
      await page.goto(`/matches/${ids.complete}${route}`);
      await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      const main = await page.getByRole("main").boundingBox();
      expect(main?.width).toBeLessThanOrEqual(1140);
      expect(main?.x).toBeCloseTo((width - main!.width) / 2);
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth), { message: route || "Match Review" }).toBe(width);
    }
    for (const route of ["/", "/ajustes"]) {
      await page.goto(route);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth), { message: route || "Match Review" }).toBe(width);
    }
    if (width === 390 || width === 1440) {
      await page.goto(`/matches/${coachIds.strategyComparable}`);
      await expect(page.getByRole("heading", { name: "What stood out" })).toBeVisible();
      await page.screenshot({ fullPage: true, path: `test-results/screens/obsidian/review-${width}.png` });
      await page.getByRole("link", { name: "Economy", exact: true }).click();
      await expect(page.locator(".metric-chart .recharts-line")).toHaveCount(2);
      await page.screenshot({ fullPage: true, path: `test-results/screens/obsidian/economy-${width}.png` });
    }
  });
}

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
