import { expect, test, type Page } from "@playwright/test";
import { coachIds } from "./fixtures.mjs";
import { showcaseId } from "./showcase-fixtures.mjs";

const review = `/matches/${showcaseId}`;
const map = `${review}/map`;
const timeline = (page: Page) => page.getByRole("region", { name: "Match timeline" });
const slider = (page: Page) => page.getByRole("slider", { name: "Match time" });
const selection = /Review interval 12:30–16:50/;

test("View on map opens the same numbered interval at its start and Back to review keeps the selection", async ({ page }) => {
  await page.goto(review);
  const finding = page.locator(".review-findings > li").filter({ has: page.getByRole("button", { name: "Show 12:30–16:50" }) }).first();
  const link = finding.getByRole("link", { name: "View on map" });
  await link.focus();
  await expect(link).toHaveCSS("outline-style", "solid");
  await link.press("Enter");
  await expect(page).toHaveURL(`${map}?from=750&to=1010`);
  await expect(slider(page)).toHaveValue("750000");
  const button = page.getByRole("button", { name: /^Review window 1 / });
  await expect(button).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".map-coach-selection")).toHaveText(selection);
  await expect(page.getByText("Observed age arrivals")).toBeVisible();
  await expect(page.locator(".map-coach-ages")).toContainText("09:35 · You · Feudal Age");
  await page.reload();
  await expect(slider(page)).toHaveValue("750000");
  await expect(button).toHaveAttribute("aria-pressed", "true");
  await slider(page).press("ArrowRight");
  await page.getByRole("link", { name: "Back to review" }).click();
  await expect(timeline(page).getByRole("status")).toHaveText(selection);
  await expect(timeline(page).locator(".review-map-cursor")).toHaveAttribute("data-time", "751");
  await expect(timeline(page).getByRole("button", { name: /^Review window 1 / })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("link", { name: "Tactical Map" }).click();
  await page.getByRole("link", { name: "Back to review" }).focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  const second = page.locator(".map-coach-windows").getByRole("button", { name: /^Review window 2 / });
  await expect(second).toBeFocused();
  await expect(second).toHaveCSS("outline-style", "solid");
  await second.press("Space");
  await expect(second).toHaveAttribute("aria-pressed", "true");
  await expect(slider(page)).toHaveValue("1121000");
  await page.getByRole("link", { name: "Back to review" }).click();
  await expect(timeline(page).getByRole("button", { name: /^Review window 2 / })).toHaveAttribute("aria-pressed", "true");
});

test("review and tactical map accept shared time links and ignore invalid values", async ({ page }) => {
  await page.goto(`${review}?from=750&to=1010`);
  await expect(timeline(page).getByRole("status")).toHaveText(selection);
  await page.reload();
  await expect(timeline(page).getByRole("status")).toHaveText(selection);
  await page.goto(`${review}?t=575.25`);
  await expect(timeline(page).locator(".review-map-cursor")).toHaveAttribute("data-time", "575.25");
  await page.goto(`${map}?t=575.25`);
  await expect(slider(page)).toHaveValue("575250");
  await page.goto(`${review}?from=NaN&to=900&t=99999`);
  await expect(timeline(page).locator(".review-window")).toHaveCount(0);
  await expect(timeline(page).locator(".review-map-cursor")).toBeHidden();
  await page.goto(`${map}?from=-1&to=99999&t=invalid`);
  await expect(page.locator(".map-coach-selection")).toHaveCount(0);
  const max = await slider(page).getAttribute("max");
  await expect(slider(page)).toHaveValue(max!);
});

test("Data Coverage shows what is estimated and lists unavailable KPIs without quantities", async ({ page }) => {
  await page.goto(review);
  await page.getByRole("link", { name: "Core KPI coverage: 1 of 6 estimated" }).click();
  await expect(page).toHaveURL(`${review}/data#data-coverage`);
  const coverage = page.locator("#data-coverage");
  await expect(coverage.getByRole("heading", { name: "Data Coverage", exact: true })).toBeVisible();
  const idle = coverage.locator("dl > div").first();
  await expect(idle).toContainText("Estimated");
  await expect(idle.getByRole("link", { name: "Execution" })).toHaveAttribute("href", `${review}/performance`);
  const unavailable = coverage.locator("dl > div").filter({ hasText: "Not available" });
  await expect(unavailable.locator("dt")).toHaveText([
    "Idle Villager Time", "Housed Time", "Eco K/D", "Villagers alive over time", "Military K/D",
  ]);
  for (const row of await unavailable.all()) {
    await expect(row).not.toContainText(/\d/);
    await expect(row.locator("svg, canvas, img")).toHaveCount(0);
  }

  await page.goto(`/matches/${coachIds.unvalidated}`);
  await page.getByRole("link", { name: "Core KPI coverage: 0 of 6" }).click();
  await expect(idle).toContainText("Not available for this match");
  await expect(idle).toContainText(/not been verified for this save version/);
});

test("visiting the map without choosing a time leaves no cursor on the timeline", async ({ page }) => {
  await page.goto(review);
  await page.getByRole("link", { name: "Tactical Map", exact: true }).click();
  await expect(slider(page)).toBeVisible();
  await page.getByRole("link", { name: "Back to review" }).click();
  await expect(timeline(page)).toBeVisible();
  await expect(timeline(page).locator(".review-map-cursor")).toBeHidden();
});
