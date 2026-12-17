import { expect, test, type Page } from "@playwright/test";
import { denseId, showcaseId } from "./showcase-fixtures.mjs";

const path = `/matches/${showcaseId}`;
const moments = (page: Page) => page.getByRole("region", { name: "Match timeline" });
const groupMarks = (page: Page) => moments(page).locator('.review-mark[data-kind="group"]');
const widths = [[390, 844], [1280, 720], [1536, 864], [1920, 1080], [2560, 1440]] as const;

test("event tooltip, grouping, keyboard zoom, pointer zoom and Fit", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(path);
  const tape = moments(page).locator(".review-timeline-scroll");
  await expect.poll(() => tape.evaluate((node) => node.scrollWidth === node.clientWidth)).toBe(true);
  await page.evaluate(() => document.fonts.ready);
  const arrival = moments(page).getByRole("button", { name: /^09:35 · You · Observed arrival/ });
  await arrival.hover();
  await expect(page.getByRole("tooltip")).toContainText(/You.*Observed arrival.*Feudal Age.*Observed/i);
  await page.mouse.move(0, 0);
  await arrival.focus();
  await expect(page.getByRole("tooltip")).toContainText(/Feudal Age/);
  const groupsAtFit = await groupMarks(page).count();
  expect(groupsAtFit).toBeGreaterThan(0);
  const group = groupMarks(page).first();
  await group.focus();
  await page.keyboard.press("Enter");
  const list = moments(page).getByRole("group", { name: "Grouped events" });
  await expect(list.getByRole("button", { name: /Quantity.*Observed/i }).first()).toBeVisible();
  await list.getByRole("button", { name: "Close events" }).click();

  await arrival.focus();
  await page.keyboard.press("+");
  await expect(moments(page).locator(".review-zoom-level")).toHaveText("2× zoom");
  await page.keyboard.press("-");
  await expect(moments(page).getByRole("button", { name: "Fit" })).toHaveAttribute("aria-pressed", "true");
  await tape.hover();
  await page.keyboard.down("Control");
  try { await page.mouse.wheel(0, -120); } finally { await page.keyboard.up("Control"); }
  await expect(moments(page).locator(".review-zoom-level")).toHaveText("2× zoom");
  const normalScroll = await tape.evaluate((node) => node.scrollLeft);
  await page.mouse.wheel(0, 120);
  await expect.poll(() => tape.evaluate((node) => node.scrollLeft)).toBe(normalScroll);
  for (let index = 0; index < 3; index++) await moments(page).getByRole("button", { name: "Zoom in" }).click();
  expect(await groupMarks(page).count()).toBeLessThan(groupsAtFit);
  await moments(page).getByRole("button", { name: "Fit" }).click();
  await expect(groupMarks(page)).toHaveCount(groupsAtFit);
  await moments(page).getByRole("button", { name: "Zoom in" }).click();
  await page.keyboard.press("0");
  await expect(moments(page).locator(".review-zoom-level")).toHaveText("1× zoom");
});

test("timeline layers, Coach selection, and map time work in both directions", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(path);
  const timeline = moments(page);
  for (const [button, layer] of [["Ages", "ages"], ["Military", "military"], ["Technologies", "technologies"]]) {
    const toggle = timeline.getByRole("button", { name: button, exact: true });
    const rows = timeline.locator(`[data-layer="${layer}"]`);
    await expect(rows.first()).toBeVisible();
    await toggle.click();
    await expect(rows).toHaveCount(0);
    await toggle.click();
    await expect(rows.first()).toBeVisible();
  }

  const marker = timeline.getByRole("button", { name: /^Review window 1 / });
  const card = page.locator(".review-findings > li").filter({ has: page.getByRole("button", { name: "Show 12:30–16:50", exact: true }) }).first();
  const window = card.getByRole("button", { name: "Show 12:30–16:50", exact: true });
  const title = card.locator(".finding-title");
  await marker.click();
  await expect(card).toHaveAttribute("data-selected", "true");
  await expect(window).toHaveAttribute("aria-pressed", "true");
  await expect(timeline.getByRole("status")).toHaveText("Review interval 12:30–16:50");
  await expect(timeline.locator(".review-window")).toHaveCSS("border-top-style", "dashed");

  const cursor = timeline.locator(".review-map-cursor");
  await expect(cursor).toHaveAttribute("data-time", "750");
  await timeline.getByRole("button", { name: /^Review window 2 / }).click();
  await expect(marker).toHaveAttribute("aria-pressed", "false");
  await timeline.getByRole("button", { name: "Zoom in" }).click();
  await title.click();
  await expect(marker).toHaveAttribute("aria-pressed", "true");
  expect(await timeline.locator(".review-timeline-scroll").evaluate((node) => node.scrollLeft)).toBeGreaterThan(0);
  await window.click();
  await expect(timeline).toBeFocused();
  await expect(marker).toHaveAttribute("aria-pressed", "true");
  await expect(cursor).toHaveAttribute("data-time", "750");

  await timeline.getByRole("button", { name: "Fit" }).click();
  const arrival = timeline.getByRole("button", { name: /^09:35 · You · Observed arrival/ });
  await arrival.click();
  await expect(arrival).toHaveAttribute("aria-pressed", "true");
  await expect(cursor).toHaveAttribute("data-time", "575");
  await page.getByRole("link", { name: "Tactical Map", exact: true }).click();
  const slider = page.getByRole("slider", { name: "Match time" });
  await expect(slider).toHaveValue("575000");
  await slider.press("ArrowRight");
  await expect(slider).toHaveValue("576000");
  await page.getByRole("link", { name: "Back to review" }).click();
  await expect(cursor).toHaveAttribute("data-time", "576");
  await page.getByRole("link", { name: "Tactical Map", exact: true }).click();
  await expect(slider).toHaveValue("576000");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect.poll(async () => Number(await slider.inputValue())).toBeGreaterThan(576000);
  await page.getByRole("link", { name: "Back to review" }).click();
  await expect.poll(async () => Number(await cursor.getAttribute("data-time"))).toBeGreaterThan(576);
});

