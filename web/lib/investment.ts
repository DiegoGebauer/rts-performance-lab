import type { components } from "./api-types.ts";

type Schemas = components["schemas"];
export type Investment = Schemas["Investment"];
export type InvestmentParticipant = Schemas["InvestmentParticipant"];
export type InvestmentPoint = Schemas["InvestmentPoint"];
export type InvestmentView = Schemas["InvestmentView"];
export type Resources = Schemas["Resources"];

export const resources = [
  ["food", "Food"], ["wood", "Wood"], ["gold", "Gold"], ["stone", "Stone"],
] as const;
export const categories = [
  ["economic_unit", "Economic units"], ["military_unit", "Military units"],
  ["support_unit", "Support units"], ["unclassified_unit", "Unclassified units"],
  ["building", "Buildings"], ["technology", "Technologies"], ["age_up", "Age-ups"],
] as const;
export const ages = [
  ["Dark Age", "Dark Age"], ["Feudal Age", "Feudal Age"], ["Castle Age", "Castle Age"],
  ["Imperial Age", "Imperial Age"], ["undetermined", "Undetermined"],
] as const;

export type Resource = typeof resources[number][0];
type Category = typeof categories[number][0];

const number = new Intl.NumberFormat("es-CL");
const percent = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 1 });

export const investmentNumber = (value: number) => number.format(value);

export function defaultParticipant(players: readonly { number: number }[], me: number | null) {
  return players.find((player) => player.number === me)?.number ?? players[0]?.number;
}

const catalogMessages = {
  not_imported: "Importa el catálogo de esta build para valorar las órdenes.",
  unsupported_build: "Esta build carece de un catálogo compatible.",
  invalid: "El catálogo está dañado. Vuelve a importarlo.",
  no_build: "El análisis no pudo identificar la build de la grabación.",
};
const unavailableMessages = {
  incomplete: "La grabación está incompleta.",
  header_unvalidated: "La cabecera de la grabación está sin validar.",
  no_orders: "Vuelve a subir la partida para calcularla con la versión actual.",
};

export function investmentMessage({ status, reason }: Pick<Investment, "status" | "reason">) {
  if (status === "ready") return null;
  const messages: Partial<Record<NonNullable<Investment["reason"]>, string>> =
    status === "no_catalog" ? catalogMessages : unavailableMessages;
  return (reason && messages[reason]) ?? (status === "no_catalog"
    ? "Falta un catálogo válido para valorar las órdenes."
    : "La inversión nominal no está disponible.");
}

export function coveragePercent(ratio: number | null) {
  return ratio === null ? null : `${percent.format(100 * ratio)}\u00a0%`;
}

export function resourceValue(value: number | undefined, partial: boolean) {
  return value === undefined || (partial && value === 0) ? null : value;
}

export function ageRows(view: InvestmentView, category?: Category) {
  return ages.flatMap(([key, label]) => {
    const values = category ? view.by_age_category[key]?.[category] : view.by_age[key];
    return key !== "undetermined" || resources.some(([resource]) => (values?.[resource] ?? 0) > 0)
      ? [{ label, values }] : [];
  });
}

export function methodTotals(views: Schemas["InvestmentViews"]) {
  return { raw: views.raw_orders.total, sensitivity: views.amount_per_building.total };
}
