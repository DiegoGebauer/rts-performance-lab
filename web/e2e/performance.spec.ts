import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { ids } from "./fixtures.mjs";

const fixture = JSON.parse(readFileSync(join(__dirname, "performance-fixture.json"), "utf8"));

test("performance filters use current defaults and civilization details open from the keyboard", async ({ page }) => {
  await page.goto(`/matches/${ids.complete}`);
  await page.getByRole("link", { name: "Player Performance" }).click();
  await expect(page.getByRole("heading", { name: "Player Performance" })).toBeVisible();
  const build = page.getByRole("combobox", { name: "Build", exact: true });
  await expect(build).toHaveValue("188329");
  const table = page.getByRole("table", { name: "Civilization results" });
  const civ = table.getByRole("button", { name: "Britons", exact: true });
  await civ.focus();
  await page.keyboard.press("Enter");
  await expect(civ).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("heading", { name: "Britons details" })).toBeVisible();
  await expect(page.getByText("Not enough patches to compare.")).toBeVisible();
  await table.getByRole("button", { name: "Win rate" }).click();
  await expect(table.getByRole("columnheader", { name: "Win rate" })).toHaveAttribute("aria-sort", "descending");
  await build.selectOption("all");
  await expect(page.getByText("This view mixes builds.")).toBeVisible();
  await expect(page.getByText("Not enough patches to compare.")).toHaveCount(0);
  await page.getByRole("combobox", { name: "Map", exact: true }).selectOption("Arena");
  await expect(page.getByRole("combobox", { name: "Map", exact: true })).toHaveValue("Arena");
  await page.getByRole("combobox", { name: "Mode", exact: true }).selectOption("ranked_team");
  await expect(page.getByRole("combobox", { name: "Build", exact: true })).toHaveValue("188329");
  await expect(page.getByText(/4 of .* games · 0 decided/)).toBeVisible();
  await page.getByRole("combobox", { name: "Player", exact: true }).selectOption("p2");
  await expect(page.getByRole("combobox", { name: "Mode", exact: true })).toHaveValue("ranked_1v1");
  await expect(table.getByRole("button", { name: "Mayans", exact: true })).toBeVisible();
});

test("empty library explains what is missing", async ({ page }) => {
  await page.route(/\/api\/performance(?:\?|$)/, (route) => route.fulfill({
    json: fixture.empty,
    headers: { "access-control-allow-origin": "http://localhost:3000" },
  }));
  await page.goto("/performance");
  await expect(page.getByText("No games match these filters.")).toBeVisible();
  await expect(page.getByText(/At least 10 more decided games/)).toBeVisible();
});

test("habits use rule-specific denominators and disclose why checks were skipped", async ({ page }) => {
  await page.goto("/performance");
  await expect(page.getByText("14 of 36 games where this could be checked", { exact: false })).toBeVisible();
  await expect(page.getByText("6 games could not be checked because data was missing.")).toBeVisible();
  const disclosure = page.getByText("What could be checked", { exact: true });
  await disclosure.focus();
  await page.keyboard.press("Enter");
  const table = page.getByRole("table", { name: "What could be checked" });
  await expect(table.getByRole("columnheader", { name: "Missing data" })).toBeVisible();
  await expect(table.getByRole("columnheader", { name: "Situation did not occur" })).toBeVisible();
  const counter = table.getByRole("row", { name: /Review when you ordered an option/ });
  await expect(counter.getByRole("cell").last()).toHaveText("42");
});

test("performance fits a 390 px viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/performance");
  await expect(page.getByRole("heading", { name: "Civilization meta" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Civilization × opening" })).toBeVisible();
  await expect(page.locator(".progress-scatter .progress-point").first()).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