for (const width of [1280, 1920]) {
  test(`dense orders keep unit identity and never overlap at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.request.put("http://localhost:8100/__test/icons?enabled=1", { headers: { Origin: "http://localhost:3000" } });
    await page.goto(`/matches/${denseId}`);
    const plots = moments(page).locator(':is([data-layer="military"], [data-layer="technologies"]) .review-track-plot');
    const marks = plots.locator(".review-mark");
    await expect(marks.first().locator("img")).toBeVisible();
    const overlaps = await plots.evaluateAll((rows) => rows.flatMap((row) => {
      const boxes = [...row.querySelectorAll(".review-mark")].map((node) => node.getBoundingClientRect())
        .sort((a, b) => a.left - b.left);
      return boxes.slice(1).filter((box, index) => box.left < boxes[index].right - .5);
    }).length);
    expect(overlaps).toBe(0);
    expect(await marks.evaluateAll((nodes) => nodes.filter((node) => !node.querySelector("img")).length)).toBe(0);
    await expect(plots.locator('.review-mark[data-kind="group"]').first()).toContainText(/×\d+/);
    expect(await plots.locator(".review-order-tick").count()).toBeGreaterThan(await marks.count());
    const tape = moments(page).locator(".review-timeline-scroll");
    expect(await tape.evaluate((node) => node.scrollWidth - node.clientWidth)).toBe(0);
    await page.request.put("http://localhost:8100/__test/icons?enabled=0", { headers: { Origin: "http://localhost:3000" } });
  });
}

test("Execution keeps its route and Compact survives reload without hiding timeline rows", async ({ page }) => {
  await page.goto(path);
  const density = page.getByLabel("Interface density");
  const row = moments(page).locator('[data-layer="military"]').first();
  const before = (await row.boundingBox())!.height;
  await density.selectOption("compact");
  await expect(page.locator("html")).toHaveAttribute("data-density", "compact");
  await expect(page.locator("body")).toHaveCSS("font-size", "13px");
  expect((await row.boundingBox())!.height).toBeLessThan(before);
  await page.reload();
  await expect(density).toHaveValue("compact");
  await expect(row).toBeVisible();
  await page.getByRole("navigation", { name: "Match sections" }).getByRole("link", { name: "Execution" }).click();
  await expect(page).toHaveURL(`${path}/performance`);
  await expect(page.getByRole("heading", { name: "Execution", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Player Performance" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-density", "compact");
});

for (const [width, height] of widths) {
  test(`content fits at ${width} CSS px, with visible text at least 12 px`, async ({ page }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height });
    for (const route of [path, `${path}/map`, `${path}/economy`, `${path}/military`, `${path}/strategy`, `${path}/performance`,
      "/performance", "/historial", "/", "/ajustes", `${path}/data`]) {
      await page.goto(route);
      if (route === path) {
        await expect(moments(page)).toBeVisible();
        if (width >= 1536) {
          const improvement = page.getByRole("button", { name: "Show 12:30–16:50" }).first();
          expect((await improvement.boundingBox())!.y).toBeLessThan(height - 30);
          const target = width >= 1920 ? moments(page).locator('[data-player="Opponent"] .review-track-heading') : moments(page);
          expect((await target.boundingBox())!.y).toBeLessThan(height - 28);
        }
      }
      if (route === `${path}/map`) await expect(page.locator("canvas.match-map-canvas")).toBeVisible();
      if (route === "/performance") await expect(page.getByRole("heading", { name: "What to work on" })).toBeVisible();
      await page.getByLabel("Interface density").selectOption("compact");
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      const undersized = await page.locator("body *").evaluateAll((nodes) => nodes.flatMap((node) => {
        if (node.closest(".sr-only") || !node.getClientRects().length
          || !Array.from(node.childNodes).some((child) => child.nodeType === Node.TEXT_NODE && child.textContent?.trim())) return [];
        return parseFloat(getComputedStyle(node).fontSize) < 12 ? [node.textContent?.trim().slice(0, 60)] : [];
      }));
      expect(undersized, route).toEqual([]);
    }
  });
}
