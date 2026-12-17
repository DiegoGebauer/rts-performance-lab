import { expect, test, type Page } from "@playwright/test";
import { ids } from "./fixtures.mjs";
import { mapIds } from "./map-fixtures.mjs";
import { project } from "../lib/map";

const review = (id: string) => "/matches/" + id;
const tacticalMap = (id: string) => review(id) + "/map";
const panel = (page: Page) => page.locator("section.obsidian-panel").filter({
  has: page.getByRole("heading", { name: "Match map", exact: true }),
});
const canvas = (page: Page) => page.locator("canvas.match-map-canvas");
const setTime = (page: Page, milliseconds: number) => page.getByRole("slider", { name: "Match time" })
  .evaluate((element: HTMLInputElement, value) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(element, String(value));
    element.dispatchEvent(new Event("input", { bubbles: true }));
  }, milliseconds);

test("all gated layers show loading, gate details and a local preview without a canvas", async ({ page }) => {
  let release = () => {};
  const waiting = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/matches/*/tactical", async (route) => {
    await waiting;
    await route.continue();
  });
  try {
    await page.goto(tacticalMap(ids.complete));
    await expect(panel(page).getByRole("status")).toHaveText("Loading map layers…");
    await expect(page.getByRole("heading", { name: "Coach windows" })).toBeVisible();
    await expect(canvas(page)).toHaveCount(0);
  } finally {
    release();
  }
  await expect(panel(page).getByText(/blocks these layers until they are verified/)).toBeVisible();
  await expect(panel(page).getByRole("list")).toContainText("Terrain");
  await expect(panel(page).getByRole("list")).toContainText("Ordered destinations");
  await expect(panel(page).getByText("RTSLAB_WEB_EXPERIMENTAL=1")).toBeHidden();
  await panel(page).getByText("Local experimental preview").press("Enter");
  await expect(panel(page).getByText("RTSLAB_WEB_EXPERIMENTAL=1")).toBeVisible();
  await expect(panel(page).getByText(/unverified layers marked Experimental/)).toBeVisible();
  await expect(canvas(page)).toHaveCount(0);
  await page.goto(review(ids.complete) + "/data");
  await expect(page.getByText("Data & Methodology", { exact: true }).last()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Map engines" })).toHaveCount(0);
});

test("partial gates preserve disabled and empty layers and report orders missing a point", async ({ page }) => {
  await page.goto(tacticalMap(mapIds.partial));
  await expect(panel(page)).toBeVisible();
  await expect(panel(page).getByText("Experimental", { exact: true })).toHaveCount(0);
  await expect(panel(page).getByRole("checkbox", { name: /Terrain|Probable water/ })).toHaveCount(0);
  await expect(panel(page).getByRole("checkbox", { name: /Starting Town Centers/ })).toBeDisabled();
  await expect(panel(page).getByText("Unavailable for this match")).toBeVisible();
  const blocked = panel(page).locator("details").filter({ has: page.getByText("Layers blocked by a Capability Gate") });
  await expect(blocked).toBeVisible();
  await expect(blocked.getByRole("list")).toBeHidden();
  await blocked.locator("summary").press("Enter");
  await expect(blocked.getByRole("listitem").filter({ hasText: /^Terrain$/ })).toBeVisible();
  await expect(panel(page).getByRole("checkbox", { name: /Fortification orders/ })).toBeEnabled();
  await expect(panel(page).getByText("1 order has no recorded location.", { exact: false })).toHaveCount(2);
  await expect(canvas(page)).toHaveAttribute("data-fortifications", "0");
  await expect(canvas(page)).toHaveAttribute("data-constructions", "0");
  await expect(canvas(page)).toHaveAttribute("data-destinations", "1");
});

test("experimental matches show loading while an engine response is pending", async ({ page }) => {
  let release = () => {};
  const waiting = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/matches/*/tactical", async (route) => {
    await waiting;
    await route.continue();
  });
  const spatial = page.waitForResponse((response) => response.url().endsWith("/map"));
  try {
    await page.goto(tacticalMap(mapIds.complete));
    await spatial;
    await expect(panel(page).getByRole("status")).toHaveText("Loading map layers…");
    await expect(canvas(page)).toHaveCount(0);
  } finally {
    release();
  }
  await expect(canvas(page)).toBeVisible();
});

