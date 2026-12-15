import { expect, test } from "@playwright/test";
import { coachIds } from "./fixtures.mjs";

test("comparable openings get a historical click difference and bounded practice", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategyComparable}`);
  const improve = page.locator(".obsidian-panel").filter({ has: page.getByRole("heading", { name: "What to improve" }) });
  await expect(improve).toContainText(/You clicked Feudal Age 00:45 after your opponent/);
  await expect(page.locator(".review-practice > li")).toHaveCount(2);
  await expect(page.getByText("Experimental", { exact: true })).toHaveCount(1);
});

test("Fast Castle versus Scouts does not get a comparable-opening click gap", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategyFastCastle}`);
  const read = page.locator(".strategy-summary");
  await expect(read).toContainText("Fast Castle");
  await expect(read).toContainText("Scouts");
});

test("mixed, ambiguous and insufficient reads preserve status and expose both directions of evidence", async ({ page }) => {
  await page.goto(`/matches/${coachIds.strategySignals}`);
  const read = page.locator(".strategy-summary");
  for (const status of ["Mixed", "Ambiguous"]) {
    await expect(read).toContainText(status);
  }
  await expect(read).not.toContainText("Insufficient signals");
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
  await expect(page.getByRole("heading", { name: "What you did well" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Practice next" })).toBeVisible();
  await expect(page.getByText("Not enough recorded data to evaluate practice items.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Data & Methodology" })).toBeVisible();
});
