import { test, type Page } from "@playwright/test";
import { mapIds } from "./map-fixtures.mjs";
import { project } from "../lib/map";

// Capturas sintéticas para la documentación. Solo se ejecutan con RTSLAB_DOC_SHOTS=<carpeta>.
const folder = process.env.RTSLAB_DOC_SHOTS;
const panel = (page: Page) => page.locator("section.obsidian-panel").filter({
  has: page.getByRole("heading", { name: "Match map", exact: true }),
});

test.skip(!folder, "Define RTSLAB_DOC_SHOTS para generar capturas.");

test("synthetic documentation screenshots", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1500 });
  await page.goto(`/matches/${mapIds.complete}`);
  const map = panel(page);
  await map.getByRole("button", { name: /Review this moment #2/ }).click();
  await map.screenshot({ path: `${folder}/review-moment.png` });
  await map.getByRole("checkbox", { name: "Hypotheses" }).check();
  await map.getByRole("button", { name: /Early movement window/ }).click();
  await map.screenshot({ path: `${folder}/hypothesis-window.png` });
  const canvas = page.locator("canvas.match-map-canvas");
  const rect = await canvas.boundingBox();
  if (!rect) throw new Error("Map canvas is unavailable");
  const [x, y] = project([24, 20], 32);
  await canvas.click({ position: { x: rect.width * x, y: rect.height * y } });
  await map.screenshot({ path: `${folder}/building-links.png` });
});
