import { expect, test, type Page } from "@playwright/test";
import type { components } from "../lib/api-types";
import { productionGross, productionId } from "./fixtures.mjs";

type Response = components["schemas"]["ProductionResponse"];
const endpoint = "**/api/matches/*/production";
const path = (view: string) => `/matches/${productionId}/${view}`;
const count = (value: number, evidence: "observed" | "reconstructed" | "estimated" = "reconstructed") =>
  ({ value, evidence });
const cancellation = (seq: number, t_ms: number, unit_id: number | null,
  status: components["schemas"]["Cancellation"]["status"] = "matched"): components["schemas"]["Cancellation"] => ({
  seq, t_ms, unit_id, status, player: 1, order_seq: unit_id === null ? null : seq,
  evidence: "observed", match_evidence: "reconstructed", slot_semantics: "unit", multiple_unverified: false,
});
const sample = (t_ms: number, military: number, villager: number) => ({
  t_ms, military: { ordered: count(military), ordered_max: count(military) },
  villager: { ordered: count(villager), ordered_max: count(villager) },
});
const response: Response = {
  engine: "production", engine_version: 3, configuration: "synthetic", build: 188329, save_version: 68.9,
  catalog_id: null, status: "ok", reason: null, limitations: [],
  capabilities: [{ id: "production.ordered", state: "experimental" }, { id: "production.estimates", state: "experimental" }],
  data: {
    unit_orders: {
      cancellations: [
        cancellation(1, 63300, 83), cancellation(2, 64100, 83),
        cancellation(3, 650333, 4), cancellation(4, 650333, 4), cancellation(5, 910222, 93),
        cancellation(6, 1500123, 38), cancellation(7, 1500500, 38, "ambiguous_slot"),
        cancellation(8, 2050400, null, "no_pending_item"),
      ],
      participants: [{
        player: 1, cancel_commands: count(8, "observed"), unmatched_cancellations: count(1), net_is_upper_bound: true,
        units: [
          { unit_id: 83, name: "Villager", group: "villager", ordered: count(5, "observed"), cancelled: count(2),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(3), unqueued: count(0) },
          { unit_id: 38, name: "Knight", group: "military", ordered: count(4, "observed"), cancelled: count(2),
            cancelled_ambiguous: count(1), removed_with_building: count(1), net_ordered: count(1), unqueued: count(0) },
          { unit_id: 4, name: "Archer", group: "military", ordered: count(2, "observed"), cancelled: count(2),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(0), unqueued: count(0) },
          { unit_id: 93, name: "Spearman", group: "military", ordered: count(1, "observed"), cancelled: count(1),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(0), unqueued: count(0) },
          { unit_id: 539, name: "Galley", group: "military", ordered: count(4, "observed"), cancelled: count(0),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(4), unqueued: count(0) },
          { unit_id: 74, name: "Militia", group: "military", ordered: count(6, "observed"), cancelled: count(0),
            cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(6), unqueued: count(0) },
        ],
      }, {
        player: 2, cancel_commands: count(0), unmatched_cancellations: count(0), net_is_upper_bound: false,
        units: [{ unit_id: 448, name: "Scout Cavalry", group: "military", ordered: count(8, "observed"), cancelled: count(0),
          cancelled_ambiguous: count(0), removed_with_building: count(0), net_ordered: count(8), unqueued: count(0) }],
      }],
    },
    unit_estimates: [{ player: 1, unit_id: 38, name: "Knight", estimated_produced: count(1, "estimated") }],
    ordered: productionGross.map(({ player, samples }) => ({
      player, points: samples.map(([t_ms, military, villager]) => sample(t_ms, military, villager)),
    })),
  },
};
const panel = (page: Page) => page.locator("details.obsidian-detail").filter({ hasText: "Cancellation details" });
const net = (page: Page) => page.getByRole("button", { name: "Net orders · Experimental", exact: true });
const timeline = (page: Page) => page.locator("details.obsidian-detail").filter({
  has: page.locator("summary", { hasText: "Cumulative military orders" }),
});

