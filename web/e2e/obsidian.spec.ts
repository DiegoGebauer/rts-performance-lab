import { expect, test } from "@playwright/test";
import { coachIds, ids } from "./fixtures.mjs";

test("legacy routes preserve repeated and empty query values", async ({ page }) => {
  const redirects = [["resumen", ""], ["economia", "/economy"], ["militar", "/military"], ["actividad", "/performance"],
    ["build-order", "/strategy"], ["tecnica", "/data"], ["timeline", "/data"]];
  for (const [old, current] of redirects) {
    const base = `/matches/${ids.complete}`;
    await page.goto(`${base}/${old}?filter=two+words&filter=3&empty=`);
    await expect(page).toHaveURL(`${base}${current}?filter=two+words&filter=3&empty=`);
  }
});

test("five tabs, visible keyboard focus and reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(`/matches/${coachIds.investReady}/economy`);
  const nav = page.getByRole("navigation", { name: "Match sections" });
  await expect(nav.getByRole("link")).toHaveText(["Match Review", "Economy", "Military", "Strategy", "Performance"]);
  await expect(nav.getByRole("link", { name: "Data & Methodology" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Data & Methodology" })).toBeVisible();
  const wood = page.getByRole("button", { name: "Wood", exact: true });
  const focusTargets = [nav.getByRole("link", { name: "Economy" }), wood, page.getByText("Chart values", { exact: true })];
  for (const target of focusTargets) {
    await target.focus();
    await expect(target).toBeFocused();
    await expect(target).toHaveCSS("outline-style", "solid");
    await expect(target).toHaveCSS("transition-duration", "0s");
  }
  await wood.focus();
  await page.keyboard.press("Space");
  await expect(page.getByRole("group", { name: "Metric" }).locator("[aria-pressed=true]")).toHaveText("Wood");
  await expect(page.locator(".metric-chart")).toHaveAttribute("data-metric", "wood");
  await expect(page.locator(".metric-chart .recharts-line")).toHaveCount(2);
});

test("the team participant pair is direct and remains selected across tabs", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investTeam}`);
  const participants = page.getByRole("list", { name: "Participants" });
  await expect(participants.getByRole("listitem")).toHaveCount(8);
  await expect(participants.locator("[data-muted=true]")).toHaveCount(6);
  await expect(page.getByRole("heading", { name: /Result unknown/ })).toBeVisible();
  const second = page.getByLabel("Second participant");
  await expect(second.locator("option[value='1']")).toBeDisabled();
  await second.selectOption("8");
  const table = page.getByRole("table", { name: "Metric", exact: true });
  await expect(table.getByRole("columnheader").last()).toHaveText("Demo Inv 1 vs Demo Inv 8");
  await expect(participants.locator("li").last().locator("[data-muted=true]")).toHaveCount(0);
  await page.getByRole("link", { name: "Economy", exact: true }).click();
  await expect(second).toHaveValue("8");
  await page.getByRole("link", { name: "Match Review", exact: true }).click();
  await expect(second).toHaveValue("8");
});

test("the comparison table shows the known subtotal and omits the difference with partial coverage", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investPartial}`);
  const row = page.getByRole("table", { name: "Metric", exact: true }).getByRole("row").filter({ hasText: "Nominal investment" });
  await expect(row.getByRole("rowheader")).toContainText("◌ Estimated");
  await expect(row.getByRole("cell").first()).toContainText(/\d.*Known subtotal/);
  await expect(row.getByRole("cell").last()).toHaveText("—");
  await expect(page.getByText("Values cover the orders with known costs.")).toBeVisible();
});
