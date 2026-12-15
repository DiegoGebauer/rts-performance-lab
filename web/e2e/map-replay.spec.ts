import { expect, test } from "@playwright/test";
import { mapIds } from "./map-fixtures.mjs";

test("map replay controls seek and pause when the timeline changes", async ({ page }) => {
  await page.clock.install();
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(`/matches/${mapIds.complete}`);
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
