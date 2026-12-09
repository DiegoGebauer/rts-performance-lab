import assert from "node:assert/strict";
import { test } from "node:test";
import { presentMetric, type MetricData } from "./evidence.ts";

test("un valor sin evidencia se oculta en ejecución y el tipo exige evidencia", () => {
  // @ts-expect-error evidence es obligatorio en el contrato.
  const result = presentMetric({ value: 42, unit: "s", note: null });
  assert.equal(result.text, "no disponible");
  assert.equal(result.available, false);
});

test("null conserva el motivo y usa el borde tenue sin mostrar 0", () => {
  assert.deepEqual(
    presentMetric({ value: null, evidence: "unknown", note: "Sin rating", unit: null }),
    {
      text: "no disponible", label: "no disponible", border: "muted",
      accessibleLabel: "Dato no disponible", note: "Sin rating", available: false,
    },
  );
  assert.equal(presentMetric({ value: null, evidence: "observed", note: null, unit: null }).text, "no disponible");
});

test("texto, trazo y etiqueta accesible reflejan la evidencia junto con valor y unidad", () => {
  const cases = [
    ["observed", "observado", "solid"],
    ["reconstructed", "reconstruido", "dotted"],
    ["estimated", "estimado", "dashed"],
  ] as const;
  for (const [evidence, label, border] of cases) {
    const metric: MetricData = { value: 0, unit: "TC-s", note: null, evidence };
    const result = presentMetric(metric);
    assert.equal(result.text, "0 TC-s");
    assert.equal(result.label, label);
    assert.equal(result.border, border);
    assert.equal(result.accessibleLabel, `Evidencia: ${label}`);
  }
});

test("los segundos usan m:ss o h:mm:ss y TC-s conserva su formato", () => {
  const metric: MetricData = { value: 1069.203, evidence: "observed", note: null, unit: "s" };
  assert.equal(presentMetric(metric).text, "17:49");
  assert.equal(presentMetric({ ...metric, value: 5 }).text, "0:05");
  assert.equal(presentMetric({ ...metric, value: 3661.9 }).text, "1:01:01");
  assert.equal(presentMetric({ ...metric, value: 31.5, unit: "TC-s" }).text, "31,5 TC-s");
});

test("un texto vacío o de evidencia desconocida no se presenta como dato", () => {
  assert.equal(presentMetric({ value: " ", evidence: "observed", note: null, unit: null }).available, false);
  assert.equal(presentMetric({ value: 99, evidence: "unknown", note: null, unit: null }).available, false);
});
