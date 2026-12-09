import type { components } from "./api-types.ts";

export type MetricData = components["schemas"]["Metric"];

const styles = {
  observed: { label: "observado", border: "solid" },
  reconstructed: { label: "reconstruido", border: "dotted" },
  estimated: { label: "estimado", border: "dashed" },
  unknown: { label: "no disponible", border: "muted" },
} as const;

function formatDuration(value: number) {
  const total = Math.trunc(Math.abs(value));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor(total / 60) % 60;
  const seconds = String(total % 60).padStart(2, "0");
  const clock = hours ? `${hours}:${String(minutes).padStart(2, "0")}:${seconds}` : `${minutes}:${seconds}`;
  return value < 0 && total > 0 ? `-${clock}` : clock;
}

function formatValue(value: NonNullable<MetricData["value"]>, unit: MetricData["unit"]) {
  if (typeof value === "number") {
    if (unit === "s") return formatDuration(value);
    value = new Intl.NumberFormat("es-CL", {
      useGrouping: false,
      maximumFractionDigits: 20,
    }).format(value);
  }
  return [value, unit].filter(Boolean).join(" ");
}

export function presentMetric(metric: MetricData, unit = metric?.unit) {
  const { evidence, value, note } = metric ?? {};
  const available =
    (evidence === "observed" || evidence === "reconstructed" || evidence === "estimated") &&
    ((typeof value === "number" && Number.isFinite(value)) ||
      (typeof value === "string" && value.trim() !== ""));
  const style = available ? styles[evidence] : styles.unknown;
  return {
    ...style,
    text: available ? formatValue(value, unit) : style.label,
    accessibleLabel: available ? `Evidencia: ${style.label}` : "Dato no disponible",
    note: note?.trim() || null,
    available,
  };
}
