import { expect, test, type Locator, type Page } from "@playwright/test";
import snapshots from "./coach-fixtures.json";
import { coachIds } from "./fixtures.mjs";

type Fixture = "investReady" | "investTeam" | "investPartial" | "investNoCatalog" | "investUnavailable";
type Route = "economy" | "military";
const resourceKeys = ["food", "wood", "gold", "stone"] as const;
type Amounts = Record<typeof resourceKeys[number], number>;
const ageNames = ["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"] as const;
const format = new Intl.NumberFormat("es-CL");
const amounts = (values: Amounts) => resourceKeys.map((key) => format.format(values[key]));
const section = (block: Locator, heading: string) =>
  block.locator(".investment-table").filter({ has: block.page().getByRole("heading", { name: heading, exact: true }) });

async function open(page: Page, fixture: Fixture, route: Route = "economy") {
  await page.goto(`/matches/${coachIds[fixture]}/${route}`);
  const block = page.getByRole("region", { name: route === "economy" ? "Nominal Investment" : "Military investment", exact: true });
  await expect(block).toBeVisible();
  return block;
}

async function expectAmounts(row: Locator, values: Amounts) {
  await expect(row.getByRole("cell")).toHaveText(amounts(values));
}

test("Economy displays the principal totals, ages and participant comparison from the API", async ({ page }) => {
  const block = await open(page, "investReady");
  const { identity, players, investment } = snapshots.investReady;
  const me = investment.participants.find((p) => p.player === identity.me)!;
  const other = investment.participants.find((p) => p.player !== identity.me)!;
  const nameOf = (number: number) => players.find((player) => player.number === number)!.name;
  const selector = block.getByRole("group", { name: "Participant", exact: true });
  const strip = block.locator(".investment-amount");
  const byAge = section(block, "Investment by age");
  const compared = section(block, "Participants compared");
  await expect(selector.getByRole("button", { name: nameOf(me.player)! })).toHaveAttribute("aria-pressed", "true");
  await expect(strip).toHaveText(amounts(me.views!.principal.total));
  for (const age of ageNames) {
    await expectAmounts(byAge.getByRole("row").filter({ hasText: age }), me.views!.principal.by_age[age]);
  }
  await expect(compared.getByRole("rowheader")).toHaveText([nameOf(me.player)!, nameOf(other.player)!]);
  for (const entry of [me, other]) {
    await expectAmounts(compared.getByRole("row").filter({ hasText: nameOf(entry.player)! }), entry.views!.principal.total);
  }
  await selector.getByRole("button", { name: nameOf(other.player)! }).click();
  await expect(strip).toHaveText(amounts(other.views!.principal.total));
  await expectAmounts(byAge.getByRole("row").filter({ hasText: "Dark Age" }), other.views!.principal.by_age["Dark Age"]);
});

test("a team game shows every participant and a known zero for the one without orders", async ({ page }) => {
  const block = await open(page, "investTeam");
  const { players, investment } = snapshots.investTeam;
  const selector = block.getByRole("group", { name: "Participant", exact: true });
  await expect(selector.getByRole("button")).toHaveCount(8);
  await expect(selector.getByRole("button").first()).toHaveAttribute("aria-pressed", "true");
  const compared = section(block, "Participants compared");
  await expect(compared.getByRole("rowheader")).toHaveText(players.map((p) => p.name!));
  const last = investment.participants.at(-1)!;
  await expectAmounts(compared.getByRole("row").last(), last.views!.principal.total);
  await selector.getByRole("button").last().click();
  await expect(block.locator(".investment-amount")).toHaveText(amounts(last.views!.principal.total));

  const military = await open(page, "investTeam", "military");
  await military.getByRole("group", { name: "Participant", exact: true }).getByRole("button").last().click();
  await expect(military.getByText("Sin órdenes militares valoradas", { exact: false })).toBeVisible();
});

test("partial coverage stays visible in Economy and Military", async ({ page }) => {
  const { investment, identity } = snapshots.investPartial;
  const ratio = investment.participants.find((p) => p.player === identity.me)!.coverage.ratio!;
  const percentage = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 1 }).format(ratio * 100);
  for (const route of ["economy", "military"] as const) {
    const block = await open(page, "investPartial", route);
    await expect(block.locator(".investment-coverage")).toHaveText(`Parcial: ${percentage} % de las órdenes tienen coste conocido`);
    await expect(section(block, "Investment by age").getByText("Dato no disponible").first()).toBeAttached();
  }
});

