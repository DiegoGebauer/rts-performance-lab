import { expect, test, type Page } from "@playwright/test";
import { coachIds, ids } from "./fixtures.mjs";
import { mapIds } from "./map-fixtures.mjs";
import { showcaseId } from "./showcase-fixtures.mjs";

const timings = "Economic technology timings";
const mapRoute = `/matches/${mapIds.semantic}/map`;

test("semantic zoom draws progressively more information and keeps tactical controls", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  // Observe canvas operations so the test can check glyphs independently of pixel rounding.
  await page.addInitScript(() => {
    const proto = CanvasRenderingContext2D.prototype;
    const { clearRect, fill, fillText, fillRect, putImageData, stroke, setLineDash } = proto;
    let bitmapBuilds = 0;
    proto.putImageData = function (...args: [ImageData, number, number] | [ImageData, number, number, number, number, number, number]) {
      document.documentElement.dataset.testBitmaps = String(++bitmapBuilds);
      return Reflect.apply(putImageData, this, args);
    };
    const isMap = (canvas: HTMLCanvasElement) => canvas.classList.contains("match-map-canvas");
    proto.clearRect = function (...args) {
      if (isMap(this.canvas)) this.canvas.dataset.testFrame = "[]";
      return clearRect.apply(this, args);
    };
    function record(ctx: CanvasRenderingContext2D, value: string) {
      if (!isMap(ctx.canvas)) return;
      const values: string[] = JSON.parse(ctx.canvas.dataset.testFrame ?? "[]");
      ctx.canvas.dataset.testFrame = JSON.stringify([...values, value]);
    }
    proto.fill = function (...args: [pathOrRule?: Path2D | CanvasFillRule, rule?: CanvasFillRule]) {
      if (args[0] instanceof Path2D && isMap(this.canvas)) {
        const resourceColor = getComputedStyle(this.canvas).getPropertyValue("--gold-res").trim();
        if (this.fillStyle === resourceColor) record(this, "gold-mark");
      }
      return Reflect.apply(fill, this, args);
    };
    proto.fillText = function (...args) {
      record(this, `text:${args[0]}`);
      return fillText.apply(this, args);
    };
    proto.fillRect = function (...args) {
      if (args[2] === 3 || args[2] === 17) record(this, `resource:${args[2]}`);
      return fillRect.apply(this, args);
    };
    proto.stroke = function (...args: [] | [Path2D]) {
      if (this.globalAlpha === 0.45) record(this, "quiet");
      return args.length ? stroke.call(this, args[0]) : Reflect.apply(stroke, this, []);
    };
    proto.setLineDash = function (dash) {
      if ([...dash].join(",") === "4,3") record(this, "palisade");
      return setLineDash.call(this, dash);
    };
  });
  const unitIcons: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/icons/units") unitIcons.push(request.url());
  });
  await page.goto(mapRoute);
  const map = page.locator("section.obsidian-panel").filter({ has: page.getByRole("heading", { name: "Match map", exact: true }) });
  const canvas = map.locator("canvas");
  await expect(map.getByText("Experimental", { exact: true })).toBeVisible();
  await expect(map.getByText("Replay shows when orders were recorded. Units are not tracked.")).toBeVisible();
  const key = map.locator(".map-action-key");
  const summary = key.locator("summary");
  await summary.focus();
  await expect(summary).toHaveCSS("outline-style", "solid");
  await summary.press("Enter");
  await expect(key.locator("li")).toHaveText(["● Move", "◆ Order", "▲ Patrol", "× Attack move", "+ Attack ground"]);
  const bitmapBuilds = () => page.locator("html").getAttribute("data-test-bitmaps");
  const initialBuilds = await bitmapBuilds();
  const frame = async () => JSON.parse((await canvas.getAttribute("data-test-frame")) ?? "[]") as string[];
  await expect(canvas).toHaveAttribute("data-detail-level", "overview");
  await expect.poll(async () => (await frame()).filter((op) => op === "resource:3").length).toBe(5);
  expect(await frame()).toEqual(expect.arrayContaining(["quiet", "palisade"]));
  expect((await frame()).filter((op) => /^text:(Farm|House|Stone Wall|Gate|Starting Town Center)$/.test(op))).toEqual([]);

  await canvas.focus();
  await expect(canvas).toHaveCSS("outline-style", "solid");
  await canvas.press("+");
  await expect(canvas).toHaveAttribute("data-detail-level", "intermediate");
  expect(await frame()).toContain("quiet");
  expect(await frame()).toContain("gold-mark");
  const image = () => canvas.evaluate((element: HTMLCanvasElement) => element.toDataURL());
  const withGate = await image();
  const gate = map.getByRole("checkbox", { name: "Gates", exact: true });
  await gate.uncheck();
  await expect.poll(image).not.toBe(withGate);
  await gate.check();

  await canvas.press("+");
  await expect(canvas).toHaveAttribute("data-detail-level", "detail");
  await expect.poll(frame).toEqual(expect.arrayContaining([
    "resource:17", "text:G", "text:Farm", "text:House", "text:Stone Wall", "text:Gate (up.)", "text:Watch Tower",
  ]));
  expect(await frame()).not.toContain("quiet");
  expect(await bitmapBuilds()).toBe(initialBuilds);
  await expect(key.locator("li").nth(1)).toHaveText("◇ Order");
  await map.getByRole("checkbox", { name: /Initial resources/ }).uncheck();
  await expect(canvas).toHaveAttribute("data-resources", "0");
  await expect.poll(async () => (await frame()).includes("resource:17")).toBe(false);
  await map.getByRole("checkbox", { name: "Hypotheses" }).check();
  await map.locator(".map-timeline").getByRole("button", { name: /Early movement window/ }).click();
  await expect(map.locator(".map-evidence")).toContainText("Hypothesis · not validated");
  await expect(map.locator(".map-canvas-wrap").locator(".local-icon, img")).toHaveCount(0);
  expect(unitIcons).toEqual([]);

  await page.goto(`/matches/${showcaseId}/map?from=750&to=1010`);
  const coach = page.getByRole("button", { name: /^Review window / }).first();
  await coach.click();
  await expect(coach).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".map-coach-selection")).toContainText("Review interval");
});

