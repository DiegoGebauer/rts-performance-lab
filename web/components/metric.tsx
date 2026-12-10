import { presentMetric, type MetricData } from "../lib/evidence";

export type Evidence = MetricData["evidence"];

export function EvidenceMark({ evidence }: { evidence: Evidence }) {
  const { label } = presentMetric({ value: evidence === "unknown" ? null : 1, evidence, note: null, unit: null });
  return <span className="evidence-mark" data-evidence={evidence} title={label}>
    {evidence === "unknown" || evidence === "estimated" ? label : <span className="sr-only">{label}</span>}
  </span>;
}

export function Metric({ data, fallback = "El análisis no incluye este dato.", showMissingReason = true }: {
  data?: MetricData; fallback?: string; showMissingReason?: boolean;
}) {
  const view = presentMetric(data ?? { value: null, evidence: "unknown", unit: null, note: fallback });
  const evidence = view.available ? data!.evidence : "unknown";
  const title = [view.accessibleLabel, data?.unit, view.note || (!view.available && fallback)].filter(Boolean).join(" · ");
  return <span className="metric" data-evidence={evidence} title={title}>
    <strong>{view.available ? view.text : "—"}</strong>
    {evidence === "estimated" && <small>estimado</small>}
    {!view.available && showMissingReason && <small>{view.note || fallback}</small>}
  </span>;
}

export function Method({ children }: { children: React.ReactNode }) {
  return <details className="method"><summary>Cómo se calculó</summary>{children}</details>;
}

export function Empty({ reason }: { reason: string }) {
  return <p className="empty">Sin datos: {reason}</p>;
}
