"""Validación local de paquetes, anotaciones independientes y adjudicaciones."""

from collections import Counter, defaultdict
from datetime import datetime
from math import isfinite
import re

from .si3_metrics import SPECIAL, category, cohen_kappa, krippendorff_alpha, wilson

LEVELS = ("opening", "transition", "plan")
UNIT = ("case_id", "player", "level")
VERSIONS = ("taxonomy_version", "bench_version")
ACCURACY = ("correct_useful", "correct_trivial", "debatable", "incorrect", "insufficient_evidence")
DIMENSIONS = ("specificity", "timeliness", "applicability", "practice", "strategy", "evidence")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


# Los metadatos del paquete ciego son nombres propios (civilización, mapa, catálogo): sin separadores
# que permitan esconder pares «clave=valor» como un resultado o una etiqueta.
CONTEXT = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,47}")


def check_split(cases):
    seen = {}
    ids = set()
    for case in cases:
        split = case["split"]
        require(split in ("development", "reserved"), "split")
        require(identifier(case["case_id"]) and case["case_id"] not in ids, "invalid or duplicate case")
        ids.add(case["case_id"])
        for field in ("player", "match_id"):
            key = field, case[field]
            require(identifier(key[1]) and seen.setdefault(key, split) == split, "split leakage")


def assert_blind(package):
    require(set(package) == {*UNIT, "t_ms", "orders", "catalog", "civ", "map", *VERSIONS},
            "package fields")
    require(package["level"] in LEVELS and type(package["t_ms"]) is int and package["t_ms"] >= 0,
            "window")
    for field in ("case_id", "player", "catalog", "civ", "map", *VERSIONS):
        require(identifier(package[field]), "metadata")
    for field in ("catalog", "civ", "map"):
        require(CONTEXT.fullmatch(package[field]) is not None, "metadata")
    require(isinstance(package["orders"], list), "orders")
    for order in package["orders"]:
        fields = {"kind", "player", "id", "t_ms"}
        if order.get("kind") == "unit":
            fields.add("amount")
        require(set(order) == fields and order["kind"] in ("unit", "building", "tech"), "order fields")
        require(order["player"] == package["player"], "opponent")
        require(all(type(order[k]) is int and order[k] >= 0 for k in fields - {"kind", "player"}),
                "order values")
        require(order["t_ms"] <= package["t_ms"], "future")


def blind_package(rows, slot, **metadata):
    orders = []
    for row in rows:
        if row["player"] == slot and row["t_ms"] <= metadata["t_ms"]:
            order = {k: row[k] for k in ("kind", "id", "t_ms", "amount") if k in row}
            orders.append(dict(order, player=metadata["player"]))
    package = dict(metadata, orders=sorted(orders, key=lambda o: o["t_ms"]))
    assert_blind(package)
    return package


def validate_reference(labels, allowed, reference_source):
    require(reference_source in ("constructed", "consensus", "adjudicated"), "reference source")
    if labels in SPECIAL:
        return labels
    require(isinstance(labels, list) and labels and all(x in allowed for x in labels)
            and len(set(labels)) == len(labels), "labels")
    return sorted(labels)


def timestamp(value):
    require(identifier(value), "timestamp")
    date = datetime.fromisoformat(value)
    require(date.tzinfo is not None, "timezone")
    return date


def check_record(row, fields, versions):
    require(set(row) == set(fields) | set(VERSIONS), "record fields")
    require(all(row[k] == versions[k] for k in VERSIONS), "version mismatch")
    require(all(identifier(row[k]) for k in fields if k not in
                ("labels", "confidence", "blind", "utility")), "identifiers")
    return timestamp(row["timestamp"])


def resolve(annotations, adjudications, taxonomy, versions) -> tuple[dict, dict]:
    """Devuelve el acuerdo previo y solo las referencias resueltas."""
    votes = defaultdict(dict)
    last = {}
    ids = set()
    undecided = Counter()
    for row in annotations:
        fields = {*UNIT, "annotation_id", "rater_id", "labels", "blind", "timestamp"}
        if "confidence" in row:
            fields.add("confidence")
            c = row["confidence"]
            require(type(c) in (float, int) and isfinite(c) and 0 <= c <= 1, "confidence")
        date = check_record(row, fields, versions)
        key = tuple(row[k] for k in UNIT)
        rater = row["rater_id"]
        require(row["blind"] is True and key[2] in LEVELS, "blind unit")
        require(row["annotation_id"] not in ids and rater not in votes[key], "duplicate vote")
        ids.add(row["annotation_id"])
        labels = validate_reference(row["labels"], taxonomy[key[2]], "consensus")
        votes[key][rater] = labels if isinstance(labels, str) else category(labels)
        undecided[rater] += int(labels == "no_decision")
        last[key] = max(date, last.get(key, date))

    raters = sorted(undecided)
    matrix = [[group.get(r) for r in raters] for group in votes.values()]
    conflicts = [key for key, group in votes.items() if len(set(group.values())) > 1]
    if len(raters) > 2:
        kappa = dict(value=None, not_computable="requires_two_raters")
    else:
        kappa = cohen_kappa(matrix if len(raters) == 2 else [])
    agreement = dict(kappa=kappa, alpha=krippendorff_alpha(matrix), no_decision=dict(undecided),
                     disagreements=[dict(zip(UNIT, k)) for k in sorted(conflicts)])
    refs = {}
    for key, group in votes.items():
        if len(group) >= 2 and key not in conflicts:
            label = next(iter(group.values()))
            refs[key] = dict(reference=label if label in SPECIAL else label.split("+"),
                             reference_source="consensus")
    for row in adjudications:
        date = check_record(row, {*UNIT, "labels", "adjudicator", "reason", "timestamp"}, versions)
        key = tuple(row[k] for k in UNIT)
        require(key in conflicts and key not in refs and row["adjudicator"] not in votes[key]
                and date > last[key], "adjudication")
        labels = validate_reference(row["labels"], taxonomy[key[2]], "adjudicated")
        refs[key] = dict(reference=labels, reference_source="adjudicated")
    return agreement, refs


def coach_ratings(rows, versions) -> dict:
    counts = Counter()
    ratings = {d: Counter() for d in DIMENSIONS}
    seen = set()
    for row in rows:
        fields = {"case_id", "player", "finding_id", "rater_id", "timestamp", "accuracy", "utility"}
        check_record(row, fields, versions)
        key = tuple(row[k] for k in ("case_id", "player", "finding_id", "rater_id"))
        require(key not in seen and row["accuracy"] in ACCURACY, "coach vote")
        seen.add(key)
        counts[row["accuracy"]] += 1
        values = row["utility"]
        if values is None:
            continue
        require(isinstance(values, dict) and set(values) == set(DIMENSIONS), "utility dimensions")
        for d, v in values.items():
            require(v == "not_assessable" or (type(v) is int and 1 <= v <= 4), "ordinal")
            ratings[d][str(v)] += 1
    return dict(accuracy={x: wilson(counts[x], len(rows)) for x in ACCURACY},
                no_recommendation=sum(row["utility"] is None for row in rows),
                utility={d: dict(not_assessable=c["not_assessable"],
                                 distribution={str(i): wilson(c[str(i)], c.total()-c["not_assessable"])
                                               for i in range(1, 5)}) for d, c in ratings.items()})
