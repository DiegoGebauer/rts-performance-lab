"""Evaluación local y reproducible de versiones del Coach sobre análisis guardados."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rtslab.analysis.review import REVIEW_ALGORITHM_VERSION
from rtslab.analysis.review_rules import REVIEW_RULES_VERSION
from rtslab.analysis.strategy import ALGORITHM_VERSION as STRATEGY_ALGORITHM_VERSION
from rtslab.analysis.strategy_rules import RULES_VERSION as STRATEGY_RULES_VERSION
from rtslab.knowledge.catalog import load as load_catalog

from api.catalogs import name_build
from api.engine_schemas import OrderRemoval
from api.repo import SQLiteRepository
from api.review import compose_review
from api.schemas import Identity, StoredAnalysis
from api.version import signature

PROCEDURE_VERSION = 1
AGE_ORDER = {"Dark Age": 0, "Feudal Age": 1, "Castle Age": 2, "Imperial Age": 3}


def _counter_option_not_available(report: dict, facts: dict) -> bool:
    me = facts.get("me")
    for finding in report.get("findings", []):
        if finding.get("id") != "finding.counter_option" or me not in finding.get("players", []):
            continue
        finding_age = finding.get("params", {}).get("age")
        for option in finding.get("params", {}).get("options", []):
            if AGE_ORDER.get(option.get("age"), 99) > AGE_ORDER.get(finding_age, -1):
                return True
    return False


def _counter_prior_orders(report: dict, facts: dict) -> bool:
    me = facts.get("me")
    for finding in report.get("findings", []):
        if (finding.get("id") != "finding.counter_option" or finding.get("verdict") != "improvement"
                or me not in finding.get("players", [])):
            continue
        params = finding.get("params", {})
        options = {option.get("unit_id") for option in params.get("options", [])}
        start = params.get("start_s")
        if start is None:
            continue
        if any(row.get("player") == me and row.get("kind") == "unit" and row.get("id") in options
               and row.get("t_ms", 0) / 1000 < start for row in facts.get("orders", [])):
            return True
    return False


def _estimated_observed(report: dict, _facts: dict) -> bool:
    return any(item.get("params", {}).get("arrival_basis") == "estimated"
               and item.get("evidence") == "observed" for item in report.get("findings", []))


def _improvement_estimated(report: dict, _facts: dict) -> bool:
    return any(item.get("verdict") == "improvement"
               and item.get("params", {}).get("arrival_basis") == "estimated"
               for item in report.get("findings", []))


INVARIANTS = {
    "counter_option_option_not_available": _counter_option_not_available,
    "counter_option_prior_orders": _counter_prior_orders,
    "estimated_arrival_as_observed": _estimated_observed,
    "improvement_on_estimated_arrival": _improvement_estimated,
}


class ReadOnlyRepository(SQLiteRepository):
    """Usa la implementación de lectura del repositorio sin inicializar ni migrar."""

    @contextmanager
    def connect(self):
        uri = f"{self.path.resolve().as_uri()}?mode=ro"
        db = sqlite3.connect(uri, uri=True)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()


def _summary(run: dict) -> dict:
    matches = run["matches"]
    n = len(matches)
    coverage = Counter()
    frequency = Counter()
    abstentions = Counter()
    incoherence = Counter()
    for match in matches:
        levels = match["strategy_labels"]
        for level, ids in levels.items():
            if ids:
                coverage[f"strategy:{level}"] += 1
        if any(item["verdict"] == "strength" for item in match["findings"]):
            coverage["strength"] += 1
        if any(item["verdict"] == "improvement" for item in match["findings"]):
            coverage["improvement"] += 1
        if any(item["verdict"] != "context" for item in match["findings"]):
            coverage["non_context_finding"] += 1
        if match["review_state"] in ("ready", "limited", "insufficient"):
            coverage[f"state:{match['review_state']}"] += 1
        me = match["me"]
        frequency.update({(finding["id"], finding["verdict"])
                          for finding in match["findings"] if me in finding["players"]})
        for limit in match["limits"]:
            abstentions[limit] += 1
        if not any(level_ids for level_ids in levels.values()):
            abstentions["no_strategy_labels"] += 1
        incoherence.update(match["invariants"])
    return {
        "matches": n,
        "coverage": {key: {"count": count, "fraction": count / n if n else 0}
                     for key, count in sorted(coverage.items())},
        "frequency": [{"id": key[0], "verdict": key[1], "count": count,
                       "fraction": count / n if n else 0}
                      for key, count in sorted(frequency.items())],
        "abstentions": dict(sorted(abstentions.items())),
        "incoherences": dict(sorted(incoherence.items())),
        "note": "La frecuencia de un hallazgo no mide su precisión ni su utilidad",
    }


def _transform(analysis: StoredAnalysis) -> StoredAnalysis:
    return analysis.model_copy(update={"age_ups": [], "age_ups_status": "none_detected"})


def run_eval(store: Path, catalog_dir: Path, label: str, out: Path,
             exclude_file: Path | None = None, hide_arrivals: bool = False) -> dict:
    db_path = store / "web.sqlite3"
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("SELECT match_id, signature FROM matches ORDER BY match_id, signature").fetchall()
    excluded = set(exclude_file.read_text(encoding="utf8").splitlines()) if exclude_file else set()
    repo = ReadOnlyRepository.__new__(ReadOnlyRepository)
    repo.path, repo.catalog_dir = db_path, catalog_dir
    result_matches = []
    signatures = sorted({row[1] for row in rows})
    catalog_ids = set()
    for match_id, saved_signature in rows:
        if match_id in excluded:
            continue
        data = repo.get_report_data(match_id, saved_signature)
        if data is None:
            continue
        analysis, identity, build_rows, investment_orders = data
        catalog, catalog_state = None, "no_build"
        build = name_build(analysis)
        if build is not None:
            catalog, catalog_state = load_catalog(build, catalog_dir)
        if catalog is not None:
            catalog_ids.add(catalog.id)
        orders = [order.model_dump() for order in investment_orders]
        composed = compose_review(analysis, identity, orders, build_rows, catalog, catalog_state,
                                  transform=_transform if hide_arrivals else None)
        report, facts = composed.report, composed.facts
        me = identity.me if identity.me is not None else None
        player_arrivals = [entry for entry in analysis.age_ups if entry.player == me]
        arrivals_observed = (0 if hide_arrivals else
                             sum(entry.arrival_s.evidence == "observed" for entry in player_arrivals))
        strat = next((item for item in composed.strategy.get("participants", []) if item["player"] == me), {})
        labels = {level: [label["id"] for label in (strat.get(level) or {}).get("labels", [])]
                  for level in ("opening", "transition", "plan")}
        findings = [{"id": item["id"], "verdict": item["verdict"], "evidence": item["evidence"],
                     "players": item["players"]} for item in report["findings"]]
        bad = sorted(key for key, check in INVARIANTS.items() if check(report, facts))
        mode = analysis.header.mode.value if analysis.header.mode.evidence != "unknown" else None
        result_matches.append({"match_id": match_id, "mode": "1v1" if mode == "ranked_1v1" else "equipos",
                               "review_state": report["state"], "me": me,
                               "arrivals_observed": arrivals_observed, "findings": findings,
                               "all_arrivals_observed": bool(player_arrivals) and not hide_arrivals and
                               all(entry.arrival_s.evidence == "observed" for entry in player_arrivals),
                               "strategy_labels": labels, "limits": report["limits"], "invariants": bad})
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    meta = {"procedure_version": PROCEDURE_VERSION, "label": label,
            "created": datetime.now(timezone.utc).isoformat(), "git_commit": commit,
            "review_algorithm_version": REVIEW_ALGORITHM_VERSION,
            "review_rules_version": REVIEW_RULES_VERSION,
            "strategy_algorithm_version": STRATEGY_ALGORITHM_VERSION,
            "strategy_rules_version": STRATEGY_RULES_VERSION,
            "idle_tc_version": int(signature().split("idle-tc-")[1].split("/")[0]),
            "signature": signatures[0] if len(signatures) == 1 else signatures,
            "catalog_id": next(iter(catalog_ids)) if len(catalog_ids) == 1 else sorted(catalog_ids),
            "matches": len(result_matches),
            "excluded": sum(match_id in excluded for match_id, _ in rows),
            "hidden_arrivals": hide_arrivals}
    payload = {"meta": meta, "matches": result_matches}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return payload


def _read_run(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf8"))


def compare(a: dict, b: dict) -> dict:
    amap, bmap = ({item["match_id"]: item for item in run["matches"]} for run in (a, b))
    common = sorted(amap.keys() & bmap.keys())
    appeared, disappeared = Counter(), Counter()
    changed = 0
    complete = 0
    for match_id in common:
        left, right = amap[match_id], bmap[match_id]
        aset = {(f["id"], f["verdict"]) for f in left["findings"] if left["me"] in f["players"]}
        bset = {(f["id"], f["verdict"]) for f in right["findings"] if right["me"] in f["players"]}
        appeared.update(bset - aset)
        disappeared.update(aset - bset)
        if left.get("all_arrivals_observed") and right.get("all_arrivals_observed"):
            complete += 1
            changed += aset != bset
    warnings = []
    for key in ("procedure_version", "signature", "catalog_id"):
        if a["meta"].get(key) != b["meta"].get(key):
            warnings.append(key)
    return {"common_matches": len(common), "appeared": [{"id": k[0], "verdict": k[1], "count": v}
             for k, v in sorted(appeared.items())], "disappeared": [{"id": k[0], "verdict": k[1], "count": v}
             for k, v in sorted(disappeared.items())], "changed_with_all_arrivals_observed": changed,
             "all_arrival_matches": complete, "warnings": warnings,
             "note": "La frecuencia de un hallazgo no mide su precisión ni su utilidad"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    run_parser = subs.add_parser("run")
    run_parser.add_argument("--store", type=Path, required=True)
    run_parser.add_argument("--catalog-dir", type=Path, required=True)
    run_parser.add_argument("--label", required=True)
    run_parser.add_argument("--out", type=Path, required=True)
    run_parser.add_argument("--exclude-file", type=Path)
    run_parser.add_argument("--hide-arrivals", action="store_true")
    comp = subs.add_parser("compare")
    comp.add_argument("--a", type=Path, required=True)
    comp.add_argument("--b", type=Path, required=True)
    report = subs.add_parser("report")
    report.add_argument("--run", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        payload = run_eval(args.store, args.catalog_dir, args.label, args.out,
                           args.exclude_file, args.hide_arrivals)
        summary = _summary(payload)
        print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    elif args.command == "report":
        print(json.dumps(_summary(_read_run(args.run)), ensure_ascii=False, sort_keys=True))
    else:
        print(json.dumps(compare(_read_run(args.a), _read_run(args.b)), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