test("experimental Military and Economy show the relevant cancelled or removed entries", async ({ page }) => {
  let requests = 0;
  await page.route(endpoint, (route) => {
    requests++;
    return route.fulfill({ json: response });
  });
  await page.goto(path("military"));
  await expect(panel(page)).toBeVisible();
  await expect(panel(page)).not.toHaveAttribute("open");
  await expect(panel(page)).toContainText("8 cancel commands · 1 unmatched");
  await expect(page.getByRole("heading", { name: /Order cancellations|Cancellations and net orders/ })).toHaveCount(0);
  await panel(page).locator("summary").click();
  await expect(panel(page).getByText("Experimental · not verified on this game build")).toBeVisible();
  await expect(panel(page).getByRole("rowheader", { name: "Knight" })).toBeVisible();
  await expect(panel(page).getByRole("rowheader", { name: /Villager|Galley/ })).toHaveCount(0);
  await expect(panel(page).getByRole("columnheader", { name: "Removed with building" })).toBeVisible();
  await expect(panel(page).getByRole("columnheader", { name: "Estimated produced" })).toBeVisible();
  await expect(panel(page).getByText("≤ 2")).toBeVisible();
  await expect(panel(page).getByText("8 cancel commands recorded; 1 could not be matched to a queued item.")).toBeVisible();
  await page.getByRole("link", { name: "Economy", exact: true }).click();
  await expect(page.getByText("Villagers: 5 ordered · 3 net (≤)")).toBeVisible();
  await expect(page.getByText("Villagers: — ordered · — net")).toBeVisible();
  await expect(panel(page)).not.toHaveAttribute("open");
  await panel(page).locator("summary").click();
  await expect(panel(page).getByRole("rowheader", { name: "Villager" })).toBeVisible();
  await expect(panel(page).getByRole("rowheader", { name: "Knight" })).toHaveCount(0);
  await expect(panel(page).getByRole("columnheader", { name: /Removed with building|Estimated produced/ })).toHaveCount(0);
  expect(requests).toBe(1);
});

test("Military defaults to gross and keeps upgrades, counts and gross evidence accessible", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  await page.goto(path("military"));
  const gross = page.getByRole("button", { name: "Gross orders", exact: true });
  const lines = page.locator(".composition-line");
  await expect(gross).toHaveAttribute("aria-pressed", "true");
  await expect(lines.filter({ hasText: "Archer line" })).toBeVisible();
  await net(page).click();
  await expect(net(page)).toHaveAttribute("aria-pressed", "true");
  await expect(lines.filter({ hasText: "Archer line" })).toHaveCount(0);
  const knight = lines.filter({ hasText: "Knight line" });
  await expect(knight).toContainText("4 ordered · 1 cancelled");
  await expect(knight).toContainText("≤ 2");
  await expect(knight.locator(".composition-cancelled")).toBeVisible();
  const spears = lines.filter({ hasText: "Spearman line" });
  await expect(spears).toContainText("The only order was cancelled");
  await expect(spears).toContainText("Pikeman");
  await expect(spears.locator(".bar-track")).toHaveCount(0);
  const militia = lines.filter({ hasText: "Militia line" });
  await expect(militia).toContainText("net unavailable");
  await expect(militia.locator(":scope > strong")).toHaveText("7");
  await expect(page.getByText("Upgrade-segment counts are gross orders.")).toBeVisible();
  await expect(page.getByText("1 fully cancelled entry hidden")).toBeVisible();
  await page.getByRole("button", { name: "Show gross orders" }).click();
  await expect(gross).toHaveAttribute("aria-pressed", "true");
  await expect(lines.filter({ hasText: "Archer line" })).toBeVisible();
  await page.locator("summary", { hasText: "First order of each unit type" }).first().click();
  await expect(page.getByRole("table", { name: "First order of each unit type" }).first()).toBeVisible();
});

test("Military shows an optional net step chart alongside the gross orders table", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  await page.goto(path("military"));
  const detail = timeline(page);
  await detail.locator("summary").first().click();
  await expect(detail.getByRole("table", { name: "Cumulative military orders" })).toBeVisible();
  await expect(detail.getByRole("button", { name: "Gross ordered" })).toHaveAttribute("aria-pressed", "true");
  await detail.getByRole("button", { name: "Net ordered (experimental)" }).click();
  await expect(detail.locator('[data-metric="net-ordered"] .recharts-line')).toHaveCount(2);
  await expect(detail.getByText(/≤ Net ordered from 25:00/)).toBeVisible();
  await expect(detail.locator(".cancellation-axis-track i")).toHaveCount(5);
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
  await expect(net(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Net ordered (experimental)" })).toHaveCount(0);
  await page.getByRole("link", { name: "Economy", exact: true }).click();
  await expect(page.getByText(/^Villagers:/)).toHaveCount(0);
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
  await panel(page).locator("summary").click();
  await expect(panel(page).getByText("No queue entries were reconstructed", { exact: false })).toBeVisible();
  await expect(panel(page).getByRole("table")).toHaveCount(0);
  await expect(page.locator(".military-order-chart")).toHaveCount(0);
});

test("older matches without unit order data ask for a new upload instead of a cancellation detail", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({
    json: { ...response, status: "not_computed", reason: "reupload_required", data: {} } satisfies Response,
  }));
  const loaded = page.waitForResponse((res) => res.url().endsWith("/production"));
  await page.goto(path("economy"));
  await loaded;
  await expect(panel(page)).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Upload the recording again to see cancellations and net orders." })).toBeVisible();
  await expect(page.getByText(/^Villagers:/)).toHaveCount(0);
});