test("experimental layers, time, player and action filters preserve order semantics", async ({ page }) => {
  await page.goto(tacticalMap(mapIds.complete));
  const map = panel(page);
  await expect(map.getByText("Experimental", { exact: true })).toBeVisible();
  await expect(map.getByText(/have not been verified for this build/)).toBeVisible();
  await expect(map.getByText(/synthetic-group/i)).toHaveCount(0);
  await expect(canvas(page)).toHaveAttribute("data-terrain", "1024");
  await expect(canvas(page)).toHaveAttribute("data-water", "224");
  await expect(canvas(page)).toHaveAttribute("data-town-centers", "2");
  await expect(canvas(page)).toHaveAttribute("data-resources", "4");
  await expect(canvas(page)).toHaveAttribute("data-constructions", "2");
  await expect(canvas(page)).toHaveAttribute("data-fortifications", "1");
  await expect(canvas(page)).toHaveAttribute("data-destinations", "2");

  const window = map.getByRole("combobox", { name: "Destination window" });
  await expect(window).toHaveValue("60000");
  await window.selectOption({ label: "Last 5 min" });
  await expect(canvas(page)).toHaveAttribute("data-destinations", "3");
  await window.selectOption({ label: "So far" });
  await expect(canvas(page)).toHaveAttribute("data-destinations", "2053");
  await map.locator("summary").filter({ hasText: "Visible orders · 2056" }).click();
  await expect(map.getByText("Showing 50 of 2056 visible orders")).toBeVisible();

  await map.getByRole("checkbox", { name: "Move", exact: true }).uncheck();
  await expect(canvas(page)).toHaveAttribute("data-destinations", "4");
  const opponent = map.getByRole("button", { name: "Opponent", exact: true });
  await opponent.click();
  await expect(opponent).toHaveAttribute("aria-pressed", "false");
  await expect(canvas(page)).toHaveAttribute("data-destinations", "2");
  await expect(canvas(page)).toHaveAttribute("data-town-centers", "1");
  await expect(canvas(page)).toHaveAttribute("data-constructions", "1");
  await expect(canvas(page)).toHaveAttribute("data-resources", "4");

  await setTime(page, 842000);
  await expect(map.getByRole("slider")).toHaveAttribute("aria-valuetext", "14:02");
  await expect(canvas(page)).toHaveAttribute("data-destinations", "1");
  await expect(canvas(page)).toHaveAttribute("data-fortifications", "1");
  await map.getByRole("button", { name: /Attack ground.*Sequence 10/ }).press("Enter");
  const selection = map.getByRole("region", { name: "Selected map element" });
  await expect(selection).toContainText("According to the order at 14:02");
  await expect(selection).toContainText("Attack ground");
  await expect(selection.locator('[data-evidence="observed"]')).toBeVisible();
  await map.getByRole("slider", { name: "Match time" }).press("Home");
  await expect(selection).toHaveCount(0);
  await expect(canvas(page)).toHaveAttribute("data-fortifications", "0");
  await expect(canvas(page)).toHaveAttribute("data-constructions", "0");
  await expect(canvas(page)).toHaveAttribute("data-town-centers", "1");
  await map.getByRole("checkbox", { name: /Starting Town Centers/ }).uncheck();
  await expect(canvas(page)).toHaveAttribute("data-town-centers", "0");
});

test("click inspection, zoom shortcuts, wheel and panning operate on the canvas", async ({ page }) => {
  await page.goto(tacticalMap(mapIds.complete));
  const map = panel(page);
  const stage = canvas(page);
  await stage.scrollIntoViewIfNeeded();
  const box = (await stage.boundingBox())!;
  const clickTile = async (point: [number, number]) => {
    const [x, y] = project(point, 32);
    await stage.click({ position: { x: x * box.width, y: y * box.height } });
  };
  await clickTile([10, 12]);
  const selection = map.getByRole("region", { name: "Selected map element" });
  await expect(selection).toContainText("Starting Town Center");
  await expect(selection).toContainText("Tile 10, 12");
  await expect(selection).not.toContainText("Sequence");
  await expect(selection.locator('[data-evidence="reconstructed"]')).toBeVisible();
  await clickTile([17, 11]);
  await expect(selection).toContainText("Ordered Watch Tower");
  await expect(selection).toContainText("Nominal minimum range 1");
  await map.getByRole("button", { name: "Zoom in" }).click();
  await expect(stage).toHaveAttribute("data-zoom", "2");
  await stage.press("+");
  await expect(stage).toHaveAttribute("data-zoom", "4");
  await stage.press("ArrowLeft");
  await stage.press("-");
  await expect(stage).toHaveAttribute("data-zoom", "2");
  await stage.press("0");
  await expect(stage).toHaveAttribute("data-zoom", "1");
  await stage.hover();
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -120);
  await page.keyboard.up("Control");
  await expect(stage).toHaveAttribute("data-zoom", "2");
  await stage.hover();
  const current = (await stage.boundingBox())!;
  await page.mouse.down();
  await page.mouse.move(current.x + current.width * 0.8, current.y + current.height / 2, { steps: 5 });
  await page.mouse.up();
  await expect(stage).toHaveAttribute("data-zoom", "2");
  await map.getByRole("button", { name: "Reset zoom" }).click();
  await expect(stage).toHaveAttribute("data-zoom", "1");
});

