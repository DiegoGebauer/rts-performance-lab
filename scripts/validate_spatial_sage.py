"""Contrasta el PoC espacial con los exports públicos de SAGE de 60 segundos."""

import argparse
from collections import defaultdict
import hashlib
from importlib.metadata import version
import io
import json
import math
from pathlib import Path
import platform
import re
from statistics import median
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis import spatial
from rtslab.events.parse import parse_replay
from rtslab.ingest import start_positions

if __package__:
    from .spatial_report import ROOT, output_path, replay_orders, write_new
else:
    from spatial_report import ROOT, output_path, replay_orders, write_new

MIN_DURATION_MS = 480_000
COORD_TOLERANCE = 0.5
HEADER_TOLERANCE = 0.5
GATES = dict(coverage=0.90, median_error=8, primary_agreement=0.95)
ZONES = ("home", "intermediate", "forward")
CUTS = ("all", "not_used_for_base", "towers_castles", "real_forward")
COMMAND_COLUMNS = ["sage:modelType", "worldTime", "issuer", "objId", "location1X", "location1Y"]
PLAYER_COLUMNS = ["sage:windowId", "id", "startX", "startY"]


def sage_builds(rows):
    return [dict(kind="building", t_ms=row["worldTime"], player=row["issuer"], id=row["objId"],
                 x=row["location1X"], y=row["location1Y"])
            for row in rows if row["sage:modelType"] == "build"]


def sage_positions(rows):
    window = min((row["sage:windowId"] for row in rows), default=None)
    return {row["id"]: spatial.position((row["startX"], row["startY"]))
            for row in rows if row["sage:windowId"] == window and row["id"] > 0}


