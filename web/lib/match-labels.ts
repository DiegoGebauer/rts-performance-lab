import type { components } from "./api-types";

export const ages = {
  "Dark Age": "Edad Oscura",
  "Feudal Age": "Edad Feudal",
  "Castle Age": "Edad de los Castillos",
  "Imperial Age": "Edad Imperial",
} satisfies Record<components["schemas"]["AgeUp"]["age"], string>;

const modeLabels = new Map([
  ["ranked_1v1", "1v1 clasificatoria"],
  ["ranked_team", "Equipos clasificatoria"],
]);

export function modeLabel(value: components["schemas"]["Metric"]["value"]) {
  return typeof value === "string" ? modeLabels.get(value) ?? value : value;
}
