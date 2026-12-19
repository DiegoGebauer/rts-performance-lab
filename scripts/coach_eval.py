"""Evaluación local y reproducible de versiones del Coach sobre análisis guardados."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from statistics import quantiles

from rtslab.analysis.age_estimate import (
    AGE_NAMES, AGE_SPEED_BY_CIV, IDLE_BOUND_TOLERANCE_S, MAX_QUEUE_WAIT_S, NOMINAL_S,
    AgeEstimate, estimate_arrivals, idle_age_bound,
)
from rtslab.analysis.review import REVIEW_ALGORITHM_VERSION
from rtslab.analysis.review_rules import CHECK_VERDICTS, DEFAULT_THRESHOLDS, REVIEW_RULES_VERSION
from rtslab.analysis.strategy import ALGORITHM_VERSION as STRATEGY_ALGORITHM_VERSION
from rtslab.analysis.strategy_rules import RULES_VERSION as STRATEGY_RULES_VERSION
from rtslab.knowledge.bonuses import lines
from rtslab.knowledge.catalog import Catalog, load as load_catalog

from api.catalogs import name_build
from api.performance import PerformanceService
from api.repo import SQLiteRepository
from api.review import age_inputs, compose_review
from api.schemas import StoredAnalysis
from api.settings import Settings
from api.version import signature

PROCEDURE_VERSION = 3
AGE_ORDER = {age: index for index, age in enumerate(AGE_NAMES)}
LEVELS = ("opening", "transition", "plan")


def _counter_prior_orders(report: dict, _facts: dict) -> bool:
    return any(item["id"] == "finding.counter_option" and item["verdict"] == "improvement"
               and item["params"].get("prior_orders") for item in report.get("findings", []))


def _estimated_observed(report: dict, _facts: dict) -> bool:
    return any((item.get("params", {}).get("arrival_basis") == "estimated"
                or item.get("params", {}).get("age_basis") == "estimated")
               and item.get("evidence") == "observed" for item in report.get("findings", []))


def _improvement_estimated(report: dict, _facts: dict) -> bool:
    return any(item.get("verdict") == "improvement"
               and item.get("params", {}).get("arrival_basis") == "estimated"
               for item in report.get("findings", []))


def _idle_exceeds_bound(_report: dict, facts: dict) -> bool:
    civs = {item["player"]: item.get("civ") for item in facts.get("players", ())}
    duration = facts.get("duration_s")
    for player, idle in facts.get("idle_tc", {}).items():
        ages = facts.get("ages", {}).get(player, {})
        clicks = facts.get("age_clicks_s", {}).get(player, {})
        windows = [(AGE_NAMES[0], 0.0, 0.0)]
        for age in AGE_NAMES[1:]:
            entry = ages.get(age, {})
            arrival = entry.get("arrival_s")
            if arrival is not None:
                windows.append((age, arrival, arrival))
            elif estimate := entry.get("arrival_est_s"):
                windows.append((age, estimate["lo"], estimate["hi"]))
        ends = [item[2] for item in windows[1:]] + [duration]
        for (age, start, _), end in zip(windows, ends):
            row = idle.get(age, {})
            value, count = row.get("idle_s"), row.get("n_tcs")
            if value is None or count is None or end is None:
                continue
            following = AGE_NAMES[AGE_ORDER[age] + 1:]
            next_clicks = ()
            if following and any(name == following[0] for name, _, _ in windows):
                next_age = following[0]
                click = ages.get(next_age, {}).get("click_s")
                next_clicks = clicks.get(next_age, (click,) if click is not None else ())
            bound = idle_age_bound(age, count, start, end, next_clicks, civs.get(player))
            if value > bound + IDLE_BOUND_TOLERANCE_S:
                return True
    return False


def _counter_ready(report: dict, _facts: dict) -> bool:
    for finding in report.get("findings", []):
        if finding.get("id") not in ("finding.counter_option", "finding.counter_late") or finding.get("verdict") != "improvement":
            continue
        params = finding["params"]
        threat, ready = params.get("threat_s"), params.get("ready_s")
        arrivals = [option.get("available_from_s", float("inf")) for option in params.get("options", [])]
        if threat is None or not arrivals or ready != max(threat, min(arrivals)):
            return True
    return False


def _checks_incoherent(report: dict, facts: dict) -> bool:
    me = facts.get("me")
    checks = report.get("checks", [])
    keys = {(row["id"], row["verdict"]) for row in checks}
    expected = {(id_, verdict) for id_, verdicts in CHECK_VERDICTS.items() for verdict in verdicts}
    flagged = {(row["id"], row["verdict"]) for row in checks if row["status"] == "flagged"}
    actual = {(row["id"], row["verdict"]) for row in report.get("findings", [])
              if me in row["players"] and (row["verdict"] in ("strength", "improvement")
                  or (row["id"].startswith("finding.coherence_") and row["verdict"] == "context"
                      and "review" in row["params"]))}
    return keys != (expected if me is not None else set()) or len(checks) != len(keys) or actual != flagged


def _timing_below_threshold(report: dict, rule: str, threshold: str) -> bool:
    thresholds = DEFAULT_THRESHOLDS | report.get("thresholds", {})
    for item in report.get("findings", []):
        if item["id"] != rule:
            continue
        params = item["params"]
        delay = params.get("delay_s")
        if delay is None or delay <= thresholds[threshold]:
            return True
        if rule == "finding.line_upgrade_late" and params.get("units_meanwhile", 0) < thresholds["line_units_min"]:
            return True
    return False


def _age_speeds_match(catalog: Catalog) -> bool:
    described = {}
    for civ in catalog.data["civs"]:
        for scope, text in lines(catalog.civ_text(civ) or ""):
            if scope != "civ":
                continue
            lower = text.casefold()
            if "advancing to the next age" in lower and "faster" in lower:
                ages = tuple(NOMINAL_S)
                match = re.search(r"\+(\d+)%\s*faster", lower)
                values = [int(match[1])] * len(ages) if match else []
            elif "town centers" in lower and re.search(r"\bworks?\b", lower) and "faster" in lower:
                match = re.search(r"\+(\d+(?:%?/\+?\d+)*)%\s*faster in ([a-z/]+) ages?\b", lower)
                if not match:
                    return False
                values = list(map(int, re.findall(r"\d+", match[1])))
                prior_ages = [name.title() + " Age" for name in match[2].split("/")]
                if len(values) != len(prior_ages) or any(age not in AGE_ORDER for age in prior_ages):
                    return False
                ages = [AGE_NAMES[AGE_ORDER[age] + 1] for age in prior_ages if age != AGE_NAMES[-1]]
                values = [value for age, value in zip(prior_ages, values) if age != AGE_NAMES[-1]]
            else:
                continue
            if not values:
                return False
            described.setdefault(civ, {}).update({age: (100 + value) / 100 for age, value in zip(ages, values)})
    return described == AGE_SPEED_BY_CIV


INVARIANTS = {
    "counter_option_prior_orders": _counter_prior_orders,
    "estimated_arrival_as_observed": _estimated_observed,
    "improvement_on_estimated_arrival": _improvement_estimated,
    "idle_exceeds_physical_bound": _idle_exceeds_bound,
    "counter_ready": _counter_ready,
    "checks_incoherent": _checks_incoherent,
    "counter_late_below_threshold": lambda report, _: _timing_below_threshold(
        report, "finding.counter_late", "counter_response_late_s"),
    "line_upgrade_late_below_threshold": lambda report, _: _timing_below_threshold(
        report, "finding.line_upgrade_late", "upgrade_late_s"),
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


def _open_store(store: Path, catalog_dir: Path | None = None) -> ReadOnlyRepository:
    repo = ReadOnlyRepository.__new__(ReadOnlyRepository)
    repo.path, repo.catalog_dir = store / "web.sqlite3", catalog_dir
    return repo


def _summary(run: dict) -> dict:
    matches = run["matches"]
    n = len(matches)
    coverage = Counter()
    frequency = Counter()
    abstentions = Counter()
    incoherence = Counter()
    checks = defaultdict(Counter)
    matchups = Counter()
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
        for check in match.get("checks", []):
            checks[check["id"], check["verdict"]][check["status"]] += 1
        matchups.update(row["status"] for row in match.get("matchups", []))
    return {
        "matches": n,
        "coverage": {key: {"count": count, "fraction": count / n if n else 0}
                     for key, count in sorted(coverage.items())},
        "frequency": [{"id": key[0], "verdict": key[1], "count": count,
                       "fraction": count / n if n else 0}
                      for key, count in sorted(frequency.items())],
        "abstentions": dict(sorted(abstentions.items())),
        "incoherences": dict(sorted(incoherence.items())),
        "checks": [{"id": id_, "verdict": verdict, **{status: counts[status]
                    for status in ("flagged", "clear", "no_opportunity", "insufficient")}}
                   for (id_, verdict), counts in sorted(checks.items())],
        "matchups": dict(sorted(matchups.items())),
        "note": "La frecuencia de un hallazgo no mide su precisión ni su utilidad",
    }


def _transform(analysis: StoredAnalysis) -> StoredAnalysis:
    return analysis.model_copy(update={"age_ups": [], "age_ups_status": "none_detected"})


def run_eval(store: Path, catalog_dir: Path, label: str, out: Path,
             exclude_file: Path | None = None, hide_arrivals: bool = False) -> dict:
    repo = _open_store(store, catalog_dir)
    with repo.connect() as db:
        rows = db.execute("SELECT match_id, signature FROM matches ORDER BY match_id, signature").fetchall()
    excluded = set(exclude_file.read_text(encoding="utf8").splitlines()) if exclude_file else set()
    result_matches = []
    signatures = sorted({row[1] for row in rows})
    catalog_ids = set()
    speed_checks: dict[str, bool] = {}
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
            if catalog.id not in speed_checks:
                speed_checks[catalog.id] = _age_speeds_match(catalog)
        orders = [order.model_dump() for order in investment_orders]
        composed = compose_review(analysis, identity, orders, build_rows, catalog, catalog_state,
                                  transform=_transform if hide_arrivals else None)
        report, facts = composed.report, composed.facts
        me = facts.get("me")
        player_arrivals = [entry for entry in analysis.age_ups if entry.player == me]
        arrivals_observed = (0 if hide_arrivals else
                             sum(entry.arrival_s.evidence == "observed" for entry in player_arrivals))
        strat = next((item for item in composed.strategy.get("participants", []) if item["player"] == me), {})
        labels = {level: [label["id"] for label in (strat.get(level) or {}).get("labels", [])]
                  for level in LEVELS}
        findings = [{"id": item["id"], "verdict": item["verdict"], "evidence": item["evidence"],
                     "players": item["players"], **(
                         {"t_s": item["t_s"], "params": item["params"]}
                         if item["verdict"] in ("strength", "improvement") else {}
                     )} for item in report["findings"]]
        bad = sorted(key for key, check in INVARIANTS.items() if check(report, facts))
        mode = analysis.header.mode.value if analysis.header.mode.evidence != "unknown" else None
        result_matches.append({"match_id": match_id, "mode": "1v1" if mode == "ranked_1v1" else "equipos",
                               "review_state": report["state"], "me": me,
                               "arrivals_observed": arrivals_observed, "findings": findings,
                               "all_arrivals_observed": bool(player_arrivals) and not hide_arrivals and
                               all(entry.arrival_s.evidence == "observed" for entry in player_arrivals),
                               "strategy_labels": labels, "limits": report["limits"], "invariants": bad,
                               "checks": report["checks"], "matchups": report["matchups"]})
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
            "age_speed_table_matches_catalog": all(speed_checks.values()) if speed_checks else None,
            "matches": len(result_matches),
            "excluded": sum(match_id in excluded for match_id, _ in rows),
            "hidden_arrivals": hide_arrivals}
    payload = {"meta": meta, "matches": result_matches}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return payload


def _read_run(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf8"))


def _age_summary(rows: list[tuple[AgeEstimate, int]]) -> dict:
    errors = sorted((arrival - estimate.lo_ms) / 1000 for estimate, arrival in rows)
    p10, p50, p90 = (None, None, None)
    if errors:
        deciles = quantiles(errors, n=10, method="inclusive") if len(errors) > 1 else errors * 9
        p10, p50, p90 = deciles[0], deciles[4], deciles[8]
    covered = sum(estimate.lo_ms <= arrival <= estimate.hi_ms for estimate, arrival in rows)
    return dict(
        n=len(rows), error_s=dict(min=errors[0] if errors else None, p10=p10, p50=p50, p90=p90,
                                  max=errors[-1] if errors else None),
        lower_bound_violations=sum(error < 0 for error in errors), covered=covered,
        coverage=covered / len(rows) if rows else None,
        statuses=dict(sorted(Counter(estimate.status for estimate, _ in rows).items())),
    )


def age_estimates(store: Path, exclude_file: Path | None = None) -> dict:
    """Oculta llegadas de partidas cuyos clics tienen todos confirmación."""
    repo = _open_store(store)
    excluded = set(exclude_file.read_text(encoding="utf8").splitlines()) if exclude_file else set()
    with repo.connect() as db:
        rows = db.execute("""
            SELECT m.match_id, m.signature, r.played_at
            FROM matches m LEFT JOIN recordings r ON r.match_id = m.match_id
            ORDER BY r.played_at, m.match_id, (m.signature = r.analysis_signature) DESC, m.signature DESC
        """).fetchall()
    groups: dict[str, dict[str, list[tuple[AgeEstimate, int]]]] = {
        "by_age": defaultdict(list), "by_game_type": defaultdict(list), "by_speed_group": defaultdict(list),
    }
    overall = []
    dated: dict[str, list[tuple[AgeEstimate, int]]] = defaultdict(list)
    matches = set()
    dated_matches = 0
    # Clics sin llegada en partidas que sí registran llegadas: un "bounded" aquí es un posible falso positivo.
    orphans: Counter[str] = Counter()
    seen = set()
    for match_id, saved_signature, played_at in rows:
        if match_id in excluded or match_id in matches:
            continue
        data = repo.get_report_data(match_id, saved_signature)
        if data is None:
            continue
        analysis, _, build_rows, _ = data
        clicks, observed, civs, duration = age_inputs(analysis, build_rows)
        if analysis.completeness.state == "complete" and observed and match_id not in seen:
            seen.add(match_id)
            orphans.update(e.status for e in estimate_arrivals(clicks, observed, civs, duration))
        if analysis.completeness.state != "complete" or not clicks or not clicks.keys() <= observed.keys():
            continue
        matches.add(match_id)
        mode = analysis.header.mode
        if mode.evidence != "unknown" and isinstance(mode.value, str):
            game_type = {"ranked_1v1": "1v1", "ranked_team": "team"}.get(mode.value, "unknown")
        else:
            game_type = "unknown"
        dated_matches += played_at is not None
        for estimate in estimate_arrivals(clicks, {}, civs, duration):
            result = estimate, observed[estimate.player, estimate.age]
            civ = civs.get(estimate.player)
            speed_group = civ if civ is not None and civ in AGE_SPEED_BY_CIV else "rest"
            groups["by_age"][estimate.age].append(result)
            groups["by_game_type"][game_type].append(result)
            groups["by_speed_group"][speed_group].append(result)
            overall.append(result)
            if played_at is not None:
                dated[played_at].append(result)
    times = sorted(dated)
    # Un mismo instante de juego no puede aparecer en ajuste y prueba.
    split = len(times) // 2
    train = [row for time in times[:split] for row in dated[time]]
    test = [row for time in times[split:] for row in dated[time]]
    fitted = None
    test_covered = None
    if train and test:
        fitted = max(0, ceil(max((arrival - estimate.click_last_ms) / 1000 - NOMINAL_S[estimate.age]
                                 for estimate, arrival in train)))
        test_covered = sum(estimate.lo_ms <= arrival <= estimate.hi_ms + (fitted - MAX_QUEUE_WAIT_S) * 1000
                           for estimate, arrival in test)
    return dict(matches=len(matches), matches_without_played_at=len(matches) - dated_matches,
                excluded=len(excluded.intersection(row["match_id"] for row in rows)), overall=_age_summary(overall),
                orphan_clicks=dict(sorted(orphans.items())),
                **{key: {name: _age_summary(values) for name, values in sorted(group.items())}
                   for key, group in groups.items()},
                temporal_split=dict(train_n=len(train), test_n=len(test), fitted_queue_wait_s=fitted,
                                    test_covered=test_covered,
                                    test_coverage=test_covered / len(test) if test_covered is not None else None))


def _finding_keys(match: dict) -> set[tuple[str, str]]:
    return {(finding["id"], finding["verdict"]) for finding in match["findings"]
            if match["me"] in finding["players"]}


def compare(a: dict, b: dict, *, agreement: bool = False) -> dict:
    if agreement and {a["meta"].get("hidden_arrivals"), b["meta"].get("hidden_arrivals")} != {True, False}:
        raise ValueError("El acuerdo requiere una ejecución observada y una ejecución --hide-arrivals.")
    amap, bmap = ({item["match_id"]: item for item in run["matches"]} for run in (a, b))
    common = sorted(amap.keys() & bmap.keys())
    appeared, disappeared = Counter(), Counter()
    changed = 0
    complete = 0
    label_agreement = Counter()
    shared_findings = hidden_findings = observed_findings = agreement_matches = 0
    for match_id in common:
        left, right = amap[match_id], bmap[match_id]
        aset, bset = _finding_keys(left), _finding_keys(right)
        appeared.update(bset - aset)
        disappeared.update(aset - bset)
        if left.get("all_arrivals_observed") and right.get("all_arrivals_observed"):
            complete += 1
            changed += aset != bset
        if agreement and left["me"] is not None and left["me"] == right["me"]:
            agreement_matches += 1
            hidden, observed = (aset, bset) if a["meta"]["hidden_arrivals"] else (bset, aset)
            shared_findings += len(hidden & observed)
            hidden_findings += len(hidden)
            observed_findings += len(observed)
            for level in LEVELS:
                label_agreement[level] += (
                    set(left["strategy_labels"][level]) == set(right["strategy_labels"][level])
                )
    warnings = []
    for key in ("procedure_version", "signature", "catalog_id"):
        if a["meta"].get(key) != b["meta"].get(key):
            warnings.append(key)
    if "procedure_version" not in warnings and a["meta"].get("procedure_version") == 2:
        warnings.append("procedure_version")
    result = {"common_matches": len(common), "appeared": [{"id": k[0], "verdict": k[1], "count": v}
             for k, v in sorted(appeared.items())], "disappeared": [{"id": k[0], "verdict": k[1], "count": v}
             for k, v in sorted(disappeared.items())], "changed_with_all_arrivals_observed": changed,
             "all_arrival_matches": complete, "warnings": warnings,
             "note": "La frecuencia de un hallazgo no mide su precisión ni su utilidad"}
    if agreement:
        result["agreement"] = dict(
            matches=agreement_matches,
            strategy={level: dict(equal=label_agreement[level],
                                  fraction=label_agreement[level] / agreement_matches if agreement_matches else None)
                      for level in LEVELS},
            findings=dict(shared=shared_findings, hidden=hidden_findings, observed=observed_findings,
                          precision=shared_findings / hidden_findings if hidden_findings else None,
                          recall=shared_findings / observed_findings if observed_findings else None),
            note="Acuerdo con la versión observada, no exactitud.",
        )
    return result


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
    comp.add_argument("--agreement", action="store_true")
    ages = subs.add_parser("age-estimates")
    ages.add_argument("--store", type=Path, required=True)
    ages.add_argument("--exclude-file", type=Path)
    performance = subs.add_parser("performance")
    performance.add_argument("--store", type=Path, required=True)
    performance.add_argument("--catalog-dir", type=Path, required=True)
    performance.add_argument("--out", type=Path, required=True)
    performance.add_argument("--exclude-file", type=Path)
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
    elif args.command == "age-estimates":
        print(json.dumps(age_estimates(args.store, args.exclude_file), ensure_ascii=False, sort_keys=True))
    elif args.command == "performance":
        excluded = (frozenset(args.exclude_file.read_text(encoding="utf8").splitlines())
                    if args.exclude_file else frozenset())
        repo = _open_store(args.store, args.catalog_dir)
        payload = PerformanceService(Settings(catalog_dir=args.catalog_dir)).report(repo, signature(), excluded=excluded)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(asdict(payload), ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                            encoding="utf8")
    else:
        try:
            result = compare(_read_run(args.a), _read_run(args.b), agreement=args.agreement)
        except ValueError as error:
            comp.error(str(error))
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
