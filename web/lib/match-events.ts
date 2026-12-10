import type { components } from "./api-types";
import type { ages } from "./match-labels.ts";

export type Age = keyof typeof ages;
export type EventKind = components["schemas"]["TimelineEvent"]["kind"];
export const ageNames: Record<Age, string> = {
  "Dark Age": "Oscura", "Feudal Age": "Feudal", "Castle Age": "Castillos", "Imperial Age": "Imperial",
};
export const ageKeys = Object.keys(ageNames) as Age[];
export const eventKinds = {
  age: { label: "Avance de edad", color: "#c9a227" },
  build: { label: "Construcción", color: "#8fa3b8" },
  research: { label: "Tecnología", color: "#b58cd9" },
  train: { label: "Producción", color: "#59b88c" },
  market: { label: "Mercado", color: "#d4af37" },
  other: { label: "Otros", color: "#777f8a" },
} satisfies Record<EventKind, { label: string; color: string }>;
export const kindKeys = Object.keys(eventKinds) as EventKind[];

export function clock(seconds: number) {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function secondDifference(a: number, b: number) {
  return Math.round(Math.abs(a - b) * 1000) / 1000;
}

export function secondsText(seconds: number) {
  return seconds.toLocaleString("es-CL", { useGrouping: false, maximumFractionDigits: 3 });
}

export function amountText(total: number, perBuilding: number | null) {
  return perBuilding !== null && total !== perBuilding ? `${total} o ${perBuilding}` : String(total);
}