test("unavailable and missing catalogs never show resource amounts", async ({ page }) => {
  const { identity, players, investment } = snapshots.investNoCatalog;
  const orderedPlayers = [players.find((p) => p.number === identity.me)!, ...players.filter((p) => p.number !== identity.me)];
  const total = investment.participants.reduce((sum, p) => sum + p.orders.raw, 0);
  for (const route of ["economy", "military"] as const) {
    const missing = await open(page, "investNoCatalog", route);
    await expect(missing.getByText(/Importa el catálogo de esta build/)).toBeVisible();
    const rows = missing.getByRole("list", { name: "Recorded orders" }).getByRole("listitem");
    await expect(rows.locator(".player-key")).toHaveText(orderedPlayers.map((p) => p.name!));
    await expect(rows).toHaveText(orderedPlayers.map((p) => {
      const { raw } = investment.participants.find((entry) => entry.player === p.number)!.orders;
      return `${p.name} · ${format.format(raw)}`;
    }));
    await expect(missing).not.toContainText(format.format(total));
    await expect(missing.getByRole("table")).toHaveCount(0);
    await expect(missing.locator(".investment-amount, .line-chart")).toHaveCount(0);

    const unavailable = await open(page, "investUnavailable", route);
    await expect(unavailable.getByText(/Vuelve a subir la partida para calcularla con la versión actual/)).toBeVisible();
    await expect(unavailable.getByRole("table")).toHaveCount(0);
    await expect(unavailable.locator(".investment-amount, .line-chart")).toHaveCount(0);
  }
});

test("only the Military category feeds the military chart and age table", async ({ page }) => {
  const block = await open(page, "investReady", "military");
  await expect(block.getByText("Coste base de las unidades militares ordenadas. No es el valor del ejército vivo, ni la producción efectiva, ni el daño causado.")).toBeVisible();
  const { investment, identity } = snapshots.investReady;
  const principal = investment.participants.find((p) => p.player === identity.me)!.views!.principal;
  const byAge = section(block, "Investment by age");
  for (const age of ageNames) {
    await expectAmounts(byAge.getByRole("row").filter({ hasText: age }), principal.by_age_category[age].military_unit);
  }
  await expect(block.locator(".metric-chart")).toHaveAttribute("aria-hidden", "true");
  await block.getByText(/All resource values/).click();
  const rows = block.locator(".detail").getByRole("row");
  await expect(rows).toHaveCount(principal.timeline_by_category.military_unit.length + 1);
  await expectAmounts(rows.last(), principal.timeline_by_category.military_unit.at(-1)!);
});

test("the sensitivity scenario appears only inside the collapsed methodology", async ({ page }) => {
  const block = await open(page, "investReady");
  const method = block.locator("details.method").filter({ hasText: "Cómo se calculó" });
  const sensitivity = block.getByRole("heading", { name: "Sensitivity scenario: amount × buildings" });
  await expect(sensitivity).toBeHidden();
  await method.getByText("Cómo se calculó", { exact: true }).click();
  await expect(sensitivity).toBeVisible();
  await expect(method.getByRole("heading", { name: "Sensitivity scenario: amount × buildings" })).toHaveCount(1);
  await expect(sensitivity).toHaveCount(1);
  const { investment, identity } = snapshots.investReady;
  const views = investment.participants.find((p) => p.player === identity.me)!.views!;
  await expectAmounts(method.getByRole("table").nth(0).getByRole("row").last(), views.raw_orders.total);
  await expectAmounts(method.getByRole("table").nth(1).getByRole("row").last(), views.amount_per_building.total);
  await expect(block.locator(".metric-chart .recharts-line")).toHaveCount(2);
});

for (const fixture of ["investReady", "investTeam", "investNoCatalog"] as const) {
  for (const [width, height] of [[390, 844], [1280, 720], [1920, 1080], [3840, 2160]]) {
    test(`${fixture} fits the viewport at ${width}px`, async ({ page }) => {
      test.setTimeout(60_000);
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ reducedMotion: "reduce" });
      for (const route of ["economy", "military"] as const) {
        const block = await open(page, fixture, route);
        const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        await expect.poll(overflow).toBe(0);
        if (width === 1280 || width === 1920 || (width === 390 && route === "economy")) {
          await page.screenshot({ fullPage: true, path: `test-results/screens/i1/${fixture}-${route}-${width}.png` });
        }
        if (fixture !== "investNoCatalog" && route === "economy") {
          await block.getByText("Cómo se calculó", { exact: true }).click();
          await expect.poll(overflow).toBe(0);
        }
      }
    });
  }
}
