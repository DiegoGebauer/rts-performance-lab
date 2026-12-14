"""RTS Performance Lab Benchmark Dataset: selección por metadatos, descarga, inventario y evaluación.

Los algoritmos y validadores no se tocan: este script solo decide qué partidas reciben y, al terminar,
remuestrea por partida para estimar la incertidumbre con las mismas funciones de resumen de cada uno.
Protocolo: docs/benchmark_protocol.md. Las partidas y los resultados quedan fuera de Git.
"""

import argparse
from contextlib import redirect_stderr
from datetime import datetime
import hashlib
import importlib
import io
import json
from pathlib import Path
from random import Random
import re
import subprocess
import sys
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

REVISION = "4a5f43317d1afec1e49a0c6950cf10b09abc0f58"
REPOSITORY = "datasets/Siewart/sage"
SEED = "rtslab-benchmark-1"
RESAMPLES, BOOTSTRAP_SEED, ROBUST = 2000, 20261213, .95
DEVELOPMENT = "01328"
REGRESSION = ("00804", "01509", "01864", "01892", "02117", "02280", "02298", "02314", "02684")
PREVIOUS = (DEVELOPMENT, *REGRESSION)
FINE_PREVIOUS = {"01328", "01864", "02280"}
MINUTES = (15, 45)
MAX_DOWNLOAD = 250_000_000
BANDS = ("low", "mid", "high")
QUOTA = {
    "arabia": ("low", "low", "mid", "mid", "high", "high"), "arena": ("low", "mid"), "nomad": ("low", "high"),
    "enclosed": ("mid", "high"), "megarandom": ("low", "mid"), "vulpine": ("low", "high"),
    "land-madness": ("mid", "high"), "cenotes": ("low", "mid"),
}
# Etiquetas sin seudónimo estable según la ficha: no identifican a una persona entre partidas.
ANONYMOUS = {"Player1", "Player2"}
# Los validadores de recursos, espacial y amenaza expresan su veredicto como texto.
VERDICTS = {"go": True, "pass": True, "no_go": False, "fail": False, "inconclusive": None, "unknown": None}
NOT_A_VERDICT = object()


def band(mean):
    return "low" if mean < 2000 else "mid" if mean < 2300 else "high"


def _names(game):
    return {p.get("name") for p in game["players"]} - ANONYMOUS - {None}


def _candidate(game) -> dict[str, Any] | None:
    """Fila elegible a partir de metadatos, o None. No conserva nombres ni identificadores de cuenta."""
    prefix = game["gameName"].split("_")[0]
    players = game["players"]
    elos = [p.get("elo") for p in players]
    export = game["paths"].get("export", {}).get("60000", {}).get("parquet")
    if (not re.fullmatch(r"[0-9]{5}", prefix) or prefix in PREVIOUS or not game.get("isRanked")
            or len(players) != 2 or not all(type(e) is int and e > 0 for e in elos)
            or not all(p.get("civName") for p in players) or not export or not game["paths"].get("aoe2rec")
            or not MINUTES[0] * 60_000 <= game["durationMs"] <= MINUTES[1] * 60_000):
        return None
    mean = sum(elos) / 2
    return dict(prefix=prefix, map=game["mapName"], civs=sorted(p["civName"] for p in players), elo=sorted(elos),
                mean_elo=mean, band=band(mean), duration_ms=game["durationMs"],
                paths=dict(recording=game["paths"]["aoe2rec"], export60=export))


