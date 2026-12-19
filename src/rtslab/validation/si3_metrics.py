"""Métricas SI-3 sobre conjuntos de etiquetas y categorías nominales."""

from collections import Counter
from math import sqrt
from statistics import mean

ANSWERED = {"classified", "mixed"}
SPECIAL = ("no_decision", "out_of_taxonomy")


def missing(reason):
    return dict(value=None, not_computable=reason)


def wilson(k, n) -> dict:
    if not 0 <= k <= n:
        raise ValueError("invalid counts")
    counts = dict(k=k, n=n, small_sample=n < 30)
    if not n:
        return dict(**counts, **missing("no_units"), interval=None)
    z = 1.96
    p = k / n
    center = (k + z*z/2) / (n + z*z)
    radius = z * sqrt(k*(1-p) + z*z/4) / (n + z*z)
    return dict(**counts, value=p, interval=[0 if not k else center-radius,
                                             1 if k == n else center+radius])


def cohen_kappa(pairs) -> dict:
    complete = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(complete)
    if not n:
        return dict(n=n, **missing("no_pairs"))
    left, right = map(Counter, zip(*complete))
    expected = sum(left[x]*right[x] for x in left)
    if expected == n*n:
        return dict(n=n, **missing("expected_agreement_one"))
    matches = sum(a == b for a, b in complete)
    return dict(n=n, value=(matches*n - expected)/(n*n - expected))


def krippendorff_alpha(rows) -> dict:
    pool = Counter()
    disagreement = 0.0
    for row in rows:
        counts = Counter(x for x in row if x is not None)
        m = counts.total()
        if m >= 2:
            pool.update(counts)
            disagreement += sum(v*(m-v) for v in counts.values())/(m-1)
    n = pool.total()
    expected = sum(v*(n-v) for v in pool.values())
    if not expected:
        return dict(n=n, **missing("expected_agreement_one" if n else "no_pairs"))
    return dict(n=n, value=1 - disagreement*(n-1)/expected)


def average(values):
    valid = [v for v in values if v is not None]
    result = dict(value=mean(valid)) if valid else missing("no_defined_values")
    return dict(n=len(valid), **result)


def scores(tp, predicted, support):
    f1 = (dict(value=2*tp/(predicted+support)) if predicted+support
          else missing("no_units"))
    return dict(support=support, precision=wilson(tp, predicted),
                recall=wilson(tp, support), f1=f1)


def finding_scores(cases, topic_ids) -> dict:
    pairs = [(set(c["expected"]), set(c["predicted"]) & set(topic_ids)) for c in cases]
    if any(a - set(topic_ids) for a, _ in pairs):
        raise ValueError("unexpected theme")
    return dict(n_cases=len(pairs), **scores(sum(len(a & b) for a, b in pairs),
                                            sum(len(b) for _, b in pairs),
                                            sum(len(a) for a, _ in pairs)))


def outcome(unit):
    ref = unit["reference"]
    truth = set(ref) if isinstance(ref, list) else set()
    pred = unit["prediction"]
    answered = pred["status"] in ANSWERED
    labels = set(pred["labels"]) if answered else set()
    if answered and not labels:
        raise ValueError("empty prediction")
    return truth, labels


def category(labels):
    return "+".join(sorted(labels))


def strategy_scores(units, taxonomy) -> dict:
    support, predicted, hits = Counter(), Counter(), Counter()
    reasons, limits = Counter(), Counter()
    missed = {label: Counter() for label in taxonomy}
    cells = Counter()
    axis = {"ABSTAIN", *SPECIAL, *taxonomy}
    simple, mixed, overlaps = [], [], []
    correct_rejections = Counter()
    for u in units:
        a, b = outcome(u)
        if (a | b) - set(taxonomy):
            raise ValueError("unknown label")
        support.update(a)
        predicted.update(b)
        hits.update(a & b)
        row = category(a) if a else u["reference"]
        col = category(b) or "ABSTAIN"
        axis.update([row, col])
        cells[row, col] += 1
        if not b:
            pred = u["prediction"]
            reasons[pred["status"]] += 1
            limits.update(pred.get("limits", []))
            for label in a:
                missed[label][pred["status"]] += 1
            if not a:
                correct_rejections[row] += 1
        if len(a) == 1:
            simple.append(a == b)
        elif a:
            mixed.append(a == b)
            overlaps.append(len(a & b)/len(a | b))

    per_label: dict[str, dict] = {
        x: dict(**scores(hits[x], predicted[x], support[x]), missed_by_abstention=dict(missed[x]))
        for x in taxonomy
    }
    macro = {key: average(v[key]["value"] for v in per_label.values())
             for key in ("precision", "recall", "f1")}
    n = len(units)
    answered = n - reasons.total()
    exact = sum(simple) + sum(mixed)
    return dict(
        coverage=wilson(answered, n), selective_precision=wilson(exact, answered),
        penalized_accuracy=wilson(exact, len(simple)+len(mixed)),
        warnings=["low_coverage"] if 2*answered < n else [],
        abstention=wilson(reasons.total(), n), reasons=dict(reasons), limits=dict(limits),
        simple=wilson(sum(simple), len(simple)), mixed=wilson(sum(mixed), len(mixed)),
        jaccard=average(overlaps),
        correct_abstention={x: wilson(correct_rejections[x], sum(u["reference"] == x for u in units))
                            for x in SPECIAL},
        per_label=per_label, macro=macro,
        micro=scores(hits.total(), predicted.total(), support.total()),
        confusion={r: {c: cells[r, c] for c in sorted(axis)} for r in sorted(axis)})