test("a visible capability with a missing cancellation stream keeps only the gross Military data", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ json: { ...response, data: {
    ...response.data, unit_orders: { ...response.data.unit_orders!, cancellations: null },
  } } }));
  const loaded = page.waitForResponse((res) => res.url().endsWith("/production"));
  await page.goto(path("military"));
  await loaded;
  await timeline(page).locator("summary").first().click();
  await expect(page.getByRole("table", { name: "Cumulative military orders" })).toBeVisible();
  await expect(page.locator(".military-order-chart")).toHaveCount(0);
  await expect(net(page)).toHaveCount(0);
  await expect(panel(page)).toHaveCount(0);
  await expect(page.getByText("Cancellation data is unavailable for this match.")).toBeVisible();
});

test("net Military and expanded cancellation details fit a 360px phone", async ({ page }, info) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  await page.goto(path("military"));
  await net(page).click();
  await expect(panel(page)).toBeVisible();
  await panel(page).locator("summary").click();
  await timeline(page).locator("summary").first().click();
  await timeline(page).getByRole("button", { name: "Net ordered (experimental)" }).click();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth))
    .toBeLessThanOrEqual(0);
  await panel(page).screenshot({ path: info.outputPath("panel-mobile.png") });
});

test("net order labels avoid implying production or losses", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ json: { ...response,
    capabilities: response.capabilities.filter(({ id }) => id === "production.ordered") } }));
  await page.goto(path("military"));
  await net(page).click();
  await timeline(page).locator("summary").first().click();
  await panel(page).locator("summary").click();
  const composition = page.locator(".obsidian-panel").filter({
    has: page.getByRole("heading", { name: "Units ordered", exact: true }),
  });
  const text = await Promise.all([composition, timeline(page), panel(page)].map((item) => item.innerText()));
  expect(text.join(" ")).not.toMatch(/\b(?:units? produced|units? trained|loss(?:es)?|killed|destroyed)\b/i);
  await page.getByRole("link", { name: "Economy", exact: true }).click();
  const villagers = page.getByText(/^Villagers:/);
  await expect(villagers.first()).toBeVisible();
  expect((await villagers.allTextContents()).join(" ")).not.toMatch(/\b(?:production|produced|trained|loss(?:es)?)\b/i);
});

test("desktop documentation screenshots show net Military and Economy", async ({ page }) => {
  const folder = process.env.RTSLAB_DOC_SHOTS;
  test.skip(!folder, "RTSLAB_DOC_SHOTS");
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  for (const [width, height] of [[1920, 1080], [2560, 1440]]) {
    await page.setViewportSize({ width, height });
    await page.goto(path("military"));
    await net(page).click();
    await page.screenshot({ path: `${folder}/ux-2-military-${width}x${height}.png`, animations: "disabled" });
    await timeline(page).locator("summary").first().click();
    await timeline(page).getByRole("button", { name: "Net ordered (experimental)" }).click();
    const chart = page.locator(".military-order-chart");
    await expect(chart.locator(".recharts-line")).toHaveCount(2);
    await chart.scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${folder}/ux-2-timeline-${width}x${height}.png`, animations: "disabled" });
    await page.getByRole("link", { name: "Economy", exact: true }).click();
    await expect(page.getByText("Villagers: 5 ordered · 3 net (≤)")).toBeVisible();
    await page.screenshot({ path: `${folder}/ux-2-economy-${width}x${height}.png`, animations: "disabled" });
  }
});

// Capturas sintéticas para la documentación. Solo con RTSLAB_DOC_SHOTS=<carpeta>.
test("synthetic documentation screenshots of net Military", async ({ page }) => {
  const folder = process.env.RTSLAB_DOC_SHOTS;
  test.skip(!folder, "Define RTSLAB_DOC_SHOTS para generar capturas.");
  test.setTimeout(90_000);
  await page.route(endpoint, (route) => route.fulfill({ json: response }));
  for (const [width, height] of [[1920, 1080], [2560, 1440]]) {
    await page.setViewportSize({ width, height });
    await page.goto(path("military"));
    await net(page).click();
    await page.screenshot({ path: `${folder}/military-net-${width}x${height}.png`, fullPage: true, animations: "disabled" });
  }
});
