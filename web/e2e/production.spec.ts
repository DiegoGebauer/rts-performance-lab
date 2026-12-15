import { expect, test, type Page } from "@playwright/test";
import type { components } from "../lib/api-types";
import { ids } from "./fixtures.mjs";

type Response = components["schemas"]["ProductionResponse"];
const endpoint = "**/api/matches/*/production";
const path = (view: string) => `/matches/${ids.complete}/${view}`;
const count = (value: number, evidence: "observed" | "reconstructed" | "estimated" = "reconstructed") =>
  ({ value, evidence });
const response: Response = {
  engine: "production", engine_version: 3, configuration: "synthetic", build: 188329, save_version: 68.9,
  catalog_id: null, status: "ok", reason: null, limitations: [],
  capabilities: [{ id: "production.ordered", state: "experimental" }, { id: "production.estimates", state: "experimental" }],
  data: {
    unit_orders: {
      cancellations: [],
      participants: [{
        player: 1, cancel_commands: count(3, "observed"), unmatched_cancellations: count(1), net_is_upper_bound: true,
        units: [
          { unit_id: 83, name: "Villager", group: "villager", ordered: count(5, "observed"), cancelled: count(2),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(3), unqueued: count(0) },
          { unit_id: 38, name: "Knight", group: "military", ordered: count(4, "observed"), cancelled: count(1),
            cancelled_ambiguous: count(0), removed_with_building: count(1), net_ordered: count(2), unqueued: count(0) },
          { unit_id: 539, name: "Galley", group: "military", ordered: count(4, "observed"), cancelled: count(0),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(4), unqueued: count(0) },
        ],
      }],
    },
    unit_estimates: [{ player: 1, unit_id: 38, name: "Knight", estimated_produced: count(1, "estimated") }],
  },
};
const panel = (page: Page) => page.locator("section.obsidian-panel").filter({
  has: page.getByRole("heading", { name: "Cancellations and net orders", exact: true }),
});

test("experimental Military and Economy show the relevant cancelled or removed entries", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  await page.goto(path("military"));
  await expect(panel(page).getByText("Experimental · not verified on this game build")).toBeVisible();
  await expect(panel(page).getByRole("rowheader", { name: "Knight" })).toBeVisible();
  await expect(panel(page).getByRole("rowheader", { name: /Villager|Galley/ })).toHaveCount(0);
  await expect(panel(page).getByRole("columnheader", { name: "Removed with building" })).toBeVisible();
  await expect(panel(page).getByRole("columnheader", { name: "Estimated produced" })).toBeVisible();
  await expect(panel(page).getByText("≤ 2")).toBeVisible();
  await expect(panel(page).getByText("3 cancel commands recorded; 1 could not be matched to a queued item.")).toBeVisible();
  await page.goto(path("economy"));
  await expect(panel(page).getByRole("rowheader", { name: "Villager" })).toBeVisible();
  await expect(panel(page).getByRole("rowheader", { name: "Knight" })).toHaveCount(0);
  await expect(panel(page).getByRole("columnheader", { name: /Removed with building|Estimated produced/ })).toHaveCount(0);
});

test("Military keeps its recorded orders notice with production gated", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({
    json: { ...response, status: "gated", data: {},
      capabilities: [{ id: "production.ordered", state: "gated" }] } satisfies Response,
  }));
  const loaded = page.waitForResponse((res) => res.url().endsWith("/production"));
  await page.goto(path("military"));
  await loaded;
  await expect(page.getByText("Ordered units include orders that were later cancelled.")).toBeVisible();
  await expect(panel(page)).toHaveCount(0);
});

test("available matches with no cancellations explain the empty table", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({
    json: { ...response, data: { unit_orders: { cancellations: [], participants: [{
      player: 1, units: [], cancel_commands: count(0, "observed"),
      unmatched_cancellations: count(0), net_is_upper_bound: false,
    }] } } } satisfies Response,
  }));
  await page.goto(path("military"));
  await expect(panel(page).getByText("No queue entries were reconstructed", { exact: false })).toBeVisible();
  await expect(panel(page).getByRole("table")).toHaveCount(0);
});

test("experimental matches with older production data can be uploaded again", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({
    json: { ...response, status: "not_computed", reason: "reupload_required", data: {} } satisfies Response,
  }));
  await page.goto(path("economy"));
  await expect(panel(page).getByRole("link", { name: /Upload the recording again/ })).toHaveAttribute("href", "/");
});

test("the cancellations panel fits a phone screen", async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  await page.goto(path("military"));
  await expect(panel(page)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth))
    .toBeLessThanOrEqual(0);
  await panel(page).screenshot({ path: info.outputPath("panel-mobile.png") });
});