def select(games, seed=SEED, quota=None):
    """Selección determinista por mapa y tramo de ELO, con jugadores no repetidos."""
    used = set()
    for game in games:
        if game["gameName"].split("_")[0] in PREVIOUS:
            used |= _names(game)
    pool = [(row, _names(game)) for game in games for row in [_candidate(game)] if row is not None]
    chosen, civs = [], set()
    for map_name, slots in (quota or QUOTA).items():
        for wanted in slots:
            order = sorted(BANDS, key=lambda b: abs(BANDS.index(b) - BANDS.index(wanted)))
            options = []
            for name in order:
                options = [(row, names) for row, names in pool
                           if row["map"] == map_name and row["band"] == name and not names & used
                           and row["prefix"] not in {r["prefix"] for r in chosen}]
                if options:
                    break
            if not options:
                raise ValueError(f"Sin candidatas para {map_name}.")

            def key(item):
                row = item[0]
                digest = hashlib.sha256(f"{seed}:{row['prefix']}".encode()).hexdigest()
                # En el tramo bajo manda el ELO: es lo más cercano al público objetivo que hay.
                return (row["mean_elo"] if wanted == "low" else 0, -len(set(row["civs"]) - civs), digest)

            row, names = min(options, key=key)
            chosen.append(dict(row, wanted_band=wanted))
            civs |= set(row["civs"])
            used |= names
    return chosen


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def _request(url, data=None):
    return urlopen(Request(url, data=data, headers={"User-Agent": "research-client"}), timeout=300)


def download(selection, destination):
    """Baja exactamente los dos ficheros de cada partida elegida y verifica tamaño y SHA-256."""
    paths = {}
    for row in selection:
        for kind in ("recording", "export60"):
            source = "may2026/" + row["paths"][kind].removeprefix("may2026/")
            # El índice nombra el export sin la extensión con la que se publica.
            if kind == "export60" and not source.endswith(".zip"):
                source += ".zip"
            paths[source] = (row["prefix"], kind)
    body = urlencode([("paths", p) for p in paths] + [("expand", "false")]).encode()
    with _request(f"https://huggingface.co/api/{REPOSITORY}/paths-info/{REVISION}", body) as response:
        listed = {item["path"]: item for item in json.load(response)}
    if set(listed) != set(paths):
        raise ValueError(f"La fuente no lista {len(set(paths) - set(listed))} de los ficheros elegidos.")
    total = sum(item["size"] for item in listed.values())
    if total > MAX_DOWNLOAD:
        raise ValueError(f"La selección ocupa {total} bytes, por encima del techo autorizado.")
    rows = []
    for source, (prefix, kind) in paths.items():
        item = listed[source]
        expected = (item.get("lfs") or {}).get("oid")
        target = destination / (f"aoe2rec/sage_may2026_{prefix}.aoe2record" if kind == "recording"
                                else f"export60/{prefix}/export60_parquet.zip")
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(target.name + ".part")
            url = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/{quote(source)}"
            with _request(url) as response, partial.open("wb") as stream:
                for block in iter(lambda: response.read(1 << 20), b""):
                    stream.write(block)
            partial.rename(target)
        digest = _sha256(target)
        if target.stat().st_size != item["size"] or (expected and digest != expected):
            raise ValueError(f"{prefix} {kind} no coincide con la fuente.")
        rows.append(dict(prefix=prefix, kind=kind, size=item["size"], sha256=digest, verified=bool(expected),
                         source_path=source, revision=REVISION,
                         downloaded=datetime.now().isoformat(timespec="seconds")))
    return rows


def inventory(sage, selection):
    """Build, formato y disponibilidad. Lee cabeceras y la lista de ficheros, no los eventos de referencia."""
    from zipfile import ZipFile

    from rtslab.events.parse import parse_replay
    from rtslab.ingest import initial_objects, unit_commands

    previous = {_sha256(p) for p in (sage / "aoe2rec").glob("*.aoe2record")}
    rows = []
    for row in selection:
        prefix = row["prefix"]
        recording = sage / "benchmark1" / "aoe2rec" / f"sage_may2026_{prefix}.aoe2record"
        export = sage / "benchmark1" / "export60" / prefix / "export60_parquet.zip"
        entry = {k: row[k] for k in ("prefix", "map", "civs", "elo", "mean_elo", "band", "duration_ms")}
        entry.update(recording_sha256=_sha256(recording), export60_sha256=_sha256(export))
        entry["previously_used"] = entry["recording_sha256"] in previous
        replay = parse_replay(recording)
        initial = initial_objects.read(recording)
        with ZipFile(export) as archive:
            names = archive.namelist()
            descriptor = json.loads(archive.read("descriptor.json")) if "descriptor.json" in names else {}
        metadata = descriptor.get("metadata")
        entry.update(game_build=replay["meta"].get("game_build"), usable=replay["meta"].get("usable"),
                     end_confirmed=replay["meta"].get("end_confirmed"), save_version=initial.get("save_version"),
                     initial_objects=initial.get("status"), commands=unit_commands.read(recording)["status"],
                     resolution_s=60, references=sorted(n for n in names if n.endswith(".parquet")),
                     descriptor_window_ms=metadata.get("windowMs") if isinstance(metadata, dict) else None)
        rows.append(entry)
    return rows