for (const { id, message, otherLayer, link } of [
  { id: mapIds.reupload, message: "These layers have not been computed for this match.", link: true },
  { id: mapIds.catalogChanged, message: "The game catalog has changed since these layers were computed.", link: true },
  { id: mapIds.disabled, message: "The map engines are disabled in the local API." },
  { id: mapIds.gatedStatus, message: "A Capability Gate blocks these layers" },
  { id: mapIds.unsupported, message: "The starting base could not be identified.", otherLayer: "data-destinations" },
  { id: mapIds.failed, message: "The engine exceeded its time limit.", otherLayer: "data-town-centers" },
]) {
  test("map state: " + message, async ({ page }) => {
    await page.goto(tacticalMap(id));
    await expect(panel(page).getByText(message, { exact: false })).toBeVisible();
    if (otherLayer) await expect(canvas(page)).toHaveAttribute(otherLayer, "2");
    else await expect(canvas(page)).toHaveCount(0);
    if (link) await expect(panel(page).getByRole("link", { name: "Upload the recording again" })).toHaveAttribute("href", "/");
  });
}

test("request errors stay visible with and without layers and retry independently", async ({ page }) => {
  await page.route("**/api/matches/" + ids.complete + "/tactical", (route) =>
    route.fulfill({ status: 503, json: {}, headers: { "Access-Control-Allow-Origin": "*" } }));
  await page.goto(tacticalMap(ids.complete));
  await expect(panel(page).getByText("The local API could not load this response.", { exact: false })).toBeVisible();
  await expect(panel(page).getByRole("button", { name: "Retry" })).toBeEnabled();
  await expect(canvas(page)).toHaveCount(0);
  await page.goto(tacticalMap(mapIds.requestError));
  const map = panel(page);
  await expect(map.getByText("The local API could not load this response.", { exact: false })).toBeVisible();
  await expect(canvas(page)).toHaveAttribute("data-town-centers", "2");
  await page.route("**/api/matches/" + mapIds.requestError + "/tactical", async (route) => {
    const response = await route.fetch({ url: route.request().url().replace(mapIds.requestError, mapIds.complete) });
    await route.fulfill({ response });
  });
  await map.getByRole("button", { name: "Retry" }).click();
  await expect(canvas(page)).toHaveAttribute("data-destinations", "2");
  await expect(map.getByRole("button", { name: "Retry" })).toHaveCount(0);
});

test("Data & Methodology shows provenance, visible gates and translated limitations", async ({ page }) => {
  await page.goto(review(mapIds.complete) + "/data");
  const engines = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Map engines" }) });
  await expect(engines.getByText("synthetic-spatial/1")).toBeVisible();
  await expect(engines.getByText("synthetic-tactical/1")).toBeVisible();
  await expect(engines.getByText("Engine version", { exact: true })).toHaveCount(2);
  await expect(engines.getByText("synthetic-catalog")).toBeVisible();
  await expect(engines.getByText("Available", { exact: true })).toHaveCount(2);
  await expect(engines.getByText("Starting Town Centers")).toBeVisible();
  await expect(engines.getByText("Ordered destinations")).toBeVisible();
  await expect(engines.getByText("Contact candidates", { exact: true })).toBeVisible();
  await expect(engines.getByText("Review moments", { exact: true })).toBeVisible();
  await engines.getByText("Spatial map · Limitations").click();
  await expect(engines.getByText("Effective range is unknown.")).toBeVisible();
  await expect(engines.getByText("effective_range_unknown")).toHaveCount(0);
  await expect(engines.getByText("Not used by design")).toBeVisible();
  await engines.getByText("Tactical destinations · Limitations").click();
  await expect(engines.getByText("Tactical destinations run without a game catalog by design.")).toBeVisible();
  await expect(engines.getByText("A compatible catalog is unavailable.")).toHaveCount(0);
});

