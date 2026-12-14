"""Comprueba los eventos SYNC de una partida terminada frente a sus comandos."""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis.sync_events import (
    ALGORITHM_VERSION, APPEARED, MULTIPLE, REMOVED, SINGLE, TRANSFERRED, CommandIndex, Event, detect,
)
from rtslab.ingest import header, sync_samples, unit_commands
from rtslab.ingest.sync_samples import WordSamples

EARLY_MS = 2_000
LATE_MS = 10_000


@dataclass(frozen=True)
class Replay:
    save_version: float | None = None
    reason: str | None = None
    samples: WordSamples | None = None
    commands: CommandIndex | None = None


def read_replay(path: Path, *, require_finished: bool = True) -> Replay:
    try:
        _, _, _, save_version = header.read_header(path)
    except (OSError, ValueError):
        return Replay(reason="header_read_error")
    samples, reason = sync_samples.read_words(path, require_finished=require_finished)
    if reason:
        return Replay(save_version, reason)
    if len(samples) < 2:
        return Replay(save_version, "insufficient_sync_samples")
    if any(a[0] >= b[0] for a, b in zip(samples, samples[1:])):
        return Replay(save_version, "sync_clock_unrecognized")
    commands = unit_commands.read(path)
    if commands["status"] != "ok":
        return Replay(save_version, "command_read_error")
    return Replay(save_version, samples=samples, commands=CommandIndex(commands["by_seq"].values()))


@dataclass(frozen=True)
class Check:
    kind: str
    method: str
    referenced: bool
    explicit: bool
    coherent: bool | None


def checks(events: Sequence[Event], commands: CommandIndex) -> list[Check]:
    rows = []
    for event in events:
        ident = event.object_id
        referenced = ident in commands.first
        explicit = commands.explicit.get(ident, {})
        coherent = None
        if event.kind == APPEARED and explicit:
            coherent = explicit.keys() == {event.player} and explicit[event.player][0] >= event.a_ms - EARLY_MS
        elif event.kind == REMOVED:
            coherent = commands.last.get(ident, event.b_ms) <= event.b_ms + LATE_MS
        rows.append(Check(event.kind, event.method, referenced, bool(explicit), coherent))
    return rows


def _counts(rows: Sequence[Check]) -> dict:
    tested = sum(row.coherent is not None for row in rows)
    passed = sum(row.coherent is True for row in rows)
    return dict(predictions=len(rows), tested=tested, consistent=passed,
                coherence=passed / tested if tested else None,
                never_referenced=sum(not row.referenced for row in rows),
                no_explicit_reference=sum(not row.explicit for row in rows))


def summarize_checks(rows: Sequence[Check]) -> dict:
    return {kind: {**_counts([row for row in rows if row.kind == kind]),
                   "by_method": {method: _counts([row for row in rows if row.kind == kind and row.method == method])
                                 for method in (SINGLE, MULTIPLE)}}
            for kind in (APPEARED, REMOVED, TRANSFERRED)}


def sample_counts(samples: WordSamples) -> dict:
    pairs = list(zip(samples, samples[1:]))
    return dict(samples=len(samples), intervals=len(pairs),
                player_intervals=sum(len(a.keys() & b.keys()) for (_, a), (_, b) in pairs),
                median_sync_gap_ms=median([b[0] - a[0] for a, b in pairs]) if pairs else None)


def selfcheck(replay: Replay) -> dict:
    report = dict(algorithm_version=ALGORITHM_VERSION, save_version=replay.save_version)
    if replay.samples is None or replay.commands is None:
        return dict(report, status=replay.reason or "replay_unavailable")
    events = detect(replay.samples, replay.commands)
    return dict(report, status="ok", **sample_counts(replay.samples),
                coherence=summarize_checks(checks(events, replay.commands)))


def print_json(report: dict) -> None:
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="validate_sync_selfcheck.py", description=__doc__)
    parser.add_argument("recording", type=Path, nargs="?")
    args, unknown = parser.parse_known_args(argv)
    if args.recording is None or unknown:
        print_json(dict(status="invalid_arguments", save_version=None))
        return 2
    report = selfcheck(read_replay(args.recording))
    print_json(report)
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
