import { expect, test, type Page } from "@playwright/test";
import { coachIds, ids } from "./fixtures.mjs";

async function expand(page: Page, label: string) {
  const summary = page.getByText(label, { exact: true }).and(page.locator("summary"));
  await summary.click();
}

test("the Obsidian destinations preserve the capability inventory", async ({ page }) => {
  test.setTimeout(90_000);
  const path = `/matches/${ids.complete}`;
  const invested = `/matches/${coachIds.investReady}`;

  await page.goto(path);
  await expect(page.getByRole("heading", { name: /Victory/ })).toBeVisible();
  await expect(page.locator(".identity-player")).toHaveCount(2);
  await expect(page.locator(".match-meta")).toContainText(/Arabia.*1v1 ranked/);
  await expect(page.locator(".review-timeline-scroll")).toBeVisible();
  await expand(page, "Key moments by participant");
  await expect(page.locator(".lanes-description li").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "What you did well" })).toBeVisible();

  await page.goto(`${invested}/economy`);
  await expect(page.getByRole("table", { name: "Resource", exact: true })).toBeVisible();
  await expect(page.locator(".paired-bars")).toBeVisible();
  await expand(page, "Chart values");
  await expect(page.getByRole("table", { name: "All resources" }).getByRole("row").nth(1)).toBeVisible();
  await expand(page, "Coverage and sensitivity");
  await expand(page, "Investment by age");
  await expand(page, "Resources by category");
  await expect(page.getByRole("table", { name: "Resources by category" })).toBeVisible();
  await page.locator(".detail-stack > details > summary").first().click();
  await expect(page.getByRole("table", { name: "Coverage and sensitivity" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Alternative quantities and exclusions" })).toBeVisible();

  await page.goto(`${path}/economy`);
  await expand(page, "Market orders");
  await expect(page.getByRole("table", { name: "Market orders" })).toContainText("Buy orders");
  await expect(page.getByRole("table", { name: "Economic technology timings" })).toBeVisible();
  await expand(page, "Construction orders");
  for (const label of ["Town Centers ordered", "Houses ordered", "Cumulative house orders"]) {
    await expect(page.getByRole("table", { name: label, exact: true }).getByRole("row").nth(1)).toBeVisible();
  }
  await expect(page.getByRole("table", { name: "Cumulative villager orders" })).toHaveCount(0);

  await page.goto(`${path}/military`);
  await expect(page.locator(".composition-list .local-icon").first()).toBeVisible();
  await expect(page.getByRole("table", { name: "Milestone" })).toContainText("Imperial Age click");
  await expect(page.locator(".upgrade-chips").first()).toBeVisible();
  await expect(page.getByText("Counters and availability", { exact: true })).toBeVisible();
  await expand(page, "Cumulative military orders");
  await expect(page.getByRole("table", { name: "Cumulative military orders" })).toContainText("Per building scenario");

  await page.goto(`${path}/performance`);
  await expect(page.getByRole("heading", { name: "Villager orders", exact: true })).toBeVisible();
  const idle = page.getByRole("table", { name: "Idle TC estimated" });
  await expect(idle.getByRole("rowheader").filter({ hasText: "Feudal Age" })).toContainText("Estimated");
  await expect(page.getByRole("heading", { name: "Commands per minute", exact: true })).toBeVisible();
  await expect(page.locator(".metric-chart .recharts-line")).toHaveCount(4);
  await expand(page, "Command totals by action");
  await expect(page.getByRole("table", { name: "Command totals by action" })).toContainText("Observed");
  await expect(page.getByRole("table", { name: "Villagers ordered by 10:00" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Town Center detail" })).toBeVisible();

  await page.goto(`${path}/data`);
  for (const label of ["Versions and provenance", "Match context", "Completeness and compatibility", "Idle TC sensitivity",
    "Replay and analysis limits", "Metric methodology", "Age-up reconstruction", "Full event timeline"]) {
    await expand(page, label);
  }
  for (const label of ["Strategy rules", "Coach rules", "Game catalog", "Header parser", "Reference data", "Result schema"]) {
    await expect(page.getByText(label, { exact: true })).toBeVisible();
  }
  await expect(page.getByRole("table", { name: "Age-up reconstruction" })).toContainText("Implied speed");
  await expect(page.getByRole("table", { name: "Idle TC sensitivity" })).toContainText("Comparable");
  await expect(page.getByRole("group", { name: /Match timeline in minutes/ })).toBeVisible();
  const limits = page.locator(".obsidian-detail").filter({ has: page.getByText("Replay and analysis limits", { exact: true }) });
  const texts = await limits.locator("li").allTextContents();
  expect(new Set(texts).size).toBe(texts.length);

  await page.goto(`${path}/strategy`);
  await expect(page.getByRole("heading", { name: "Build order" })).toBeVisible();
  await expect(page.locator("[data-strategic=true]").first()).toBeVisible();
  await page.getByRole("combobox", { name: "Participant", exact: true }).selectOption("2");
  await expect(page.locator(".event-column")).toHaveCount(1);
  await expect(page.locator(".event-column .player-name")).toHaveText("Opponent");
});