for (const width of [390, 1280, 1366, 1920, 2560]) {
  test("map fits a viewport of " + width + " px", async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.goto(tacticalMap(mapIds.complete));
    await expect(canvas(page)).toHaveAttribute("data-destinations", "2");
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    if (process.env.RTSLAB_SHOTS !== "none") await panel(page).screenshot({ path: testInfo.outputPath("match-map-" + width + ".png") });
  });
}

test("semantic map selects wall segments and ordered buildings in both orientations", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
  await page.setViewportSize({ width: 390, height: 1000 });
  await page.goto(tacticalMap(mapIds.semantic));
  const map = panel(page);
  const stage = canvas(page);
  const selection = map.getByRole("region", { name: "Selected map element" });
  const click = async (point: [number, number], orientation: "isometric" | "top_down") => {
    const [x, y] = project(point, 32, undefined, orientation);
    const box = (await stage.boundingBox())!;
    await stage.click({ position: { x: x * box.width, y: y * box.height } });
  };
  await expect(stage).toHaveAttribute("data-constructions", "6");
  await expect(stage).toHaveAttribute("data-fortifications", "1");
  await click([9, 22], "isometric");
  await expect(selection).toContainText("Ordered Town Center");
  await expect(selection).toContainText("Ordered by You");
  await expect(selection).toContainText("Catalog object data");
  await selection.getByRole("button", { name: "Clear selection" }).click();
  await expect(selection).toHaveCount(0);
  await map.getByRole("combobox", { name: "Orientation" }).selectOption({ label: "Top-down" });
  await expect(stage).toHaveAttribute("data-orientation", "top_down");
  const { width, height } = (await stage.boundingBox())!;
  expect(Math.abs(width - height)).toBeLessThan(2);
  await click([12, 8], "top_down");
  await expect(selection).toContainText("Ordered Palisade Wall");
  await expect(selection).toContainText("Tile 2, 8");
  await expect(selection).toContainText("End tile 16, 8");
  await expect(selection).toContainText("Sequence 6");
  await stage.press("Escape");
  await expect(selection).toHaveCount(0);
  await click([29, 23], "top_down");
  await expect(selection).toContainText("Unknown building (ID 9999)");
  await map.getByRole("checkbox", { name: "Unknown", exact: true }).uncheck();
  await expect(stage).toHaveAttribute("data-constructions", "5");
  await expect(selection).toHaveCount(0);
  await click([10, 12], "top_down");
  await expect(selection).toContainText("Starting Town Center");
  await click([0, 0], "top_down");
  await expect(selection).toHaveCount(0);
  await expect(stage).toHaveAttribute("data-density", "0");
  await map.getByRole("checkbox", { name: "Show order density" }).check();
  await expect(stage).toHaveAttribute("data-density", "1");
  await map.getByRole("combobox", { name: "Cell size" }).selectOption("4");
  await expect(stage).toHaveAttribute("data-density", "2");
  await map.getByRole("checkbox", { name: "Move", exact: true }).uncheck();
  await expect(stage).toHaveAttribute("data-density", "1");
  await map.getByRole("checkbox", { name: /Ordered destinations/ }).uncheck();
  await expect(stage).toHaveAttribute("data-destinations", "0");
  await expect(stage).toHaveAttribute("data-density", "1");
  await stage.press("+");
  await expect(stage).toHaveAttribute("data-zoom", "2");
  await stage.press("ArrowRight");
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  expect(errors).toEqual([]);
});

test("slider redraw median stays below 100 ms with 5000 destinations and 500 constructions", async ({ page }) => {
  await page.goto(tacticalMap(mapIds.stress));
  const map = panel(page);
  const stage = canvas(page);
  await map.getByRole("combobox", { name: "Destination window" }).selectOption({ label: "So far" });
  await map.getByRole("checkbox", { name: "Show order density" }).check();
  await expect(stage).toHaveAttribute("data-destinations", "5000");
  await expect(stage).toHaveAttribute("data-constructions", "500");
  const median = await map.getByRole("slider").evaluate(async (slider: HTMLInputElement) => {
    const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
    const nextFrame = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    const times = [];
    for (let i = 0; i < 25; i++) {
      await nextFrame();
      const start = performance.now();
      set.call(slider, String(990000 + i * 400));
      slider.dispatchEvent(new Event("input", { bubbles: true }));
      await nextFrame();
      await nextFrame();
      if (i >= 4) times.push(performance.now() - start);
    }
    return times.sort((a, b) => a - b)[10];
  });
  console.log(`Slider redraw median with density: ${median.toFixed(1)} ms`);
  expect(median).toBeLessThan(100);
});

