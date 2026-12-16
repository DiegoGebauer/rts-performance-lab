import { expect, test } from "@playwright/test";
import { coachIds } from "./fixtures.mjs";
import { engineFixture, mapIds } from "./map-fixtures.mjs";

for (const withMap of [false, true]) {
  test(`review interval follows the keyboard action ${withMap ? "with the map" : "without the map"}`, async ({ page }) => {
    if (withMap) {
      for (const endpoint of ["map", "tactical"] as const) {
        await page.route(`**/api/matches/${coachIds.timedCounter}/${endpoint}`, (route) => route.fulfill({
          json: engineFixture(mapIds.complete, endpoint),
          headers: { "access-control-allow-origin": "http://localhost:3000" },
        }));
      }
    }
    await page.goto(`/matches/${coachIds.timedCounter}`);
    const slider = page.getByRole("slider", { name: "Match time" });
    if (withMap) await expect(slider).toBeVisible();
    await expect(page.getByRole("list", { name: "Matchups" })).toContainText("Counter ordered after the window");
    const button = page.getByRole("button", { name: "Show 12:30–16:50" }).first();
    await button.focus();
    await page.keyboard.press("Enter");
    const moments = page.getByRole("region", { name: "Key moments" });
    await expect(moments).toBeFocused();
    await expect(moments.getByRole("status")).toHaveText("Review interval 12:30–16:50");
    if (withMap) await expect(slider).toHaveValue("750000");
    else await expect(slider).toHaveCount(0);
  });
}

test("Match Review presents its five sections and keeps the map last", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investReady}`);
  const titles = ["What to improve", "What you did well", "Practice next", "Key moments", "Strategic review"];
  await expect(page.getByRole("heading", { name: "Practice next" })).toBeVisible();
  const headings = await page.locator(".obsidian-content h2").allTextContents();
  expect(headings.filter((title) => titles.includes(title))).toEqual(titles);
});

test("finding evidence expands with the keyboard", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategyComparable}`);
  const evidence = page.locator(".finding-evidence").first();
  await expect(evidence).toBeVisible();
  await evidence.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(evidence).toHaveAttribute("open", "");
  await expect(evidence).toContainText("Source:");
  await expect(evidence).toContainText(/\d\d:\d\d/);
  await expect(evidence).not.toContainText(/_|true|false/);
});

test("all insufficient strategy levels collapse to one message", async ({ page }) => {
  await page.goto(`/matches/${coachIds.victory}`);
  await expect(page.getByText("Not enough recorded orders to read openings or plans in this game.")).toBeVisible();
  await expect(page.locator(".strategy-summary")).toHaveCount(0);
  await expect(page.getByText("Insufficient signals", { exact: true })).toHaveCount(0);
});

test("unknown identity gets neutral personal-finding messages", async ({ page }) => {
  await page.goto(`/matches/${coachIds.absent}`);
  await expect(page.getByText("Choose which player you are to get personal findings.").first()).toBeVisible();
  await expect(page.locator(".review-findings")).toHaveCount(0);
});

test("Match Review fits a 390px viewport without horizontal scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`/matches/${coachIds.investReady}`);
  await expect(page.getByRole("heading", { name: "Practice next" })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});

const views = [
  ["", ".review-rail, .review-main"],
  ["/economy", ".economy-page > :is(:nth-child(1), :nth-child(3))"],
  ["/military", ".military-page > :is(:nth-child(1), :nth-child(2))"],
  ["/strategy", ".review-strategy-columns > section"],
  ["/data", ".review-layout > .review-secondary"],
] as const;

for (const [width, height] of [[1920, 1080], [2560, 1440], [1280, 800], [768, 900], [360, 800]]) {
  test(`Match Review layouts fit ${width}×${height}`, async ({ page }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height });
    for (const [view, selector] of views) {
      await page.goto(`/matches/${coachIds.investReady}${view}`);
      const cards = page.locator(selector);
      await expect(cards.nth(1)).toBeVisible();
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      if (width >= 1500) {
        const first = await cards.first().boundingBox();
        const second = await cards.nth(1).boundingBox();
        expect(second!.x).toBeGreaterThan(first!.x);
        expect(second!.y).toBeCloseTo(first!.y, 0);
        const main = await page.getByRole("main").boundingBox();
        expect(main!.width).toBeGreaterThanOrEqual((width - 40) * .88);
      }
    }
  });
}