def _build_groups(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["kind"] == "building":
            key = (row["t_ms"], row["player"], row["id"])
            groups[key].append(spatial.position((row.get("x"), row.get("y"))))
    return groups


def _match_group(parsed, reference):
    edges = [[i for i, b in enumerate(reference) if b is not None
              and abs(a[0] - b[0]) <= COORD_TOLERANCE and abs(a[1] - b[1]) <= COORD_TOLERANCE]
             if a is not None else [] for a in parsed]
    owners = {}

    def augment(left, seen):
        for right in edges[left]:
            if right in seen:
                continue
            seen.add(right)
            if right not in owners or augment(owners[right], seen):
                owners[right] = left
                return True
        return False

    # Reasignar una pareja previa evita perder coincidencias cuando se solapan las tolerancias.
    for i in range(len(parsed)):
        augment(i, set())
    return len(owners)


def build_coords(parsed, reference):
    ours, truth = _build_groups(parsed), _build_groups(reference)
    n_parsed = sum(map(len, ours.values()))
    n = sum(map(len, truth.values()))
    matched = sum(_match_group(ours[key], points) for key, points in truth.items() if key in ours)
    return _build_stats(n, n_parsed, matched)


def _fraction(numerator, n):
    return numerator / n if n else None


def _build_stats(n, n_parsed, matched):
    return dict(n=n, n_parsed=n_parsed, matched=matched, reference_match_rate=_fraction(matched, n),
                parsed_match_rate=_fraction(matched, n_parsed), unmatched_reference=n-matched,
                unmatched_parsed=n_parsed-matched)


def _label_counts() -> dict:
    return dict(n=0, agreed=0, estimated_unknown=0, reference_unknown=0,
                unknown_in_home_forward=0, n_rows=0,
                confusion={zone: dict.fromkeys(ZONES, 0) for zone in ZONES})


def label_comparison(estimated, reference):
    cuts = {cut: _label_counts() for cut in CUTS}
    for actual, expected in zip(estimated, reference, strict=True):
        if spatial.chronology(actual) != spatial.chronology(expected):
            raise ValueError("Las filas estimadas y de referencia no están alineadas.")
        a, b = actual["zone"], expected["zone"]
        selected = ["all"]
        if not actual["used_for_base"]:
            selected.append("not_used_for_base")
        if actual["role"] in spatial.FORTIFICATIONS:
            selected.append("towers_castles")
        if b == "forward":
            selected.append("real_forward")
        for cut in selected:
            counts = cuts[cut]
            counts["n_rows"] += 1
            counts["estimated_unknown"] += a == "unknown"
            counts["reference_unknown"] += b == "unknown"
            if a in ZONES and b in ZONES:
                counts["confusion"][b][a] += 1
            if b in ("home", "forward"):
                counts["unknown_in_home_forward"] += a == "unknown"
                if a in ZONES:
                    counts["n"] += 1
                    counts["agreed"] += actual["label"] == expected["label"]
    return {cut: dict(counts, agreement=_fraction(counts["agreed"], counts["n"]))
            for cut, counts in cuts.items()}


def _header_stats(players):
    n = len(players)
    matched = sum(row["matched"] for row in players)
    return dict(n=n, matched=matched, failures=n-matched, players=players)


def _estimator_stats(players):
    errors = [row["error"] for row in players if row["error"] is not None]
    n, covered = len(players), sum(row["covered"] for row in players)
    return dict(n=n, covered=covered, coverage=_fraction(covered, n), n_errors=len(errors),
                median_error=median(errors) if errors else None, max_error=max(errors, default=None),
                errors=errors, players=players)


def go_no_go(estimator, labels):
    primary = labels["not_used_for_base"]
    checks = dict(coverage=estimator["coverage"], median_error=estimator["median_error"],
                  primary_agreement=primary["agreement"])
    if any(value is None for value in checks.values()):
        decision = "inconclusive"
    elif (checks["coverage"] >= GATES["coverage"] and checks["median_error"] <= GATES["median_error"]
          and checks["primary_agreement"] >= GATES["primary_agreement"]):
        decision = "go"
    else:
        decision = "no_go"
    return dict(status=decision, n=primary["n"], n_eligible=estimator["n"], n_errors=estimator["n_errors"],
                **checks, towers_castles={k: labels["towers_castles"][k] for k in ("n", "agreement")},
                real_forward={k: labels["real_forward"][k] for k in ("n", "agreement")})


def evaluate_match(prefix, parsed, commands, truth, header, duration_ms) -> dict:
    estimated = spatial.analyze(parsed, players=truth, duel=True)
    reference = spatial.analyze(parsed, players=truth, duel=True, town_centers=truth)
    header_players, estimator_players = [], []
    for p, actual in sorted(truth.items()):
        tc = header["positions"].get(p)
        error = spatial.distance(tc, actual)
        matched = error is not None and error < HEADER_TOLERANCE
        reason = None if matched else "position_mismatch" if error is not None else (
            header["reason"] or "missing_position")
        header_players.append(dict(match=prefix, player=p, error=error, matched=matched, reason=reason))
        if duration_ms >= MIN_DURATION_MS:
            base = estimated["bases"].get("players", {}).get(p, {}).get("estimated")
            estimator_players.append(dict(match=prefix, player=p, covered=base is not None,
                                          error=spatial.distance(base, actual)))
    labels = label_comparison(estimated["rows"], reference["rows"])
    estimator = _estimator_stats(estimator_players)
    return dict(duration_ms=duration_ms, build_coords=build_coords(parsed, commands),
                header=dict(_header_stats(header_players), save_version=header["save_version"],
                            validation=header["validation"]),
                estimator=estimator, labels=labels, go_no_go=go_no_go(estimator, labels))


def aggregate(matches) -> dict:
    reports = list(matches)
    builds = _build_stats(*(sum(m["build_coords"][k] for m in reports) for k in ("n", "n_parsed", "matched")))
    header = _header_stats([row for m in reports for row in m["header"]["players"]])
    estimator = _estimator_stats([row for m in reports for row in m["estimator"]["players"]])
    labels = {}
    for cut in CUTS:
        counts = _label_counts()
        for key in counts:
            if key != "confusion":
                counts[key] = sum(m["labels"][cut][key] for m in reports)
        counts["confusion"] = {b: {a: sum(m["labels"][cut]["confusion"][b][a] for m in reports)
                                   for a in ZONES} for b in ZONES}
        labels[cut] = dict(counts, agreement=_fraction(counts["agreed"], counts["n"]))
    return dict(n_matches=len(reports), build_coords=builds, header=header, estimator=estimator,
                labels=labels, go_no_go=go_no_go(estimator, labels))


def _private_data(path):
    for parent in (path, *path.parents):
        if parent.name.lower() == "data" and (parent.parent == ROOT or (parent.parent / ".git").exists()):
            return not path.is_relative_to(parent / "external")
    return False


def inside(path, base):
    target = path.resolve()
    if not target.is_relative_to(base) or _private_data(target):
        raise ValueError("Entrada fuera de --sage-dir o dentro de una carpeta privada.")
    return target


def _inputs(sage):
    exports = inside(sage / "export60", sage)
    recordings = inside(sage / "aoe2rec", sage)
    for folder in sorted(exports.iterdir()):
        prefix = folder.name
        if not re.fullmatch(r"[0-9]{3,6}", prefix):
            continue
        archive = inside(folder / "export60_parquet.zip", sage)
        candidates = sorted(recordings.glob(f"sage_may2026_{prefix}*.aoe2record"))
        if len(candidates) != 1:
            raise ValueError(f"{prefix} requiere exactamente una grabación de SAGE.")
        yield prefix, archive, inside(candidates[0], sage)


def _sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sage-dir", type=Path, default=ROOT / "data" / "external" / "sage")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        sage = args.sage_dir.resolve()
        if _private_data(sage):
            raise ValueError("--sage-dir apunta a una carpeta privada de data/.")
        out = output_path(args.out)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    import pyarrow as pa
    import pyarrow.parquet as pq

    inputs, matches = {}, {}
    try:
        for prefix, archive, recording in _inputs(sage):
            inputs[prefix] = dict(export=_sha256(archive), recording=_sha256(recording))
            with ZipFile(archive) as z:
                commands = pq.read_table(io.BytesIO(z.read("commands.parquet")), columns=COMMAND_COLUMNS)
                players = pq.read_table(io.BytesIO(z.read("players.parquet")), columns=PLAYER_COLUMNS)
            truth = sage_positions(players.to_pylist())
            if len(truth) != 2 or any(point is None for point in truth.values()):
                raise ValueError(f"{prefix} no tiene dos posiciones iniciales de referencia válidas.")
            replay = parse_replay(recording)
            if not replay["meta"]["usable"]:
                raise ValueError(f"{prefix} no tiene un parseo utilizable.")
            matches[prefix] = evaluate_match(prefix, replay_orders(replay), sage_builds(commands.to_pylist()),
                                             truth, start_positions.read(recording), replay["meta"]["duration_ms"])
        result = dict(versions=dict(python=platform.python_version(), pyarrow=pa.__version__, mgz=version("mgz"),
                                    algorithm_version=spatial.ALGORITHM_VERSION, thresholds=spatial.thresholds()),
                      validation_thresholds=dict(min_duration_ms=MIN_DURATION_MS, coord_tolerance=COORD_TOLERANCE,
                                                 header_tolerance=HEADER_TOLERANCE, **GATES),
                      inputs=inputs, matches=matches, aggregate=aggregate(matches.values()))
        write_new(out, json.dumps(result, allow_nan=False, indent=2) + "\n")
    except OSError:
        parser.exit(1, "No se pudo leer una entrada de SAGE o crear la salida. Comprueba que la salida no exista.\n")
    except (ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
