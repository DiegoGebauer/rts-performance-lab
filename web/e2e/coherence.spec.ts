import { expect, test, type Page } from "@playwright/test";
import { coherenceIds } from "./fixtures.mjs";

// SI-2: validación funcional y visual del panel «Strategic coherence» con Reviews sintéticos.
const devices = [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }] as const;
const panel = (page: Page) => page.locator("section", { has: page.getByRole("heading", { name: "Strategic coherence" }) });
const shot = (page: Page, name: string, device: string) =>
  page.screenshot({ path: `test-results/si2-coherence/${name}-${device}.png`, fullPage: true });

for (const device of devices) {
  test.describe(device.name, () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width: device.width, height: device.height });
    });

    test("continuity of a military opening reads as an observation, not a verdict", async ({ page }) => {
      await page.goto(`/matches/${coherenceIds.continuity}`);
      const coherence = panel(page);
      await expect(coherence).toBeVisible();
      await expect(coherence.getByText("The record shows more orders for Archers.").first()).toBeVisible();
      await expect(coherence.locator("details")).toHaveCount(3);
      const detail = coherence.locator("details").first();
      await detail.locator("summary").press("Enter");
      for (const title of ["Strategic interpretation", "What happened next", "Why it matters", "What you could consider"]) {
        await expect(detail.getByText(title, { exact: true })).toBeVisible();
      }
      await expect(coherence).not.toContainText(/mistake|error|wrong|fault|failed|should have|caused|cost you/i);
      await expect(page.getByRole("note").filter({ hasText: "was not evaluated" })).toHaveCount(0);
      await shot(page, "continuity", device.name);
    });

    test("a legitimate change of composition is described without blame", async ({ page }) => {
      await page.goto(`/matches/${coherenceIds.shift}`);
      const coherence = panel(page);
      await expect(coherence.getByText("Orders shifted from Archers to Knights.").first()).toBeVisible();
      await coherence.locator("details").first().locator("summary").press("Enter");
      await expect(coherence.locator("details[open]")).toContainText(/deliberate pivot/i);
      await expect(coherence.getByRole("button", { name: /^Show / })).toHaveCount(0);
      await shot(page, "shift", device.name);
    });

    test("a hybrid composition keeps the earlier line and shows the contrast as evidence", async ({ page }) => {
      await page.goto(`/matches/${coherenceIds.hybrid}`);
      const coherence = panel(page);
      await expect(coherence.getByText("The record shows more orders for Archers.").first()).toBeVisible();
      const detail = coherence.locator("details").filter({ hasText: "Review the evidence" }).first();
      await detail.locator("summary").press("Enter");
      await shot(page, "hybrid", device.name);
    });

    test("an interruption worth reviewing opens its interval on the timeline and the map exactly once", async ({ page }) => {
      await page.goto(`/matches/${coherenceIds.interrupted}`);
      const coherence = panel(page);
      const text = "No military orders follow the Archers reading in this window.";
      await expect(coherence.getByText(text).first()).toBeVisible();
      // The card text also appears in its own collapsed detail; nothing may repeat outside the coherence panel
      // (for example in «Key moments to review»).
      expect(await page.getByText(text).count()).toBe(await coherence.getByText(text).count());
      await expect(page.getByRole("heading", { name: "Key moments to review" }).locator("..").getByText(text)).toHaveCount(0);
      const show = coherence.getByRole("button", { name: /^Show / }).first();
      const label = (await show.getAttribute("aria-label")) ?? (await show.innerText());
      const interval = /(\d\d:\d\d–\d\d:\d\d)/.exec(label)?.[1];
      expect(interval).toBeTruthy();
      await shot(page, "interrupted", device.name);
      await show.press("Enter");
      await expect(page.getByRole("region", { name: "Match timeline" }).getByRole("status"))
        .toHaveText(`Review interval ${interval}`);
      await expect(coherence.getByRole("link", { name: "View on map" }).first()).toHaveAttribute("href", /[?]from=\d+&to=\d+$/);
      // The card's own link carries the interval to the Tactical Map (20:00–25:00 is 1200–1500 s).
      const link = coherence.getByRole("link", { name: "View on map" }).first();
      await expect(link).toHaveAttribute("href", /[?]from=1200&to=1500$/);
      await link.click();
      await expect(page).toHaveURL(/\/matches\/[^/]+\/map[?]from=1200&to=1500$/);
      await expect(page.getByText(/A Capability Gate blocks these layers/)).toBeVisible();
      await expect(page.getByRole("button", { name: /^Review window 1 / })).toHaveAttribute("aria-pressed", "true");
      await expect(page.getByRole("heading", { name: "Strategic coherence" })).toHaveCount(0);
      await shot(page, "interrupted-map", device.name);
    });

    for (const name of ["insufficient", "unstable"] as const) {
      test(`${name}: abstention shows no card and is never presented as an outcome`, async ({ page }) => {
        await page.goto(`/matches/${coherenceIds[name]}`);
        await expect(page.getByRole("heading", { name: "Strategic coherence" })).toHaveCount(0);
        await expect(page.locator(".obsidian-content")).not.toContainText(/no issues|all good|on track|coherent with/i);
        // The abstention is announced as such: neither a favourable result nor an error.
        const note = page.getByRole("note").filter({ hasText: "Strategic coherence was not evaluated" });
        await expect(note).toBeVisible();
        await expect(note).toContainText("neither a positive nor a negative result");
        await shot(page, name, device.name);
      });
    }
  });
}
