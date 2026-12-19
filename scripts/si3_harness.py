"""SI-3. Banco construido local. Uso: python -X utf8 scripts/si3_harness.py."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True  # una ejecución de solo lectura no debe crear __pycache__
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rtslab.analysis import review, review_rules, strategy, strategy_rules
from rtslab.validation import si3_annotations as annotations
from rtslab.validation import si3_metrics as metrics
from tests.test_strategy import building, tech, unit
from tests.test_strategy_coherence import ARCHERS, BOOM, LAST, scenario

BANK = ROOT / "validation" / "si3"
TITLE = "SINTÉTICO — CASOS CONSTRUIDOS, NO EVIDENCIA DE PRECISIÓN COMPETITIVA"
TOPIC = sorted(k for k in review_rules.CHECK_VERDICTS if k.startswith("finding.coherence_"))


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def build(case, limit_ms=None):
    rows = []
    for item in case["orders"]:
        if isinstance(item, str):
            rows.extend({"ARCHERS": ARCHERS, "BOOM": BOOM, "LAST": [LAST]}[item])
        else:
            rows.append({"building": building, "unit": unit, "tech": tech}[item[0]](*item[1:]))
    return scenario([r for r in rows if limit_ms is None or r["t_ms"] <= limit_ms])


def package_for(case, facts, level, versions):
    # T lo fija el banco al construir el caso: ninguna orden posterior puede moverlo ni ampliar el paquete.
    own = facts["strategy"]["participants"][0]
    return annotations.blind_package(
        facts["orders"], facts["me"], case_id=case["case_id"], player=case["player"], level=level,
        catalog="synthetic-3", civ=own["civ"], map=facts["map_name"], t_ms=case["cutoffs_ms"][level],
        **versions)


def prefix_stable(case, level, detail):
    """¿La hipótesis de S1 es la misma con solo las órdenes disponibles en T?"""
    prefix = build(case, case["cutoffs_ms"][level])["strategy"]["participants"][0][level]
    return all(prefix[k] == detail[k] for k in ("status", "labels", "window", "evidence"))


def majority(units):
    labels = {}
    for level in annotations.LEVELS:
        counts = Counter(x for u in units if u["level"] == level for x in metrics.outcome(u)[0])
        labels[level] = min(counts, key=lambda x: (-counts[x], x)) if counts else None
    return labels


def evaluate(directory, bank, taxonomy, versions, baseline=None):
    def optional(name):
        path = directory / (name + ".json")
        return read(path) if path.is_file() else []

    votes = optional("annotations")
    decisions = optional("adjudications")
    ratings = optional("coach")
    cases = bank["cases"]
    keys = {(c["case_id"], c["player"]) for c in cases}
    if any((r["case_id"], r["player"]) not in keys for r in votes + decisions + ratings):
        raise ValueError("foreign annotation")
    agreement, resolved = annotations.resolve(votes, decisions, taxonomy, versions)
    units, findings = [], []
    for case in cases:
        facts = build(case)
        coach = review.review(facts)
        predicted = sorted({f["id"] for f in coach["findings"] if f["theme"] == "coherence"})
        if not set(predicted) <= set(TOPIC) or case["reference_source"] != "constructed":
            raise ValueError("invalid constructed case")
        identity = dict(case_id=case["case_id"], player=case["player"])
        findings.append(dict(**identity, expected=case["expected"], predicted=predicted,
                             reference_source="constructed"))
        for level in annotations.LEVELS:
            package_for(case, facts, level, versions)
            detail = facts["strategy"]["participants"][0][level]
            if not prefix_stable(case, level, detail):
                raise ValueError("cutoff drift")
            prediction = dict(status=detail["status"], labels=sorted({x["id"] for x in detail["labels"]}),
                              limits=facts["strategy"]["limits"], evidence="estimated")
            key = (case["case_id"], case["player"], level)
            if votes:
                if key not in resolved:
                    raise ValueError("unresolved independent reference")
                ref = resolved[key]
            else:
                labels = annotations.validate_reference(case["references"][level], taxonomy[level],
                                                        case["reference_source"])
                ref = dict(reference=labels, reference_source="constructed")
            units.append(dict(**identity, level=level, tags=case["tags"], prediction=prediction, **ref))

    available = {(f["case_id"], f["player"], x) for f in findings for x in f["predicted"]}
    if any((r["case_id"], r["player"], r["finding_id"]) not in available for r in ratings):
        raise ValueError("unknown finding")
    labels = [x for group in taxonomy.values() for x in group]
    if baseline is None:
        baseline = majority(units)

    def simulate(mapping):
        simulated = []
        for u in units:
            label = mapping.get(u["level"])
            pred = dict(status="classified", labels=[label]) if label else dict(status="abstain", labels=[])
            simulated.append(dict(u, prediction=pred))
        scores = metrics.strategy_scores(simulated, labels)
        return {k: scores[k] for k in ("coverage", "selective_precision", "penalized_accuracy", "warnings")}

    return dict(agreement=agreement, units=units, strategy=metrics.strategy_scores(units, labels),
                majority_labels=baseline, baselines=dict(always_abstain=simulate({}), majority=simulate(baseline)),
                coach=dict(theme="coherence", cases=findings, multiple=metrics.finding_scores(findings, TOPIC),
                           ratings=annotations.coach_ratings(ratings, versions)))


def run(root=BANK, final=False) -> dict:
    tax = read(root / "taxonomy.json")
    if encode(tax["labels"]) != encode(strategy_rules.TAXONOMY):
        raise ValueError("taxonomy drift")
    banks = {"development": read(root / "development/cases.json")}
    if final and (root / "reserved/cases.json").is_file():
        banks["reserved"] = read(root / "reserved/cases.json")
    versions = dict(bench_version=banks["development"]["bench_version"],
                    taxonomy_version=tax["taxonomy_version"])
    for split, bank in banks.items():
        if any(bank[k] != v for k, v in versions.items()) or any(c["split"] != split for c in bank["cases"]):
            raise ValueError("bank mismatch")
    annotations.check_split([c for b in banks.values() for c in b["cases"]])
    splits = {}
    for split, bank in banks.items():
        splits[split] = evaluate(root / split, bank, tax["labels"], versions,
                                 splits.get("development", {}).get("majority_labels"))
    return dict(title=TITLE, schema_version=1, **versions, strategy_algorithm_version=strategy.ALGORITHM_VERSION,
                strategy_rules_version=strategy_rules.RULES_VERSION,
                review_algorithm_version=review.REVIEW_ALGORITHM_VERSION,
                review_rules_version=review_rules.REVIEW_RULES_VERSION,
                thresholds_sha256=dict(strategy=digest(strategy_rules.DEFAULT_THRESHOLDS),
                                       review=digest(review_rules.DEFAULT_THRESHOLDS)),
                independence="not_guaranteed", final_evaluation=final, evidence="reconstructed",
                limits=["synthetic_only", "orders_not_execution", "not_population_intervals"],
                agreement_note="El acuerdo previo entre revisores es un techo realista de la precisión.",
                splits=splits)


def display(stat):
    if stat["value"] is None:
        n = f", n={stat['n']}" if "n" in stat else ""
        return f"— ({stat['not_computable']}{n})"
    value = f"{stat['value']:.3f}"
    if "interval" in stat:
        a, b = stat["interval"]
        mark = "*" if stat["small_sample"] else ""
        return f"{stat['k']}/{stat['n']}{mark} · {value} [{a:.3f}, {b:.3f}]"
    return value + (f" (n={stat['n']})" if "n" in stat else "")


def table(lines, header, rows):
    lines.extend(["", "| " + " | ".join(header) + " |", "|" + "---|"*len(header)])
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    lines.append("")


def markdown(report):
    lines = ["# " + TITLE, "", report["agreement_note"], "",
             "Órdenes sintéticas. Las hipótesis del motor son estimadas. Las métricas son reconstruidas.",
             "Wilson 95 % entre corchetes. * indica n < 30. Independencia sin garantizar.",
             "Los intervalos ilustran el cálculo y carecen de interpretación poblacional.", "",
             "## Versiones y ejecución", ""]
    for key, value in sorted(report.items()):
        if key not in ("splits", "title", "agreement_note"):
            lines.append(f"- `{key}` = `{encode(value)}`")
    for split, result in report["splits"].items():
        a = result["agreement"]
        lines.extend(["", "## " + split, "", "### Acuerdo previo", "",
                      f"Kappa {display(a['kappa'])} · Alfa {display(a['alpha'])}",
                      f"Desacuerdos `{encode(a['disagreements'])}` · no_decision `{encode(a['no_decision'])}`",
                      "", "### Estrategia"])
        s = result["strategy"]
        table(lines, ["Predictor", "Cobertura", "Precisión selectiva", "Exactitud penalizada", "Aviso"],
              [[name, display(v["coverage"]), display(v["selective_precision"]),
                display(v["penalized_accuracy"]), "Cobertura < 0,5" if v["warnings"] else "—"]
               for name, v in {"S1": s, **result["baselines"]}.items()])
        lines.extend([f"Mayoría por nivel en desarrollo `{encode(result['majority_labels'])}`",
                      "", f"Abstención {display(s['abstention'])} · motivos `{encode(s['reasons'])}`",
                      "", f"Límites concurrentes `{encode(s['limits'])}`"])
        table(lines, ["Referencia", "Acierto exacto o abstención correcta"],
              [[k, display(v)] for k, v in dict(simple=s["simple"], mixed=s["mixed"],
                                                 **s["correct_abstention"]).items()])
        lines.extend(["Jaccard medio en mixtas " + display(s["jaccard"]), "",
                      "### Desacuerdos motor y referencia"])
        lines.extend(["", "Las etiquetas candidatas de ambiguous cuentan como abstención.",
                      "Fuentes de referencia " + encode(Counter(u["reference_source"] for u in result["units"]))])
        table(lines, ["Caso", "Nivel", "Referencia", "Etiquetas S1", "Estado"],
              [[u["case_id"], u["level"], encode(u["reference"]), encode(u["prediction"]["labels"]),
                u["prediction"]["status"]] for u in result["units"]
               for truth, prediction in [metrics.outcome(u)] if truth != prediction])
        table(lines, ["Etiqueta", "Soporte", "Precisión", "Recall", "F1"],
              [[k, str(v.get("support", "—")), display(v["precision"]), display(v["recall"]), display(v["f1"])]
               for k, v in dict(**s["per_label"], micro=s["micro"], macro=s["macro"]).items()])
        lines.extend(["### Matriz de confusión", "",
                      "Celdas con frecuencia positiva. Las demás valen cero, incluida la fila ABSTAIN.",
                      "El JSON incluye ambos ejes completos con ABSTAIN, no_decision y out_of_taxonomy."])
        table(lines, ["Referencia", "Respuesta", "n"],
              [[r, c, str(n)] for r, row in s["confusion"].items() for c, n in row.items() if n])
        coach = result["coach"]
        m = coach["multiple"]
        lines.extend(["### Coach · coherence", "", f"{m['n_cases']} casos · precisión {display(m['precision'])}"
                      f" · recall {display(m['recall'])}", ""])
        table(lines, ["Caso", "Esperados", "Emitidos"],
              [[f["case_id"], *[", ".join(x.removeprefix("finding.coherence_") for x in f[k]) or "∅"
                                for k in ("expected", "predicted")]] for f in coach["cases"]])
        ratings = coach["ratings"]
        table(lines, ["Exactitud humana", "Votos"], [[k, display(v)] for k, v in ratings["accuracy"].items()])
        lines.append(f"Sin recomendación en {ratings['no_recommendation']} votos.")
        table(lines, ["Utilidad", "1", "2", "3", "4", "No evaluable"],
              [[d, *map(display, v["distribution"].values()), str(v["not_assessable"])]
               for d, v in ratings["utility"].items()])
    return "\n".join(lines).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--final-evaluation", action="store_true")
    args = parser.parse_args()
    report = run(final=args.final_evaluation)
    outputs = {"si3_synthetic_report.json": encode(report)+"\n", "si3_synthetic_report.md": markdown(report)}
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, body in outputs.items():
            (args.out / name).write_bytes(body.encode())
    else:
        sys.stdout.buffer.write("".join(outputs.values()).encode())


if __name__ == "__main__":
    main()
