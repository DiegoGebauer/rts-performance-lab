import { presentMetric, type MetricData } from "../lib/evidence";
import { Badge } from "./ui";

export function Metric({ data, unit }: { data: MetricData; unit?: string }) {
  const view = presentMetric(data, unit);
  return (
    <span className="metric" data-evidence={view.border}>
      {view.available && <span className="metric-value">{view.text}</span>}
      <Badge data-trace={view.border}>
        <span className="sr-only">{view.accessibleLabel}</span>
        <span aria-hidden="true">{view.label}</span>
      </Badge>
      {view.note && <span className="metric-note">{view.note}</span>}
    </span>
  );
}
