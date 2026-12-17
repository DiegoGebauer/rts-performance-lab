import { expect, test, type Page } from "@playwright/test";
import { mapIds } from "./map-fixtures.mjs";
import { project } from "../lib/map";

const panel = (page: Page) => page.locator("section.obsidian-panel").filter({
  has: page.getByRole("heading", { name: "Match map", exact: true }),
});
const openMatch = (page: Page, id: string) => page.goto(`/matches/${id}/map`);
const selectPoint = async (page: Page, point: readonly [number, number]) => {
  const canvas = page.locator("canvas.match-map-canvas");
  const rect = await canvas.boundingBox();
  if (!rect) throw new Error("Map canvas is unavailable");
  const [x, y] = project(point, 32);
  await canvas.click({ position: { x: rect.width * x, y: rect.height * y } });
};

test("tactical layers, timeline moments, evidence and related orders are interactive", async ({ page }) => {
  await openMatch(page, mapIds.complete);
  const map = panel(page);
  await expect(map.getByRole("checkbox", { name: "Contact candidates" })).toBeChecked();
  await expect(map.getByRole("checkbox", { name: "Review moments" })).toBeChecked();
  const hypotheses = map.getByRole("checkbox", { name: "Hypotheses" });
  await expect(hypotheses).not.toBeChecked();
  const timeline = map.locator(".map-timeline");
  await expect(timeline.getByRole("button", { name: /Review this moment/ })).toHaveCount(5);

  await timeline.getByRole("button", { name: /Review this moment #2/ }).click();
  await expect(map.getByRole("heading", { name: "Review this moment #2" })).toBeVisible();
  await expect(map.getByText("A target id was identified for the first time.")).toBeVisible();
  const slider = map.getByRole("slider", { name: "Match time" });
  await expect(slider).toHaveValue("2130000");
  await map.locator(".map-evidence").getByRole("button", { name: /Patrol/ }).click();
  await expect(slider).toHaveValue("2280000");
  await expect(map.getByRole("region", { name: "Selected map element" })).toContainText("Sequence 3000");

  await hypotheses.check();
  const hypothesis = timeline.getByRole("button", { name: /Early movement window/ });
  await hypothesis.click();
  await expect(map.locator(".map-evidence").getByText("Hypothesis · not validated")).toBeVisible();
  await expect(map.getByText("The rival ordered something nearby shortly after.")).toBeVisible();
  await expect(map.getByRole("heading", { name: "Rival orders nearby" })).toBeVisible();

  await selectPoint(page, [24, 20]);
  const links = map.locator(".map-building-links");
  await expect(links.getByRole("heading", { name: "Targeted by id" })).toBeVisible();
  await expect(links.getByText(/Destination within 10 tiles/)).toBeVisible();
  await expect(links.locator('[data-evidence="observed"]').first()).toBeVisible();
  await selectPoint(page, [21, 21]);
  await expect(map.getByText("Orders cannot be tied to this building by target id.")).toBeVisible();
});

test("gated capabilities remove only their own controls and sections", async ({ page }) => {
  await openMatch(page, mapIds.linksGated);
  const map = panel(page);
  await expect(map.getByRole("checkbox", { name: "Contact candidates" })).toBeVisible();
  await expect(map.getByRole("checkbox", { name: "Review moments" })).toBeVisible();
  await expect(map.getByRole("checkbox", { name: "Hypotheses" })).toHaveCount(0);
  await selectPoint(page, [24, 20]);
  await expect(map.locator(".map-building-links")).toHaveCount(0);

  await openMatch(page, mapIds.contactGated);
  await expect(panel(page).getByRole("checkbox", { name: "Ordered destinations" })).toBeVisible();
  await expect(panel(page).locator("canvas.match-map-canvas")).not.toHaveAttribute("data-destinations", "0");
});

test("the moment controls fit and work at 360 pixels without page overflow", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await openMatch(page, mapIds.complete);
  const map = panel(page);
  const moment = map.locator(".map-timeline").getByRole("button", { name: /Review this moment #1/ });
  await moment.click();
  await expect(map.getByRole("heading", { name: "Review this moment #1" })).toBeVisible();
  const widths = await page.evaluate(() => ({
    page: document.documentElement.scrollWidth,
    viewport: document.documentElement.clientWidth,
  }));
  expect(widths.page).toBeLessThanOrEqual(widths.viewport);
  await page.screenshot({ path: testInfo.outputPath("tactical-review-360.png"), fullPage: true });
  const fixedNote = "These are orders, not observed fights. The recording does not show unit positions, damage or losses.";
  const visibleText = (await map.locator(".map-timeline, .map-evidence, .map-building-links").allTextContents()).join("\n").replace(fixedNote, "");
  const forbidden = /combat|battle|fight|kill|casualt|damage|destroy|won|lost|victory|defeat/i;
  expect(forbidden.test(visibleText)).toBe(false);
});
