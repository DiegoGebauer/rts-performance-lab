import { expect, test } from "@playwright/test";
import { coachIds, manyMomentsId } from "./fixtures.mjs";

test("review intervals work by keyboard and remain available on a gated map", async ({ page }) => {
  const base = `/matches/${coachIds.timedCounter}`;
  await page.goto(base);
  await expect(page.getByRole("list", { name: "Matchups" })).toContainText("Counter ordered after the window");
  const button = page.getByRole("button", { name: "Show 12:30–16:50" }).first();
  await button.press("Enter");
  const timeline = page.getByRole("region", { name: "Match timeline" });
  await expect(timeline).toBeFocused();
  await expect(timeline.getByRole("status")).toHaveText("Review interval 12:30–16:50");
  await expect(page.getByRole("slider", { name: "Match time" })).toHaveCount(0);
  await page.getByRole("link", { name: "Tactical Map", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Review window 1 / })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText(/A Capability Gate blocks these layers/)).toBeVisible();
  await expect(page.getByRole("slider", { name: "Match time" })).toHaveCount(0);
});

test("Match Review presents its sections in order, with a dedicated Tactical Map tab", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investReady}`);
  const titles = ["What to improve", "Key moments to review", "What you did well", "Practice next", "Match timeline", "Strategic review"];
  await expect(page.locator(".obsidian-content h2")).toHaveText(titles);
  await expect(page.getByRole("heading", { name: "Match map" })).toHaveCount(0);
});

test("moments lead the rail when no improvements were found, with the Coach checks available below", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategySignals}`);
  const rail = page.locator(".review-rail");
  await expect(rail.getByRole("heading").first()).toHaveText("Key moments to review");
  const moments = rail.locator("section").first();
  await expect(moments.getByRole("link", { name: "View on map" })).toHaveAttribute("href", /[?]from=645&to=740$/);
  await expect(moments.getByText(/Consider/)).toHaveCount(0);
  await moments.getByRole("button", { name: "Show 10:45–12:20" }).press("Enter");
  await expect(page.getByRole("region", { name: "Match timeline" }).getByRole("status")).toHaveText("Review interval 10:45–12:20");
  await moments.getByText("Evidence", { exact: true }).press("Enter");
  await expect(moments.locator("details[open]")).toBeVisible();
  const coverage = rail.locator(".coach-coverage");
  await expect(coverage.locator("summary")).toHaveText("Coach coverage · 0 flagged · 0 clear · 10 insufficient data · 6 no opportunity");
  await coverage.locator("summary").press("Enter");
  await expect(coverage.getByText(/Clear means the Coach ran the check/)).toBeVisible();
  await expect(coverage.getByRole("listitem")).toHaveCount(16);
  await expect(coverage.getByText("Review the timing of your age-up order")).toBeVisible();
  await expect(coverage.getByText("Clicking up ahead of your opponent")).toBeVisible();
  // The 16th check (counter upgrade timing, added with the Idle TC age work) is what moved the totals from 15 to 16.
  await expect(coverage.getByText("Counter upgrade timing")).toBeVisible();
  await expect(page.locator(".review-main").getByRole("link", { name: "View on map" })).toHaveCount(0);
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
  await expect(page.locator(".coach-coverage")).toHaveCount(0);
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

test("the four earliest moments stay visible and the remaining two expand by keyboard", async ({ page }) => {
  await page.goto(`/matches/${manyMomentsId}`);
  const panel = page.locator(".review-rail section").first();
  await expect(panel.getByRole("heading")).toHaveText("Key moments to review");
  const shows = panel.getByRole("button", { name: /^Show \d/ });
  await expect(shows).toHaveText([
    "Show 06:00–07:00", "Show 08:00–09:00", "Show 10:45–12:20", "Show 12:00–13:00",
  ]);
  await panel.getByText("Show 2 more").press("Enter");
  await expect(shows).toHaveText([
    "Show 06:00–07:00", "Show 08:00–09:00", "Show 10:45–12:20", "Show 12:00–13:00", "Show 14:00–15:00", "Show 16:00–17:00",
  ]);
});