def _leaves(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _leaves(child, f"{path}.{key}" if path else str(key))
    else:
        yield path, value


def _verdict(path, value):
    """True/False para un veredicto aplicable, None si no lo es, y NOT_A_VERDICT en los demás campos."""
    if path.split(".")[-1] == "pass":
        return value if type(value) is bool else None
    if isinstance(value, str) and value in VERDICTS:
        return VERDICTS[value]
    return NOT_A_VERDICT


def bootstrap(items, summarize, *, resamples=RESAMPLES, seed=BOOTSTRAP_SEED) -> dict[str, Any]:
    """Remuestrea partidas enteras: sus eventos están correlacionados y no son observaciones independientes."""
    point = dict(_leaves(summarize(list(items))))
    rng, numbers, passes, failed = Random(seed), {}, {}, 0
    for _ in range(resamples):
        try:
            sample = dict(_leaves(summarize([items[rng.randrange(len(items))] for _ in items])))
        except (ValueError, ZeroDivisionError, KeyError):
            failed += 1
            continue
        for path, value in sample.items():
            verdict = _verdict(path, value)
            if verdict is not NOT_A_VERDICT:
                if verdict is not None:
                    passes.setdefault(path, []).append(verdict is True)
            elif type(value) in (int, float):
                numbers.setdefault(path, []).append(value)

    def interval(values):
        values = sorted(values)
        return [values[int(.025 * (len(values) - 1))], values[int(.975 * (len(values) - 1))]]

    return dict(n_matches=len(items), resamples=resamples, seed=seed, failed_resamples=failed,
                point={k: v for k, v in point.items()
                       if _verdict(k, v) is not NOT_A_VERDICT or type(v) in (int, float)},
                ci95={k: interval(v) for k, v in numbers.items()},
                pass_rate={k: sum(v) / len(v) for k, v in passes.items()},
                pass_evaluable={k: len(v) / resamples for k, v in passes.items()})


def _call(module, argv):
    """Ejecuta main() de un validador y devuelve el motivo del fallo, o None."""
    errors, saved = io.StringIO(), sys.argv
    sys.argv = [module.__file__, *map(str, argv)]
    try:
        with redirect_stderr(errors):
            module.main()
    except SystemExit as stop:
        if stop.code not in (None, 0):
            return errors.getvalue().strip() or f"salida {stop.code}"
    except Exception as error:  # Un formato nuevo puede romper un validador: es un resultado de cobertura.
        return f"{type(error).__name__}: {str(error)[:200]}"
    finally:
        sys.argv = saved
    return None


def _capture(module, name, keep):
    original = getattr(module, name)

    def wrapper(*args, **kwargs):
        result = original(*args, **kwargs)
        keep(args, kwargs, result)
        return result

    setattr(module, name, wrapper)
    return original


def _run_validator(label, prefixes, invoke, out):
    """Intenta todas las partidas; si falla, aísla las que no admiten el validador sin sustituirlas."""
    failures = {}
    error = invoke(prefixes, out / f"{label}.json")
    usable = list(prefixes)
    if error is not None:
        usable = []
        for prefix in prefixes:
            reason = invoke((prefix,), out / "probe" / f"{label}_{prefix}.json")
            if reason is None:
                usable.append(prefix)
            else:
                failures[prefix] = reason
        if usable and len(usable) < len(prefixes):
            error = invoke(tuple(usable), out / f"{label}.json")
    return dict(evaluated=usable if error is None else [], failures=failures, error=error)


def run(sage, catalog, out, rows):
    new = tuple(row["prefix"] for row in rows)
    bench = sage / "benchmark1"
    out.mkdir(parents=True, exist_ok=True)
    (out / "probe").mkdir(exist_ok=True)
    status, boots = {}, {}
    strata = {f"map:{m}": [r["prefix"] for r in rows if r["map"] == m] for m in sorted({r["map"] for r in rows})}
    strata.update({f"elo:{b}": [r["prefix"] for r in rows if r["band"] == b] for b in BANDS})

    def root_of(prefix):
        return bench if prefix in new else sage

    def analyze(label, captured, summarize, *, descriptive=None):
        used = [p for p in status[label]["evaluated"] if p in captured]
        if not used:
            return
        boots[label] = bootstrap([captured[p] for p in used], summarize)
        if descriptive is not None:
            boots[label]["strata"] = {
                name: dict(n_matches=len(ids), metrics=dict(_leaves(descriptive([captured[p] for p in ids]))))
                for name, group in strata.items() for ids in [[p for p in group if p in used]] if ids}

    tactical = importlib.import_module("validate_tactical_sage")
    reports = {}
    match_inputs = tactical._match_inputs
    setattr(tactical, "_match_inputs", lambda root, prefix, fine: match_inputs(root_of(prefix), prefix, fine))
    _capture(tactical, "_evaluate", lambda args, kwargs, result: reports.__setitem__(kwargs["prefix"], result))

    def run_tactical(prefixes, target):
        manifest = out / "probe" / f"manifest_{len(prefixes)}_{prefixes[0]}.json"
        if not manifest.exists():
            _write_new(manifest, dict(build=tactical.BUILD, development=[DEVELOPMENT], evaluation=list(prefixes),
                                      fine=[DEVELOPMENT], independent=True))
        return _call(tactical, [sage, target, "--manifest", manifest])

    status["tactical"] = _run_validator("tactical", new, run_tactical, out)
    analyze("tactical", reports, lambda items: tactical.summarize(items, aggregate=True, independent=True),
            descriptive=lambda items: tactical.summarize(items, independent=True))

    v1 = importlib.import_module("validate_game_state_sage")
    v2 = importlib.import_module("validate_game_state2_sage")
    original_inputs = v1._inputs
    setattr(v1, "_inputs", lambda root, prefix: original_inputs(root_of(prefix), prefix))
    for module in (v1, v2):
        setattr(module, "FINE", FINE_PREVIOUS)

    runs = {}
    _capture(v1, "_evaluate", lambda args, kwargs, result: runs.__setitem__(args[1], result[0]))

    def run_v1(prefixes, target):
        setattr(v1, "EVALUATION", tuple(prefixes))
        return _call(v1, [sage, catalog, target])

    status["game_state_v1"] = _run_validator("game_state_v1", new, run_v1, out)
    analyze("game_state_v1", runs, lambda items: v1._summarize(items, evaluation=True),
            descriptive=lambda items: v1._summarize(items, evaluation=True))

    matches, partition = {}, {}
    _capture(v2, "_evaluate", lambda args, kwargs, result: matches.__setitem__(args[1], result[0]))
    original_partition = v2._partition

    def keep_partition(items, details, fits, chosen, **kwargs):
        if kwargs.get("evaluation"):
            partition.update(details=details, fits=fits, chosen=chosen)
        return original_partition(items, details, fits, chosen, **kwargs)

    setattr(v2, "_partition", keep_partition)

    def run_v2(prefixes, target):
        setattr(v2, "EVALUATION", tuple(prefixes))
        return _call(v2, [sage, catalog, target])

    status["game_state_v2"] = _run_validator("game_state_v2", new, run_v2, out)

    def summarize_v2(items):
        return original_partition(items, partition["details"], partition["fits"], partition["chosen"],
                                  evaluation=True)["aggregate"]

    analyze("game_state_v2", matches, summarize_v2, descriptive=summarize_v2)

    for label, name, function, summary, extra in (
            ("spatial", "validate_spatial_sage", "evaluate_match", "aggregate", []),
            ("resources", "validate_resources_sage", "compare", "summarize", []),
            ("resources_catalog", "validate_resources_sage", "compare", "summarize", ["--catalog", catalog]),
            ("threat", "validate_threat_sage", "_evaluate_phase", "_phase_verdict", ["--catalog", catalog])):
        module = importlib.import_module(name)
        captured, keep, order, calls = {}, [], [], []
        listing, original = module._inputs, getattr(module, function)

        def listed(root, listing=listing, keep=keep, order=order):
            for row in listing(root):
                if row[0] in keep:
                    order.append(row[0])
                    yield row

        def record(args, kwargs, result, captured=captured, keep=keep, order=order, calls=calls):
            # Unos reciben el prefijo; otros listan primero y procesan después en el mismo orden.
            named = args and isinstance(args[0], str) and args[0] in keep
            captured[args[0] if named else order[len(calls)]] = result
            calls.append(None)

        _capture(module, function, record)
        setattr(module, "_inputs", listed)

        def invoke(prefixes, target, module=module, keep=keep, order=order, calls=calls, extra=extra):
            keep[:] = prefixes
            order.clear()
            calls.clear()
            return _call(module, ["--sage-dir", bench, "--out", target, *extra])

        status[label] = _run_validator(label, new, invoke, out)
        summarize = getattr(module, summary)
        analyze(label, captured, summarize, descriptive=None if label == "threat" else summarize)
        setattr(module, "_inputs", listing)
        setattr(module, function, original)

    return status, boots


def _clean_commit():
    def git(*args):
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout

    if git("status", "--porcelain", "--", "src", "scripts").strip():
        raise ValueError("src y scripts deben estar sin cambios: la evaluación se liga a un commit.")
    return git("rev-parse", "HEAD").strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("select", "download", "inventory", "run"))
    parser.add_argument("--sage", type=Path, default=ROOT / "data" / "external" / "sage")
    parser.add_argument("--index", type=Path, help="index.json de may2026 (solo select)")
    parser.add_argument("--catalog", type=Path, help="catálogo de esquema 4 (solo run)")
    parser.add_argument("--out", type=Path, help="carpeta nueva de resultados (solo run)")
    args = parser.parse_args(argv)
    sage = args.sage.resolve()
    bench = sage / "benchmark1"
    selection_file = bench / "selection.json"
    if args.step == "select":
        games = json.loads(args.index.read_text(encoding="utf-8"))["games"]
        _write_new(selection_file, dict(revision=REVISION, seed=SEED, index_sha256=_sha256(args.index),
                                        minutes=MINUTES, quota=QUOTA, matches=select(games)))
        return
    selection = json.loads(selection_file.read_text(encoding="utf-8"))["matches"]
    if args.step == "download":
        _write_new(bench / "download.json", download(selection, bench))
    elif args.step == "inventory":
        _write_new(sage / "benchmark_manifest.json", dict(
            name="RTS Performance Lab Benchmark Dataset", version=1, revision=REVISION,
            development=[DEVELOPMENT], regression=list(REGRESSION), independent=inventory(sage, selection),
            p1_experiments=dict(matches=[], protocol="docs/p1_protocolo.md"),
            po_cases=[dict(id="po-2026-12-13", description="Romans contra Ethiopians, propia, 35:18",
                           stored_here=False, use="desarrollo")]))
    else:
        commit = _clean_commit()
        status, boots = run(sage, args.catalog.resolve(), args.out.resolve(), selection)
        _write_new(args.out / "bootstrap.json", boots)
        rule = dict(resamples=RESAMPLES, seed=BOOTSTRAP_SEED, robust=ROBUST)
        _write_new(args.out / "run.json", dict(commit=commit, bootstrap=rule, validators=status,
                                               finished=datetime.now().isoformat(timespec="seconds")))
        for label, value in status.items():
            print(label, "evaluadas", len(value["evaluated"]), "fallos", len(value["failures"]),
                  "" if value["error"] is None else "ERROR")


if __name__ == "__main__":
    main()
