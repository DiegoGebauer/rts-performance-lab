import { expect, test } from "@playwright/test";
import snapshots from "./coach-fixtures.json";
import { coachIds } from "./fixtures.mjs";

const format = new Intl.NumberFormat("en-US");
const resources = ["food", "wood", "gold", "stone"] as const;

test("E1–E3 compare the four resources and the total, with one selectable series", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investReady}/economy`);
  await expect(page.locator(".obsidian-content h2")).toHaveText(["Resources invested", "Over time", "Where it went"]);
  const table = page.getByRole("table", { name: "Resource", exact: true });
  const [other, me] = snapshots.investReady.investment.participants;
  const rows = table.getByRole("rowheader");
  await expect(rows).toHaveText(["Food ◌ Estimated", "Wood ◌ Estimated", "Gold ◌ Estimated", "Stone ◌ Estimated", "Total ◌ Estimated"]);
  for (const [index, key] of resources.entries()) {
    const cells = table.getByRole("row").nth(index + 1).getByRole("cell");
    await expect(cells.nth(0)).toHaveText(format.format(me.views!.principal.total[key]));
    await expect(cells.nth(1)).toHaveText(format.format(other.views!.principal.total[key]));
    await expect(cells.nth(2)).not.toHaveText("—");
  }
  const chart = page.locator(".metric-chart");
  await expect(chart).toHaveCount(1);
  await expect(chart.locator(".recharts-line-curve")).toHaveCount(2);
  const colours = await chart.locator(".recharts-line-curve").evaluateAll((lines) =>
    lines.map((line) => getComputedStyle(line).stroke));
  expect(new Set(colours).size).toBe(2);
  const controls = page.getByRole("group", { name: "Metric" });
  await expect(controls.getByRole("button")).toHaveText(["All resources", "Food", "Wood", "Gold", "Stone"]);
  await controls.getByRole("button", { name: "Gold" }).click();
  await expect(chart).toHaveAttribute("data-metric", "gold");
  await expect(page.getByText("How this is calculated", { exact: true })).toHaveCount(1);
});

test("the team investment preserves an observed selection and a supported zero", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investTeam}/economy`);
  await page.getByLabel("Second participant").selectOption("8");
  const table = page.getByRole("table", { name: "Resource", exact: true });
  await expect(table.getByRole("columnheader").last()).toContainText(/vs .*8/);
  await expect(table.getByRole("row").nth(1).getByRole("cell").nth(1)).toHaveText("0");
  await page.locator("summary").filter({ hasText: /^Coverage and sensitivity$/ }).click();
  await page.getByText("All participants", { exact: true }).click();
  await expect(page.getByRole("table", { name: "All participants" }).getByRole("rowheader")).toHaveCount(8);
});

test("partial coverage keeps missing costs and differences unavailable", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investPartial}/economy`);
  await expect(page.getByText("Values cover the orders with known costs.")).toBeVisible();
  const table = page.getByRole("table", { name: "Resource", exact: true });
  await expect(table.getByRole("row").last().getByRole("cell").last()).toHaveText("—");
  await page.locator("summary").filter({ hasText: /^Coverage and sensitivity$/ }).click();
  await expect(page.locator(".obsidian-detail summary").filter({ hasText: "Partial coverage" }).first()).toBeVisible();
});

test("At a glance shows the known investment subtotal without a participant difference", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investPartial}`);
  const table = page.locator("section.obsidian-panel").filter({
    has: page.getByRole("heading", { name: "At a glance" }),
  });
  const row = table.getByRole("row").filter({ hasText: "Nominal investment" });
  const partial = snapshots.investPartial.investment.participants.find(({ coverage }) => coverage.partial)!;
  const subtotal = resources.reduce((sum, resource) => sum + partial.views!.principal.total[resource], 0);
  await expect(row.getByRole("cell").filter({ hasText: "Known subtotal" })).toContainText(format.format(subtotal));
  await expect(row.getByRole("cell").last()).toHaveText("—");
  await expect(table.getByText("Values cover the orders with known costs.")).toBeVisible();
});

for (const [scenario, message] of [
  ["investNoCatalog", "No catalog is available for this game build."],
  ["investUnavailable", "Nominal investment is unavailable for this replay."],
]) {
  test(`${scenario} exposes the valuation state without resource amounts`, async ({ page }) => {
    await page.goto(`/matches/${coachIds[scenario]}/economy`);
    await expect(page.locator(".obsidian-content").getByText(message, { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("table", { name: "Resource", exact: true })).toHaveCount(0);
    await expect(page.locator(".metric-chart")).toHaveCount(0);
    if (scenario === "investNoCatalog") {
      const recorded = page.getByRole("table", { name: "Recorded order totals" });
      await expect(recorded.getByRole("rowheader")).toHaveCount(2);
    }
  });
}

test("M1–M2 show composition and timings before the military investment", async ({ page }) => {
  await page.goto(`/matches/${coachIds.investReady}/military`);
  const headings = page.locator(".obsidian-content h2");
  await expect(headings).toHaveText(["Units ordered", "Timings", "Military upgrades"]);
  await expect(page.getByText("Orders, not units alive.", { exact: true })).toHaveCount(1);
  await expect(page.locator(".metric-chart")).toHaveCount(0);
  const detail = page.locator("details.obsidian-detail").last();
  await expect(detail.locator("summary").first()).toHaveText("Military investment");
  await expect(detail).not.toHaveAttribute("open", "");
  await detail.locator("summary").first().click();
  await detail.getByText("Investment by age", { exact: true }).click();
  const table = detail.getByRole("table", { name: "Investment by age" });
  const { principal } = snapshots.investReady.investment.participants[1].views!;
  const military = principal.by_age_category["Castle Age"]?.military_unit;
  if (military) {
    const row = table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "You", exact: true }) })
      .filter({ has: page.getByRole("cell", { name: "Castle Age", exact: true }) });
    await expect(row.getByRole("cell").nth(1)).toContainText(format.format(military.food));
  }
});
