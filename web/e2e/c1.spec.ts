import { expect, test } from "@playwright/test";
import { coachIds } from "./fixtures.mjs";

test("comparable openings get a historical click difference and bounded practice", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategyComparable}`);
  await expect(page.locator(".review-findings")).toContainText(/clicked .*same opening family/);
  await expect(page.locator(".review-findings li")).toHaveCount(1);
  await expect(page.locator(".practice-next li")).toHaveCount(1);
  await expect(page.locator(".key-gap")).toBeVisible();
  await expect(page.getByText("Experimental", { exact: true })).toHaveCount(1);
});

test("Fast Castle versus Scouts does not get a comparable-opening click gap", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategyFastCastle}`);
  const read = page.locator(".strategy-summary");
  await expect(read).toContainText("Fast Castle");
  await expect(read).toContainText("Scouts");
  await expect(page.locator(".key-gap")).toHaveCount(0);
});

test("mixed, ambiguous and insufficient reads preserve status and expose both directions of evidence", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategySignals}`);
  const read = page.locator(".strategy-summary");
  for (const status of ["Mixed", "Ambiguous", "Insufficient signals"]) {
    await expect(read).toContainText(status);
  }
  await page.getByRole("navigation", { name: "Match sections" }).getByRole("link", { name: "Strategy" }).click();
  await expect(page.getByText("Experimental", { exact: true })).toHaveCount(1);
  const strategy = page.getByRole("region", { name: "Strategy read" });
  const details = strategy.locator("details").first();
  await details.locator("summary").press("Enter");
  await expect(details.getByRole("heading", { name: "Supporting signals" })).toBeVisible();
  await expect(details.getByRole("heading", { name: "Signals against" })).toBeVisible();
  await expect(details.locator("tbody .evidence-tag").first()).toBeVisible();
});

test("an insufficient review shows its state and exposes available context", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investUnavailable}`);
  await expect(page.getByRole("heading", { name: "Result unknown", exact: true })).toBeVisible();
  await expect(page.getByText("There are too few signals for a match review.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Practise next" })).toBeVisible();
  await expect(page.locator(".practice-next")).toContainText("Not enough recorded data to evaluate practice items.");
  await expect(page.getByRole("link", { name: "Data & Methodology" })).toBeVisible();
});
