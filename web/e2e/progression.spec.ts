import { expect, test } from "@playwright/test";
import { resolve } from "node:path";
import { coachIds } from "./fixtures.mjs";

test("Military shows observed upgrade orders within reconstructed lines", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(`/matches/${coachIds.progression}/military`);
  const composition = page.locator(".obsidian-panel").filter({ has: page.getByRole("heading", { name: "Units ordered" }) });
  const militia = composition.locator(".composition-line").filter({ hasText: "Long Swordsman ordered" });
  await expect(militia.getByText("Militia line", { exact: true })).toBeVisible();
  await expect(militia.getByText("5", { exact: true })).toBeVisible();
  await expect(militia.locator('[data-evidence="reconstructed"]')).toBeVisible();
  await expect(militia.locator('[data-evidence="observed"]')).toHaveCount(2);
  await expect(militia.getByText("Upgrade ordered", { exact: true })).toBeVisible();
  await expect(militia.getByText("40:00", { exact: true })).toBeVisible();
  await expect(militia.getByText("Not ordered: Two-Handed Swordsman", { exact: true })).toBeVisible();
  await expect(militia.getByText("Ordered before the first upgrade order")).toBeVisible();
  const segments = militia.locator(".order-segments li");
  await expect(segments.filter({ hasText: "Ordered after the Man-at-Arms order" })).toHaveCount(1);
  await expect(segments.filter({ hasText: "10:40–40:00" })).toHaveCount(1);
  await expect(composition.getByText(/The unit variant produced is unknown/)).toBeVisible();
  await expect(composition.locator(".composition-list").getByText("Militia", { exact: true })).toHaveCount(0);
  await expect(composition.getByText("Archer", { exact: true }).first()).toBeVisible();
  await expect(composition.getByText("No upgrade ordered", { exact: true })).toBeVisible();
  const scout = composition.locator(".composition-line").filter({ hasText: "Scout Cavalry line" });
  await expect(scout.getByText("No unit orders recorded", { exact: true })).toBeVisible();
  await expect(scout.locator(".bar-track")).toHaveCount(0);
  await expect(composition.getByText(/Times mark research orders/)).toHaveCount(1);
  const other = page.locator(".obsidian-panel").filter({ has: page.getByRole("heading", { name: "Other upgrades" }) });
  await expect(other.getByText("Fletching", { exact: true })).toBeVisible();
  await expect(other.getByText("Man-at-Arms", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("table", { name: "Milestone" })).toBeVisible();
  const repeated = militia.getByText("2 orders", { exact: true });
  await repeated.click();
  await expect(militia.getByText("10:40, 11:20", { exact: true })).toBeVisible();
  await repeated.click();
  await page.evaluate(() => { window.scrollTo(0, 0); });
  if (process.env.RTSLAB_SHOTS !== "none") {
    await page.screenshot({ path: resolve("../docs/design/c2b/screens/military-progression-1920.png"), animations: "disabled" });
  }
});

test("Military preserves the existing panels when the catalog is missing", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investNoCatalog}/military`);
  await expect(page.getByRole("heading", { name: "Military upgrades" })).toBeVisible();
  await expect(page.getByText("Line progression unavailable. The catalog for this game build is missing.")).toBeVisible();
});
