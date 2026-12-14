"""Evalúa los eventos SYNC de partidas públicas de SAGE con exports de 1 s."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from hashlib import file_digest, sha256
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from platform import python_version
import re
from statistics import median
import sys
from typing import Any
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(1, str(Path(__file__).resolve().parent))

from rtslab.analysis.sync_events import (
    ALGORITHM_VERSION, APPEARED, MULTIPLE, REMOVED, SINGLE, CommandIndex, Event, detect,
)

if __package__:
    from .validate_sync_selfcheck import Check, checks, print_json, read_replay, sample_counts, summarize_checks
else:
    from validate_sync_selfcheck import Check, checks, print_json, read_replay, sample_counts, summarize_checks

DEVELOPMENT = ("01328", "01864", "02280")
WINDOW = "sage:windowId"
CREATION = "sage:creationTime"
DELETION = "sage:deletionTime"
ENTITY_COLUMNS = [WINDOW, CREATION, DELETION, "id", "masterId", "ownerId", "state", "type"]
WORLD_COLUMNS = [WINDOW, "time"]
TOLERANCE_MS = 2_000
CLASSES = {70: "units", 80: "buildings"}
THRESHOLDS = {
    APPEARED: {"precision": 0.95, "coverage": 0.50, "coherence": 0.95},
    REMOVED: {"precision": 0.90, "coherence": 0.95},
}
ERRORS = ("ephemeral_or_other_object", "wrong_owner", "outside_time_window", "no_reference_event", "nonexistent_id")
Row = dict[str, Any]


@dataclass(frozen=True)
class TruthEvent:
    kind: str
    player: int
    ident: int
    time: int
    type: int


@dataclass(frozen=True)
class Reference:
    types: dict[int, int]
    by_id: dict[int, list[TruthEvent]]
    first_window_ms: int
    last_window_ms: int


def reference_from_rows(world: Iterable[Row], entities: Iterable[Row]) -> Reference:
    times: dict[int, int] = {}
    for row in world:
        window, time = row[WINDOW], row["time"]
        if window is None or time is None or window in times:
            raise ValueError("invalid_world_window")
        times[window] = time
    if not times:
        raise ValueError("no_world_windows")

    first: dict[int, tuple[tuple[int, int], int, int]] = {}
    creation: dict[int, int] = {}
    entries: dict[int, set[TruthEvent]] = defaultdict(set)
    # Última foto en la que cada unidad o edificio pertenecía a un jugador.
    held: dict[int, tuple[tuple[int, int], int, int, int | None]] = {}
    for row in entities:
        ident, window, owner, kind = row["id"], row[WINDOW], row["ownerId"], row["type"]
        if ident is None or window not in times or kind is None:
            raise ValueError("invalid_entity_row")
        owner = owner if owner is not None else 0
        key = (times[window], window)
        if ident not in first or key < first[ident][0]:
            first[ident] = key, owner, kind
        elif key == first[ident][0] and (owner, kind) != first[ident][1:]:
            raise ValueError("ambiguous_first_sighting")
        born, gone = row[CREATION], row[DELETION]
        if born is not None and creation.setdefault(ident, born) != born:
            raise ValueError("inconsistent_creation_time")
        if kind in CLASSES and 1 <= owner <= 8 and (ident not in held or key >= held[ident][0]):
            held[ident] = key, owner, kind, gone

    # Al morir, una unidad pasa a Gaia (dueño 0) y el cuerpo se borra mucho después: la baja es el fin
    # de la posesión. Los edificios se borran sin cambiar de dueño.
    ordered = sorted(set(times.values()))
    for ident, ((time, _), owner, kind, gone) in held.items():
        if gone is None:
            following = bisect_right(ordered, time)
            if following == len(ordered):
                continue
            gone = ordered[following]
        entries[ident].add(TruthEvent(REMOVED, owner, ident, gone, kind))

    for ident, (_, owner, kind) in first.items():
        if ident in creation and kind in CLASSES:
            entries[ident].add(TruthEvent(APPEARED, owner, ident, creation[ident], kind))
    by_id = {ident: sorted(events, key=lambda event: (event.time, event.kind, event.player, event.type))
             for ident, events in entries.items()}
    return Reference({ident: kind for ident, (_, _, kind) in first.items()}, by_id,
                     min(times.values()), max(times.values()))


def read_reference(path: Path) -> tuple[Reference, dict[str, str]]:
    import pyarrow.parquet as pq

    hashes = {}
    with ZipFile(path) as archive:
        world_bytes = archive.read("world.parquet")
        hashes["world"] = sha256(world_bytes).hexdigest()
        world_file = pq.ParquetFile(BytesIO(world_bytes))
        if not set(WORLD_COLUMNS) <= set(world_file.schema_arrow.names):
            raise ValueError("missing_world_columns")
        world = world_file.read(columns=WORLD_COLUMNS).to_pylist()
        entities_bytes = archive.read("entities.parquet")
        hashes["entities"] = sha256(entities_bytes).hexdigest()
        entities_file = pq.ParquetFile(BytesIO(entities_bytes))
        if not set(ENTITY_COLUMNS) <= set(entities_file.schema_arrow.names):
            raise ValueError("missing_entity_columns")
        entities = entities_file.iter_batches(columns=ENTITY_COLUMNS)
        return reference_from_rows(world, (row for batch in entities for row in batch.to_pylist())), hashes


@dataclass(frozen=True)
class Judgement:
    event: Event
    object_class: str
    match: TruthEvent | None = None
    error: str | None = None


@dataclass(frozen=True)
class Evaluation:
    truth: set[TruthEvent]
    predictions: list[Judgement]
    lead_ms: dict[TruthEvent, int | None]
    checks: list[Check]


def _judge(event: Event, reference: Reference, truth: set[TruthEvent]) -> Judgement:
    ident = event.object_id
    if ident not in reference.types:
        return Judgement(event, "unclassified", error="nonexistent_id")
    candidates = [row for row in reference.by_id.get(ident, ()) if row.kind == event.kind]
    owned = [row for row in candidates if row.player == event.player]
    matched = [row for row in owned if row in truth and event.a_ms - TOLERANCE_MS < row.time <= event.b_ms + TOLERANCE_MS]
    if matched:
        actual = min(matched, key=lambda row: (abs(2 * row.time - event.a_ms - event.b_ms), row.time, row.type))
        return Judgement(event, CLASSES[actual.type], match=actual)
    relevant = owned or candidates
    kind = relevant[0].type if relevant else reference.types[ident]
    object_class = CLASSES.get(kind, "unclassified")
    if kind not in CLASSES:
        error = "ephemeral_or_other_object"
    elif owned:
        error = "outside_time_window"
    elif candidates:
        error = "wrong_owner"
    else:
        error = "no_reference_event"
    return Judgement(event, object_class, error=error)


def evaluate(events: Sequence[Event], reference: Reference, first: int, last: int, commands: CommandIndex) -> Evaluation:
    truth = {row for group in reference.by_id.values() for row in group
             if 1 <= row.player <= 8 and first < row.time <= last}
    predictions = [_judge(event, reference, truth) for event in events if event.kind in THRESHOLDS]
    lead: dict[TruthEvent, int | None] = {}
    for row in sorted(predictions, key=lambda row: row.event.b_ms):
        if row.match is not None and row.event.kind == APPEARED:
            command_time = commands.first.get(row.event.object_id)
            lead.setdefault(row.match, command_time - row.event.b_ms if command_time is not None else None)
    return Evaluation(truth, predictions, lead, checks(events, commands))


def _score(games: Sequence[Evaluation], kind: str, object_class: str | None = None,
           method: str | None = None) -> dict:
    predicted = correct = reference = covered = 0
    errors: Counter[str] = Counter()
    for game in games:
        rows = [row for row in game.predictions if row.event.kind == kind
                and (object_class is None or row.object_class == object_class)
                and (method is None or row.event.method == method)]
        predicted += len(rows)
        matches = [row.match for row in rows if row.match is not None]
        correct += len(matches)
        covered += len(set(matches))
        reference += sum(row.kind == kind and (object_class is None or CLASSES[row.type] == object_class)
                         for row in game.truth)
        errors.update(row.error for row in rows if row.error is not None)
    return dict(predictions=predicted, correct=correct, reference=reference, covered=covered,
                precision=correct / predicted if predicted else None,
                coverage=covered / reference if reference else None,
                errors={error: errors[error] for error in ERRORS})


def summarize(games: Sequence[Evaluation]) -> dict:
    classes = (*CLASSES.values(), "unclassified")
    methods = (SINGLE, MULTIPLE)
    scores = {}
    for kind in THRESHOLDS:
        scores[kind] = dict(_score(games, kind),
                            by_class={name: _score(games, kind, name) for name in classes},
                            by_method={method: dict(_score(games, kind, method=method), by_class={
                                name: _score(games, kind, name, method) for name in classes}) for method in methods})
    leads = [value for game in games for value in game.lead_ms.values()]
    linked = [value for value in leads if value is not None]
    return dict(scores=scores, coherence=summarize_checks([row for game in games for row in game.checks]),
                game_state_complement=dict(correct_distinct=len(leads), referenced=len(linked),
                                           never_referenced=len(leads) - len(linked),
                                           median_lead_seconds=median(linked) / 1000 if linked else None))


def gates(summary: dict, complete: bool) -> dict:
    reports = {}
    for kind, thresholds in THRESHOLDS.items():
        actual = dict(summary["scores"][kind], coherence=summary["coherence"][kind]["coherence"])
        criteria = {name: dict(value=actual[name], threshold=limit,
                               passed=actual[name] >= limit if complete and actual[name] is not None else None)
                    for name, limit in thresholds.items()}
        passed = [test["passed"] for test in criteria.values()]
        status = "rejected" if False in passed else "not_evaluated" if None in passed else "approved"
        reports[kind] = dict(status=status, criteria=criteria)
    return reports


def _public_input(path: Path, root: Path) -> Path:
    target = path.resolve()
    if not target.is_relative_to(root):
        raise ValueError("input_outside_sage_folder")
    for parent in target.parents:
        if parent.name.lower() == "data" and (parent.parent / ".git").exists():
            if not target.is_relative_to(parent / "external"):
                raise ValueError("private_input")
    return target


def run(folder: Path, prefixes: Sequence[str]) -> dict:
    games = {}
    evaluated = []
    for prefix in sorted(set(prefixes)):
        if not re.fullmatch(r"[0-9]{3,6}", prefix):
            raise ValueError("invalid_prefix")
        game: dict[str, Any] = {"development_sample": prefix in DEVELOPMENT}
        games[prefix] = game
        try:
            recording = _public_input(folder / "aoe2rec" / f"sage_may2026_{prefix}.aoe2record", folder)
            archive = _public_input(folder / "export1s" / prefix / "export1s_parquet.zip", folder)
            # Los exports publicados ya cubren la partida: no se exige el postgame de la grabación.
            replay = read_replay(recording, require_finished=False)
            game["save_version"] = replay.save_version
            if replay.samples is None or replay.commands is None:
                game["status"] = replay.reason
                continue
            reference, hashes = read_reference(archive)
            if not reference.types:
                game["status"] = "no_reference_entities"
                continue
            with recording.open("rb") as stream:
                hashes["recording"] = file_digest(stream, "sha256").hexdigest()
        except ImportError:
            game["status"] = "parquet_reader_unavailable"
            continue
        except (BadZipFile, OSError, ValueError, KeyError):
            game["status"] = "reference_or_input_error"
            continue
        first, last = replay.samples[0][0], replay.samples[-1][0]
        events = detect(replay.samples, replay.commands)
        result = evaluate(events, reference, first, last, replay.commands)
        evaluated.append(result)
        game.update(status="ok", inputs_sha256=hashes, **sample_counts(replay.samples),
                    window_ms=[first, last], reference_world_ms=[reference.first_window_ms, reference.last_window_ms],
                    **summarize([result]))
    complete = bool(games) and len(evaluated) == len(games)
    summary = summarize(evaluated)
    versions = dict(python=python_version(), mgz=version("mgz"), algorithm=ALGORITHM_VERSION)
    if evaluated:
        versions["pyarrow"] = version("pyarrow")
    return dict(status="ok" if complete else "incomplete", versions=versions, tolerance_ms=TOLERANCE_MS,
                games=games, aggregate=summary, thresholds=gates(summary, complete))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="validate_sync_sage.py", description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("prefixes", nargs="*")
    args, unknown = parser.parse_known_args(argv)
    if args.folder is None or unknown or any(not re.fullmatch(r"[0-9]{3,6}", prefix) for prefix in args.prefixes):
        print_json(dict(status="invalid_arguments"))
        return 2
    report = run(args.folder.resolve(), args.prefixes or DEVELOPMENT)
    print_json(report)
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