test("Economy shows first orders, age offsets, differences and explicit missing data", async ({ page }) => {
  await page.goto(`/matches/${showcaseId}/economy`);
  const table = page.getByRole("table", { name: timings });
  await expect(table).toBeVisible();
  await expect(page.getByText(/Technology availability by civilization and required ages/)).toBeVisible();
  await expect(table.getByRole("columnheader").last()).toContainText("Order timing difference");
  const row = table.getByRole("row", { name: /Double-Bit Axe/ });
  await expect(row).toHaveCount(1);
  await expect(row.getByRole("cell").nth(0)).toHaveText(/10:15.*\+00:40 after reaching Feudal Age/);
  await expect(row.getByRole("cell").nth(1)).toHaveText(/11:00.*\+00:57 after reaching Feudal Age/);
  await expect(row).toContainText("−00:45");
  await expect(row).toContainText("−00:17");
  await expect(row).toContainText("You ordered first");
  await expect(row.getByRole("cell").last().locator('[data-evidence="reconstructed"]')).toHaveCount(2);
  await expect(table.getByRole("row", { name: /Horse Collar/ })).toContainText("No order recorded");
  await expect(page.getByRole("heading", { name: "Other technology orders" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Other technology orders" }).getByRole("row", { name: /Fletching/ })).toBeVisible();
  await page.goto(`/matches/${ids.noMilitary}/economy`);
  await expect(page.getByText("No economic technology orders recorded.")).toBeVisible();
  await page.goto(`/matches/${ids.awaiting}/economy`);
  await expect(page.getByText("Economic technology timings require a complete and verified order history.")).toHaveCount(2);
});

test("Macro keeps its route, shows CPM and villager order comparison before findings", async ({ page }) => {
  const base = `/matches/${coachIds.investReady}`;
  await page.goto(`${base}/economy`);
  await page.getByRole("navigation", { name: "Match sections" }).getByRole("link", { name: "Macro", exact: true }).click();
  await expect(page).toHaveURL(`${base}/performance`);
  await expect(page).toHaveTitle(/Macro/);
  const macro = page.locator(".macro-page");
  await expect(macro.locator(":scope > h1, :scope > section > .panel-head h2, :scope > details > summary")).toHaveText([
    "Macro", "Idle TC", "Town Center detail", "Villager orders", "Commands per minute", "Where to improve", "Command totals by action",
  ]);
  const commands = macro.getByRole("heading", { name: "Commands per minute" });
  await expect(commands).toBeVisible();
  await expect(macro.locator(".metric-chart").nth(1)).toBeVisible();
  await expect(macro.getByRole("table", { name: "Cumulative villager orders" })).toBeHidden();
  await expect(macro.getByRole("button", { name: "Total orders" })).toBeVisible();
  await expect(macro.getByRole("button", { name: "Per building scenario" })).toBeVisible();
  const tableSummary = macro.locator("details summary").filter({ hasText: /Cumulative villager orders/ });
  await tableSummary.focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Shift+Tab");
  await expect(tableSummary).toHaveCSS("outline-style", "solid");
  await tableSummary.press("Enter");
  await expect(macro.getByRole("table", { name: "Cumulative villager orders" })).toBeVisible();
  const townCenters = macro.getByRole("table", { name: "Town Center detail" });
  await expect(townCenters.getByRole("columnheader", { name: "Town Centers with villager orders (whole game)" })).toBeVisible();
  await expect(townCenters.getByRole("columnheader", { name: "Town Centers identified (from orders)" })).toBeVisible();
  await expect(townCenters.locator("tbody tr").first().getByRole("cell").nth(3)).toContainText("1");
  await expect(townCenters.locator("tbody")
    .getByText("Town Centers with villager orders (whole game)", { exact: true })).toHaveCount(2);
  await expect(macro.getByRole("table", { name: "Command totals by action" })).toBeHidden();
  const actionSummary = macro.locator("details summary").filter({ hasText: /^Command totals by action$/ });
  await actionSummary.click();
  await expect(macro.getByRole("table", { name: "Command totals by action" })).toBeVisible();
  await macro.getByRole("link", { name: "Idle TC sensitivity" }).click();
  const sensitivity = page.locator("#idle-sensitivity");
  await sensitivity.locator("summary").first().click();
  const sensitivityTable = sensitivity.getByRole("table", { name: "Idle TC sensitivity" });
  await expect(sensitivityTable.getByRole("columnheader", { name: "Town Center construction orders" })).toBeVisible();
  await expect(sensitivityTable.getByRole("columnheader", { name: "Town Centers identified (from orders)" })).toBeVisible();
  await expect(sensitivityTable.locator("tbody tr").first().getByRole("cell").nth(3)).toContainText("1");
  await expect(sensitivityTable.locator("tbody").getByText("Town Centers with villager orders (whole game)", { exact: true })).toHaveCount(2);
});

test("Idle TC v3 shows missing per-age Town Centers in Macro and Data & Methodology", async ({ page }) => {
  await page.goto(`/matches/${ids.staleIdle}/performance`);
  const townCenters = page.getByRole("table", { name: "Town Center detail" });
  await expect(townCenters.locator("tbody tr").first().getByRole("cell").nth(3)).toContainText("—");
  await expect(page.getByText("This estimate uses an earlier Idle TC algorithm.")).toBeVisible();

  await page.getByRole("link", { name: "Idle TC sensitivity" }).click();
  await page.locator("#idle-sensitivity summary").filter({ hasText: /^Idle TC sensitivity$/ }).click();
  const sensitivity = page.getByRole("table", { name: "Idle TC sensitivity" });
  await expect(sensitivity.locator("tbody tr").first().getByRole("cell").nth(3)).toContainText("—");
});

const assertFits = (page: Page, width: number) =>
  expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);

for (const [width, height] of [[1280, 720], [1920, 1080], [2560, 1440]]) {
  test(`Visual 3 fits at ${width}×${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto(mapRoute);
    const canvas = page.locator("canvas.match-map-canvas");
    await expect(canvas).toBeVisible();
    await canvas.press("+");
    await canvas.press("+");
    await expect(canvas).toHaveAttribute("data-detail-level", "detail");
    await assertFits(page, width);
    await page.goto(`/matches/${showcaseId}/economy`);
    await expect(page.getByRole("table", { name: timings })).toBeVisible();
    await assertFits(page, width);
    await page.goto(`/matches/${showcaseId}/performance`);
    await expect(page.getByRole("heading", { name: "Macro", exact: true })).toBeVisible();
    await expect(page.locator(".macro-page .metric-chart").first()).toBeVisible();
    await assertFits(page, width);
  });
}
