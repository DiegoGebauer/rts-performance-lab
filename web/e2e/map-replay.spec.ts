import { expect, test } from "@playwright/test";
import { mapIds } from "./map-fixtures.mjs";

test("map replay controls seek and pause when the timeline changes", async ({ page }) => {
  await page.clock.install();
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(`/matches/${mapIds.complete}/map`);
  const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
  const play = map.getByRole("button", { name: "Play", exact: true });
  await expect(play).toBeVisible();
  await play.click();
  await page.clock.runFor(1000);
  await expect(map.getByRole("button", { name: "Pause", exact: true })).toHaveAttribute("aria-pressed", "true");
  await map.getByRole("button", { name: "+30 s" }).click();
  await expect(map.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  await expect(map.getByText("Replay shows when orders were recorded. Units are not tracked.")).toBeVisible();
  await map.getByRole("button", { name: "Expand map" }).click();
  await expect(map.locator(".map-layout")).toHaveClass(/map-expanded/);
  await map.getByRole("button", { name: "Exit expanded map" }).click();
  await expect(map.locator(".map-layout")).not.toHaveClass(/map-expanded/);
});

test("map moments stay compact across scenarios and expose distinct map markers", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  let referenceHeight = 0;
  for (const id of [mapIds.scenarioA, mapIds.scenarioB, mapIds.scenarioC]) {
    await page.goto(`/matches/${id}/map`);
    const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
    const timeline = map.locator(".map-timeline");
    await expect(timeline).toBeVisible();
    const height = (await timeline.boundingBox())?.height ?? 0;
    if (!referenceHeight) referenceHeight = height;
    expect(height).toBeLessThanOrEqual(144);
    expect(Math.abs(height - referenceHeight)).toBeLessThanOrEqual(2);
  }
  const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
  await expect(map.locator('[data-marker="review"][aria-label="Review moment 1"]')).toBeVisible();
  await expect(map.locator('[data-marker="town-center"][aria-label^="Starting Town Center"]')).toHaveCount(2);
  const chip = map.locator(".map-timeline-cluster button").first();
  await chip.click();
  const member = map.locator(".map-timeline-popover button").first();
  await member.click();
  await expect(map.locator(".map-evidence")).toBeVisible();
  const canvasWidth = (await map.locator("canvas.match-map-canvas").boundingBox())?.width ?? 0;
  const panelWidth = (await map.locator(".map-layout").boundingBox())?.width ?? 1;
  expect(canvasWidth).toBeGreaterThanOrEqual(panelWidth * .6);
});

test("map canvas grows at 1440p and stays within the mobile viewport", async ({ page }) => {
  const widths: number[] = [];
  for (const [width, height] of [[1920, 1080], [2560, 1440], [360, 800]]) {
    await page.setViewportSize({ width, height });
    await page.goto(`/matches/${mapIds.scenarioC}/map`);
    const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
    const canvas = map.locator("canvas.match-map-canvas");
    await expect(canvas).toBeVisible();
    widths.push((await canvas.boundingBox())?.width ?? 0);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  }
  expect(widths[1]).toBeGreaterThan(widths[0]);
});

test("speed changes preserve replay time and navigation actions stop playback", async ({ page }) => {
  await page.clock.install();
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(`/matches/${mapIds.complete}/map`);
  const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
  const slider = map.getByRole("slider", { name: "Match time" });
  const play = map.getByRole("button", { name: "Play", exact: true });
  await play.click();
  await page.clock.runFor(1000);
  const before = Number(await slider.inputValue());
  await map.getByRole("button", { name: "4×" }).click();
  await page.clock.runFor(500);
  const after = Number(await slider.inputValue());
  expect(after).toBeGreaterThan(before);
  await slider.focus();
  await page.keyboard.press("ArrowRight");
  await expect(map.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  await expect(map.getByRole("button", { name: "Previous review moment" })).toBeDisabled();
  await map.getByRole("button", { name: "Next review moment" }).click();
  await expect(slider).toHaveValue("2100000");
  await expect(map.getByRole("button", { name: "Previous review moment" })).toBeDisabled();
  await map.getByRole("button", { name: "Next review moment" }).click();
  await expect(slider).toHaveValue("2130000");
  await expect(map.getByRole("button", { name: "Previous review moment" })).toBeEnabled();
  await map.getByRole("button", { name: "Expand map" }).click();
  await expect(map.locator(".map-layout")).toHaveClass(/map-expanded/);
  await expect(slider).toHaveValue("2130000");
  await map.getByRole("button", { name: "Exit expanded map" }).click();
  await expect(map.locator(".map-layout")).not.toHaveClass(/map-expanded/);
  await expect(slider).toHaveValue("2130000");
  await map.getByRole("button", { name: "Play", exact: true }).click();
  await page.clock.runFor(500);
  await map.locator(".map-timeline").getByRole("button", { name: /Review this moment #3/ }).click();
  await expect(slider).toHaveValue("2160000");
  await expect(map.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  const end = Number(await slider.getAttribute("max"));
  await slider.focus();
  await page.keyboard.press("End");
  await page.keyboard.press("ArrowLeft");
  await expect(slider).toHaveValue(String(end - 1000));
  await map.getByRole("button", { name: "Play", exact: true }).click();
  await page.clock.runFor(1500);
  await expect(slider).toHaveValue(String(end));
  await expect(map.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  await map.getByRole("button", { name: "Play", exact: true }).click();
  await expect(slider).toHaveValue("0");
});

test("expanded map fallback preserves the selected moment and replay time", async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(HTMLElement.prototype, "requestFullscreen", { configurable: true, value: undefined }));
  await page.goto(`/matches/${mapIds.complete}/map`);
  const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
  await map.locator(".map-timeline").getByRole("button", { name: /Review this moment #2/ }).click();
  const slider = map.getByRole("slider", { name: "Match time" });
  await expect(slider).toHaveValue("2130000");
  await map.getByRole("button", { name: "Expand map" }).click();
  await expect(map.locator(".map-layout")).toHaveClass(/map-expanded/);
  await expect(map.getByRole("heading", { name: "Review this moment #2" })).toBeVisible();
  await map.getByRole("button", { name: "Exit expanded map" }).click();
  await expect(slider).toHaveValue("2130000");
});

test("expanded map uses and exits the Fullscreen API when available", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLElement.prototype, "requestFullscreen", { configurable: true, value: function (this: HTMLElement) {
      Object.defineProperty(document, "fullscreenElement", { configurable: true, value: this });
      document.dispatchEvent(new Event("fullscreenchange"));
      return Promise.resolve();
    } });
    Object.defineProperty(Document.prototype, "exitFullscreen", { configurable: true, value: function () {
      Object.defineProperty(document, "fullscreenElement", { configurable: true, value: null });
      document.dispatchEvent(new Event("fullscreenchange"));
      return Promise.resolve();
    } });
  });
  await page.goto(`/matches/${mapIds.complete}/map`);
  const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
  await map.getByRole("button", { name: "Expand map" }).click();
  await expect(map.locator(".map-layout")).toHaveClass(/map-expanded/);
  await map.getByRole("button", { name: "Exit expanded map" }).click();
  await expect(map.locator(".map-layout")).not.toHaveClass(/map-expanded/);
});
