import hmac
import json
import secrets
import sqlite3
import zlib
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import chain, groupby
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol
from uuid import uuid4

from pydantic import ValidationError
from rtslab.knowledge.catalog import load as load_catalog

from .catalogs import checks_catalog, engine_catalog, name_build, uses_catalog
from .engine_schemas import Engine, EngineOutput, Failure, Reason as EngineReason, ResultStatus, Start
from .errors import ApiError
from .history import HistoryFile, HistoryGame, HistoryPage, HistorySummary
from .history_schema import HISTORY_SCHEMA
from .identity import participant_hash, profile_view, resolve_identity
from .names import named_event
from .schemas import (
    BuildEvent, BuildPage, ChildAnalysis, Error, Identity, INVESTMENT_ORDER, InvestmentOrder, JobStatus, Profile, StoredAnalysis,
    UploadResult, metric,
)
from .transport import MAX_ENGINE_PAYLOAD
from .version import EngineIdentity, engine_identities

SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (
    match_id TEXT NOT NULL,
    sha TEXT NOT NULL,
    signature TEXT NOT NULL,
    result_json TEXT NOT NULL,
    owner_id TEXT NULL,
    PRIMARY KEY (match_id, signature),
    UNIQUE (sha, signature)
);
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    sha TEXT NOT NULL,
    signature TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'done', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    match_id TEXT NULL,
    error_json TEXT NULL,
    created_at TEXT NOT NULL,
    finished_at TEXT NULL,
    owner_id TEXT NULL
);
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs (status, created_at);
CREATE INDEX IF NOT EXISTS jobs_digest ON jobs (sha, signature, status);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS participants (
    match_id TEXT NOT NULL,
    number INTEGER NOT NULL,
    id_hash TEXT NOT NULL,
    name TEXT NULL,
    PRIMARY KEY (match_id, number)
);
CREATE TABLE IF NOT EXISTS identity_overrides (
    match_id TEXT PRIMARY KEY,
    player INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS build_order (
    match_id TEXT NOT NULL,
    signature TEXT NOT NULL,
    position INTEGER NOT NULL,
    player INTEGER NOT NULL,
    row_json TEXT NOT NULL,
    PRIMARY KEY (match_id, signature, position),
    FOREIGN KEY (match_id, signature) REFERENCES matches (match_id, signature)
);
CREATE INDEX IF NOT EXISTS build_order_player ON build_order (match_id, signature, player, position);
CREATE TABLE IF NOT EXISTS investment_orders (
    match_id TEXT NOT NULL,
    signature TEXT NOT NULL,
    position INTEGER NOT NULL,
    player INTEGER NOT NULL,
    row_json TEXT NOT NULL,
    PRIMARY KEY (match_id, signature, position),
    FOREIGN KEY (match_id, signature) REFERENCES matches (match_id, signature)
);
CREATE INDEX IF NOT EXISTS investment_orders_player ON investment_orders (match_id, signature, player, position);
CREATE TABLE IF NOT EXISTS engine_results (
    match_id TEXT NOT NULL,
    engine TEXT NOT NULL,
    engine_version INTEGER NOT NULL,
    configuration TEXT NOT NULL,
    payload_version INTEGER NOT NULL,
    build INTEGER NULL,
    save_version REAL NULL,
    catalog_id TEXT NULL,
    start TEXT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok', 'unsupported', 'failed')),
    reason TEXT NULL,
    payload BLOB NULL,
    payload_bytes INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (match_id, engine)
);
"""

DELETE_MATCH_DETAILS = """
CREATE TRIGGER delete_match_details BEFORE DELETE ON matches BEGIN
    DELETE FROM build_order WHERE match_id = OLD.match_id AND signature = OLD.signature;
    DELETE FROM investment_orders WHERE match_id = OLD.match_id AND signature = OLD.signature;
    DELETE FROM participants WHERE match_id = OLD.match_id
        AND NOT EXISTS (SELECT 1 FROM matches WHERE match_id = OLD.match_id AND signature <> OLD.signature);
    DELETE FROM identity_overrides WHERE match_id = OLD.match_id
        AND NOT EXISTS (SELECT 1 FROM matches WHERE match_id = OLD.match_id AND signature <> OLD.signature);
    DELETE FROM engine_results WHERE match_id = OLD.match_id
        AND NOT EXISTS (SELECT 1 FROM matches WHERE match_id = OLD.match_id AND signature <> OLD.signature);
    DELETE FROM engine_results_history WHERE match_id = OLD.match_id
        AND NOT EXISTS (SELECT 1 FROM matches WHERE match_id = OLD.match_id AND signature <> OLD.signature);
    DELETE FROM recordings WHERE sha = OLD.sha
        AND NOT EXISTS (SELECT 1 FROM matches WHERE sha = OLD.sha AND signature <> OLD.signature);
    DELETE FROM games WHERE NOT EXISTS (SELECT 1 FROM recordings WHERE recordings.game_id = games.game_id);
END;
"""

IDENTITY_VERSION = 2  # 2: identificador de partida activo en save 68.9
ReportData = tuple[StoredAnalysis, Identity, list[BuildEvent], list[InvestmentOrder]]


@dataclass(frozen=True)
class Work:
    job_id: str
    sha: str
    signature: str
    attempts: int
    played_at: str | None = None
    identity_only: bool = False
    created_at: str | None = None


@dataclass(frozen=True)
class HistoryRecording:
    file: HistoryFile
    summary: HistorySummary
    identity: Identity
    hashes: dict[int, str] = field(repr=False)


@dataclass(frozen=True)
class PerformanceHistory:
    game: HistoryGame
    person: str | None = field(repr=False)
    name: str | None = field(repr=False)


@dataclass(frozen=True)
class EngineRecord:
    identity: EngineIdentity
    status: ResultStatus
    reason: EngineReason | None
    build: int | None
    save_version: float | None
    catalog_id: str | None
    start: Start | None
    payload: bytes | None
    payload_bytes: int


def engine_build(analysis: StoredAnalysis) -> tuple[int | None, float | None]:
    build = analysis.header.game_build.value
    save = analysis.header.save_version.value
    return (build if type(build) is int else None, float(save) if isinstance(save, (int, float)) else None)


class Repository(Protocol):
    def pending_job_ids(self) -> set[str]: ...

    def create_job(self, job_id: str, sha: str, signature: str, *, engines: bool = False,
                   played_at: str | None = None) -> UploadResult: ...
    def get_job(self, job_id: str) -> JobStatus | None: ...
    def claim_next(self) -> Work | None: ...
    def finish_job(self, job_id: str, *, match_id: str | None = None, error: Error | None = None): ...
    def retry_job(self, job_id: str): ...
    def save_match(self, work: Work, result: ChildAnalysis) -> str: ...
    def refresh_recording_identity(self, work: Work, match_id: str, result: ChildAnalysis | None) -> None: ...
    def get_history(self, signature: str, offset: int, limit: int) -> HistoryPage: ...
    def get_performance_history(self, signature: str, excluded: frozenset[str]
                                ) -> tuple[list[PerformanceHistory], str | None]: ...
    def get_analysis(self, match_id: str, signature: str) -> StoredAnalysis | None: ...
    def pending_engines(self, match_id: str) -> list[Engine]: ...
    def save_engine_result(self, match_id: str, engine: Engine, analysis: StoredAnalysis,
                           result: EngineOutput | Failure) -> None: ...
    def get_engine_result(self, match_id: str, signature: str, engine: Engine
                          ) -> tuple[StoredAnalysis, EngineRecord | None]: ...
    def get_match(self, match_id: str, signature: str) -> tuple[StoredAnalysis, Identity] | None: ...
    def get_report_data(self, match_id: str, signature: str) -> ReportData | None: ...
    def get_build_order(self, match_id: str, signature: str, player: int | None, offset: int, limit: int) -> BuildPage: ...
    def get_profile(self) -> Profile: ...
    def set_profile(self, profile_id: str | None) -> Profile: ...
    def set_identity(self, match_id: str, signature: str, player: int | None) -> Identity: ...
    def remember_profile(self, match_id: str, signature: str, player: int) -> Identity: ...
    def find_match(self, sha: str, signature: str) -> str | None: ...
    def recover(self, uploads: Path, signature: str, *, engines: bool = False) -> set[str]: ...


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteRepository:
    def __init__(self, path: Path, *, catalog_dir: Path | None = None):
        self.path = path
        self.catalog_dir = catalog_dir
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            migrations = (self._migrate_history,)
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(migrations):
                raise RuntimeError("La base usa una versión de esquema más reciente.")
            if version < len(migrations):
                self._backup_before_migration(db, version)
            for target, migrate in enumerate(migrations[version:], start=version + 1):
                migrate(db)
                db.execute(f"PRAGMA user_version = {target}")

    def _backup_before_migration(self, db: sqlite3.Connection, version: int) -> None:
        backup = self.path.with_name(f"{self.path.name}.v{version}.bak")
        if backup.exists():
            return
        tables = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        for row in tables:
            quoted_name = row["name"].replace('"', '""')
            if db.execute(f'SELECT 1 FROM "{quoted_name}" LIMIT 1').fetchone() is not None:
                break
        else:
            return
        # Otra conexión lee la última versión confirmada bajo el bloqueo de migración.
        with TemporaryDirectory(dir=self.path.parent) as folder:
            temp = Path(folder) / "backup.sqlite3"
            with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(temp)) as destination:
                source.backup(destination)
            temp.rename(backup)  # sin enlaces duros: no todos los sistemas de archivos los admiten

    @staticmethod
    def _run_schema(db: sqlite3.Connection, script: str) -> None:
        # executescript confirmaría por adelantado la transacción de migración.
        statement = ""
        for line in script.splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                db.execute(statement)
                statement = ""

    def _migrate_history(self, db: sqlite3.Connection) -> None:
        self._run_schema(db, SCHEMA)
        if "name" not in {row["name"] for row in db.execute("PRAGMA table_info(participants)")}:
            db.execute("ALTER TABLE participants ADD COLUMN name TEXT")
        db.execute("INSERT INTO settings (key, value) VALUES ('participant_salt', ?) ON CONFLICT (key) DO NOTHING",
                   (secrets.token_hex(32),))
        self._run_schema(db, HISTORY_SCHEMA)
        db.execute("DROP TRIGGER IF EXISTS delete_match_details")
        db.execute(DELETE_MATCH_DETAILS)
        self._backfill_recordings(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA secure_delete = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def pending_job_ids(self) -> set[str]:
        with self.connect() as db:
            return {row[0] for row in db.execute("SELECT job_id FROM jobs WHERE status IN ('queued', 'running')")}

    def create_job(self, job_id: str, sha: str, signature: str, *, engines: bool = False,
                   played_at: str | None = None) -> UploadResult:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            match = db.execute("""
                SELECT matches.match_id, COALESCE(recordings.identity_version, 0) AS identity_version
                FROM matches LEFT JOIN recordings USING (sha) WHERE matches.sha = ? AND signature = ?
                """, (sha, signature)).fetchone()
            identity_only = match is not None and match["identity_version"] < IDENTITY_VERSION
            if match and not identity_only and (not engines or not self._pending_engines(db, match["match_id"])):
                return UploadResult(job_id=None, status="done", match_id=match["match_id"], duplicate=True)
            active = db.execute(
                "SELECT job_id FROM jobs WHERE sha = ? AND signature = ? AND status IN ('queued', 'running')",
                (sha, signature)).fetchone()
            if active:
                return UploadResult(job_id=active["job_id"], status="queued", match_id=None, duplicate=False)
            db.execute("""
                INSERT INTO jobs (job_id, sha, signature, status, created_at, played_at, identity_only)
                VALUES (?, ?, ?, 'queued', ?, ?, ?)
                """, (job_id, sha, signature, utc_now(), played_at, identity_only))
            return UploadResult(job_id=job_id, status="queued", match_id=None, duplicate=False)

    def get_job(self, job_id: str) -> JobStatus | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT job_id, status, match_id, error_json, created_at, finished_at FROM jobs WHERE job_id = ?",
                (job_id,)).fetchone()
        if row is None:
            return None
        data = dict(row)
        error = data.pop("error_json")
        return JobStatus(**data, error=Error.model_validate_json(error) if error else None)

    def claim_next(self) -> Work | None:
        with self.connect() as db:
            row = db.execute("""
                UPDATE jobs SET status = 'running', attempts = attempts + 1
                WHERE job_id = (SELECT job_id FROM jobs WHERE status = 'queued' ORDER BY created_at, job_id LIMIT 1)
                RETURNING job_id, sha, signature, attempts, played_at, identity_only, created_at
                """).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["identity_only"] = bool(data["identity_only"])
        return Work(**data)

    def finish_job(self, job_id: str, *, match_id: str | None = None, error: Error | None = None):
        if (match_id is None) == (error is None):
            raise ValueError("El trabajo requiere un resultado o un error.")
        with self.connect() as db:
            db.execute("""
                UPDATE jobs SET status = ?, match_id = ?, error_json = ?, finished_at = ?
                WHERE job_id = ? AND status = 'running'
                """, ("failed" if error else "done", match_id, error.model_dump_json() if error else None,
                      utc_now(), job_id))

    def retry_job(self, job_id: str):
        with self.connect() as db:
            db.execute("UPDATE jobs SET status = 'queued' WHERE job_id = ? AND status = 'running'", (job_id,))

    def save_match(self, work: Work, result: ChildAnalysis) -> str:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT match_id FROM recordings WHERE sha = ?", (work.sha,)).fetchone()
            match_id = existing["match_id"] if existing else work.sha[:32]
            inserted = db.execute("""
                INSERT INTO matches (match_id, sha, signature, result_json) VALUES (?, ?, ?, ?)
                ON CONFLICT (sha, signature) DO NOTHING
                """, (match_id, work.sha, work.signature,
                      result.analysis.model_dump_json(exclude={"players": {"__all__": {"name"}}}))).rowcount
            if inserted:
                salt = self._salt(db)
                db.execute("DELETE FROM participants WHERE match_id = ?", (match_id,))
                db.executemany("INSERT INTO participants (match_id, number, id_hash, name) VALUES (?, ?, ?, ?)", (
                    (match_id, entry.number, participant_hash(salt, entry.profile_id) if entry.profile_id else "",
                     entry.name) for entry in result.participants
                ))
                db.executemany("""
                    INSERT INTO build_order (match_id, signature, position, player, row_json)
                    VALUES (?, ?, ?, ?, ?)
                    """, ((match_id, work.signature, i, row.player, row.model_dump_json())
                          for i, row in enumerate(result.build_order)))
                db.executemany("""
                    INSERT INTO investment_orders (match_id, signature, position, player, row_json)
                    VALUES (?, ?, ?, ?, ?)
                    """, ((match_id, work.signature, i, row.player, row.model_dump_json())
                          for i, row in enumerate(result.investment_orders)))
                self._save_recording(db, work, match_id, result)
        return match_id

    @staticmethod
    def _new_game(db: sqlite3.Connection, key: tuple[str | None, int | None, str | None]) -> str:
        game_id = uuid4().hex
        db.execute("INSERT INTO games (game_id, identifier_hash, build, participants_fingerprint) VALUES (?, ?, ?, ?)",
                   (game_id, *key))
        return game_id

    @staticmethod
    def _perspective(analysis: StoredAnalysis) -> int | None:
        owner = analysis.header.owner
        return owner if analysis.header.header_validated and owner in {p.number for p in analysis.players} else None

    def _backfill_recordings(self, db: sqlite3.Connection) -> None:
        # rowid conserva el orden de inserción del esquema previo. Se omiten análisis ilegibles.
        rows = db.execute("""
            SELECT sha, match_id, signature, result_json,
                   (SELECT min(created_at) FROM jobs WHERE jobs.sha = matches.sha) AS imported_at
            FROM matches ORDER BY sha, rowid DESC
            """)
        for sha, versions in groupby(rows, key=lambda row: row["sha"]):
            latest = next(versions)
            game_id = self._new_game(db, (None, None, None))
            db.execute("INSERT INTO recordings (sha, match_id, game_id, imported_at) VALUES (?, ?, ?, ?)",
                       (sha, latest["match_id"], game_id, latest["imported_at"] or utc_now()))
            for row in chain((latest,), versions):
                try:
                    analysis = StoredAnalysis.model_validate_json(row["result_json"])
                except ValidationError:
                    continue
                summary = HistorySummary.from_analysis(analysis)
                db.execute("UPDATE recordings SET analysis_signature = ?, summary_json = ?, player = ? WHERE sha = ?",
                           (row["signature"], summary.model_dump_json(), self._perspective(analysis), sha))
                db.execute("UPDATE games SET build = ? WHERE game_id = ?", (engine_build(analysis)[0], game_id))
                break

    def _recording_key(self, db: sqlite3.Connection,
                       result: ChildAnalysis) -> tuple[str | None, int | None, str | None]:
        salt = self._salt(db)
        build, _ = engine_build(result.analysis)
        hashes = {entry.number: participant_hash(salt, entry.profile_id)
                  for entry in result.participants if entry.profile_id}
        complete = (bool(hashes) and hashes.keys() == {p.number for p in result.analysis.players}
                    and len(set(hashes.values())) == len(hashes))
        fingerprint = (hmac.digest(salt, b"participants:" + "".join(sorted(hashes.values())).encode("ascii"),
                                   "sha256").hex() if complete else None)
        identifier = result.game_identifier
        digest = (hmac.digest(salt, b"game:" + bytes.fromhex(identifier), "sha256").hex()
                  if identifier is not None else None)
        return digest, build if build and build > 0 else None, fingerprint

    def _save_recording(self, db: sqlite3.Connection, work: Work, match_id: str, result: ChildAnalysis) -> None:
        previous = db.execute("""
            SELECT recordings.game_id, identifier_hash, build, participants_fingerprint
            FROM recordings JOIN games USING (game_id) WHERE recordings.sha = ?
            """, (work.sha,)).fetchone()
        key = self._recording_key(db, result)
        grouped = (db.execute("""
            SELECT game_id FROM games WHERE identifier_hash = ? AND build = ? AND participants_fingerprint = ?
            """, key).fetchone() if None not in key else None)
        if grouped:
            game_id = grouped["game_id"]
        elif previous and tuple(previous)[1:] == key:
            game_id = previous["game_id"]
        else:
            game_id = self._new_game(db, key)

        db.execute("""
            INSERT INTO recordings (sha, match_id, game_id, player, played_at, played_at_source, imported_at,
                                    analysis_signature, summary_json, identity_version)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (sha) DO UPDATE SET
                game_id = excluded.game_id, player = excluded.player,
                played_at = COALESCE(recordings.played_at, excluded.played_at),
                played_at_source = COALESCE(recordings.played_at_source, excluded.played_at_source),
                analysis_signature = CASE WHEN ? THEN COALESCE(recordings.analysis_signature, excluded.analysis_signature)
                                          ELSE excluded.analysis_signature END,
                summary_json = CASE WHEN ? THEN COALESCE(recordings.summary_json, excluded.summary_json)
                                    ELSE excluded.summary_json END,
                identity_version = excluded.identity_version
            """, (work.sha, match_id, game_id, self._perspective(result.analysis), work.played_at,
                  "file_name" if work.played_at else None, work.created_at or utc_now(), work.signature,
                  HistorySummary.from_analysis(result.analysis).model_dump_json(), IDENTITY_VERSION,
                  work.identity_only, work.identity_only))
        if previous and game_id != previous["game_id"]:
            db.execute("DELETE FROM games WHERE game_id = ? AND NOT EXISTS "
                       "(SELECT 1 FROM recordings WHERE game_id = ?)", (previous["game_id"], previous["game_id"]))

    def refresh_recording_identity(self, work: Work, match_id: str, result: ChildAnalysis | None) -> None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM recordings WHERE sha = ?", (work.sha,)).fetchone()
            if existing and existing["identity_version"] >= IDENTITY_VERSION:
                return
            if result is not None:
                self._save_recording(db, work, match_id, result)
            else:
                if existing is None:
                    game_id = self._new_game(db, (None, None, None))
                    db.execute("INSERT INTO recordings (sha, match_id, game_id, imported_at) VALUES (?, ?, ?, ?)",
                               (work.sha, match_id, game_id, work.created_at or utc_now()))
                db.execute("""
                    UPDATE recordings SET identity_version = ?, played_at = COALESCE(played_at, ?),
                        played_at_source = COALESCE(played_at_source, ?) WHERE sha = ?
                    """, (IDENTITY_VERSION, work.played_at, "file_name" if work.played_at else None, work.sha))

    def get_history(self, signature: str, offset: int, limit: int) -> HistoryPage:
        with self.connect() as db:
            db.execute("BEGIN")
            games = [self._history_game(db, group, signature).game for group in self._history_groups(db)]
        games.sort(key=lambda game: (game.played_at or "", game.files[0].imported_at), reverse=True)
        totals = Counter(game.result for game in games)
        return HistoryPage(total=len(games), wins=totals["win"], losses=totals["loss"], unknown=totals["unknown"],
                           offset=offset, limit=limit, games=games[offset:offset + limit])

    @staticmethod
    def _history_groups(db: sqlite3.Connection):
        rows = db.execute("SELECT * FROM recordings ORDER BY game_id, imported_at DESC, match_id")
        for _, recordings in groupby(rows, key=lambda row: row["game_id"]):
            yield list(recordings)

    def get_performance_history(self, signature: str, excluded: frozenset[str] = frozenset()
                                ) -> tuple[list[PerformanceHistory], str | None]:
        with self.connect() as db:
            db.execute("BEGIN")
            profile = self._profile_digest(db)
            games = [self._history_game(db, group, signature, include_name=True)
                     for group in self._history_groups(db)
                     if not any(row["match_id"] in excluded for row in group)]
        return games, profile

    def _history_game(self, db: sqlite3.Connection, rows: list[sqlite3.Row], signature: str,
                      *, include_name: bool = False) -> PerformanceHistory:
        recordings = []
        for row in rows:
            match_id = row["match_id"]
            file = HistoryFile(match_id=match_id, player=row["player"], imported_at=row["imported_at"],
                               analysis="current" if row["analysis_signature"] == signature else "outdated")
            summary = (HistorySummary.model_validate_json(row["summary_json"]) if row["summary_json"] is not None
                       else HistorySummary.empty())
            hashes = {r["number"]: r["id_hash"] for r in db.execute(
                "SELECT number, id_hash FROM participants WHERE match_id = ? AND id_hash <> ''", (match_id,))}
            recordings.append(HistoryRecording(file, summary, self._identity(db, match_id, file.player), hashes))

        priority = {"manual": 3, "profile": 2, "recorder": 1, "unknown": 0}
        identified = max(recordings, key=lambda rec: priority[rec.identity.state])
        person = identified.hashes.get(identified.identity.me) if identified.identity.me is not None else None
        players = []
        for rec in recordings:
            if rec is identified or person is None:
                players.append(rec.identity.me if rec is identified or identified.identity.state == "recorder" else None)
            else:
                matches = [number for number, digest in rec.hashes.items() if digest == person]
                players.append(matches[0] if len(matches) == 1 else None)
        index = next((i for i, (rec, me) in enumerate(zip(recordings, players))
                      if me is not None and rec.file.player == me), 0)
        summary = recordings[index].summary
        me = players[index]
        player = summary.players.get(me) if me is not None else None
        result = summary.outcome(me)
        date = rows[index]["played_at"] or next((row["played_at"] for row in rows if row["played_at"]), None)
        game = HistoryGame(
            played_at=date, played_at_source="file_name" if date else None,
            map=summary.map, mode=summary.mode, duration_s=summary.duration_s, build=summary.build,
            me=me, my_civ=player.civ if player else metric(None), rating=player.rating if player else metric(None),
            opponent_civs=([p.civ for number, p in summary.players.items() if number != me]
                           if player and summary.duel else None),
            result=result, result_evidence="unknown" if result == "unknown" else "reconstructed",
            files=[recording.file for recording in recordings],
        )
        person = recordings[index].hashes.get(me) if me is not None else None
        name = None
        if include_name and person is not None:
            for recording in chain((recordings[index],), recordings[:index], recordings[index + 1:]):
                entry = db.execute("""
                    SELECT name FROM participants WHERE match_id = ? AND id_hash = ? AND name <> ''
                    ORDER BY number LIMIT 1
                    """, (recording.file.match_id, person)).fetchone()
                if entry is not None:
                    name = entry["name"]
                    break
        return PerformanceHistory(game, person, name)

    def _pending_engines(self, db: sqlite3.Connection, match_id: str) -> list[Engine]:
        current = {row["engine"]: row
                   for row in db.execute("""SELECT engine, engine_version, configuration, payload_version,
                                                   build, catalog_id, status, reason
                                            FROM engine_results WHERE match_id = ? AND status <> 'failed'""",
                                         (match_id,))}
        pending = []
        catalogs: dict[tuple[bool, int | None], str | None] = {}
        for engine, identity in engine_identities().items():
            row = current.get(engine)
            if row is None or EngineIdentity(row["engine_version"], row["configuration"], row["payload_version"]) != identity:
                pending.append(engine)
            elif checks_catalog(engine, row["status"], row["reason"], row["catalog_id"]):
                build = row["build"]
                key = (uses_catalog(engine), build)
                if key not in catalogs:
                    catalog = engine_catalog(engine, build, self.catalog_dir)
                    catalogs[key] = catalog.id if catalog is not None else None
                if row["catalog_id"] != catalogs[key]:
                    pending.append(engine)
        return pending

    def pending_engines(self, match_id: str) -> list[Engine]:
        with self.connect() as db:
            return self._pending_engines(db, match_id)

    def save_engine_result(self, match_id: str, engine: Engine, analysis: StoredAnalysis,
                           result: EngineOutput | Failure) -> None:
        identity = engine_identities()[engine]
        build, save = engine_build(analysis)
        status, reason = ("failed", result) if isinstance(result, str) else (result.status, result.reason)
        start, catalog_id = (None, None) if isinstance(result, str) else (result.start, result.catalog_id)
        raw = result.model_dump_json().encode("utf8") if not isinstance(result, str) and status == "ok" else b""
        if len(raw) > MAX_ENGINE_PAYLOAD:
            status, reason, raw = "failed", "engine_output", b""
        payload = zlib.compress(raw) if raw else None
        with self.connect() as db:
            db.execute("""
                INSERT INTO engine_results (match_id, engine, engine_version, configuration, payload_version,
                    build, save_version, catalog_id, start, status, reason, payload, payload_bytes, created_at)
                SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                WHERE EXISTS (SELECT 1 FROM matches WHERE match_id = ?)
                ON CONFLICT (match_id, engine) DO UPDATE SET
                    engine_version = excluded.engine_version, configuration = excluded.configuration,
                    payload_version = excluded.payload_version, build = excluded.build,
                    save_version = excluded.save_version, catalog_id = excluded.catalog_id, start = excluded.start,
                    status = excluded.status, reason = excluded.reason, payload = excluded.payload,
                    payload_bytes = excluded.payload_bytes, created_at = excluded.created_at
                """, (match_id, engine, identity.engine_version, identity.configuration, identity.payload_version,
                      build, save, catalog_id, start, status, reason, payload, len(raw), utc_now(), match_id))

    def get_engine_result(self, match_id: str, signature: str, engine: Engine
                          ) -> tuple[StoredAnalysis, EngineRecord | None]:
        with self.connect() as db:
            db.execute("BEGIN")
            match = self._match_row(db, match_id, signature)
            if match is None:
                raise ApiError("not_found")
            analysis = self._analysis(match)
            row = db.execute("""SELECT engine_version, configuration, payload_version, status, reason,
                                       build, save_version, catalog_id, start, payload, payload_bytes
                                FROM engine_results WHERE match_id = ? AND engine = ?""", (match_id, engine)).fetchone()
        if row is None:
            return analysis, None
        identity = EngineIdentity(row["engine_version"], row["configuration"], row["payload_version"])
        return analysis, EngineRecord(identity, row["status"], row["reason"], row["build"], row["save_version"],
                                      row["catalog_id"], row["start"], row["payload"], row["payload_bytes"])

    @staticmethod
    def _match_row(db: sqlite3.Connection, match_id: str, signature: str) -> sqlite3.Row | None:
        row = db.execute("""
            SELECT signature, result_json FROM matches WHERE match_id = ?
            ORDER BY (signature = ?) DESC LIMIT 1
            """, (match_id, signature)).fetchone()
        if row is not None and row["signature"] != signature:
            raise ApiError("outdated_analysis")
        return row

    @staticmethod
    def _analysis(row: sqlite3.Row) -> StoredAnalysis:
        try:
            return StoredAnalysis.model_validate_json(row["result_json"])
        except ValidationError:
            try:
                old = json.loads(row["result_json"])
            except (TypeError, ValueError):
                raise ApiError("analysis_failed") from None
            code = ("outdated_analysis" if isinstance(old, dict) and old.get("contract_version") in ("1", "2")
                    else "analysis_failed")
            raise ApiError(code) from None

    def get_match(self, match_id: str, signature: str) -> tuple[StoredAnalysis, Identity] | None:
        with self.connect() as db:
            db.execute("BEGIN")
            row = self._match_row(db, match_id, signature)
            return self._match_with_identity(db, match_id, row) if row else None

    def get_analysis(self, match_id: str, signature: str) -> StoredAnalysis | None:
        with self.connect() as db:
            row = self._match_row(db, match_id, signature)
            return self._analysis(row) if row else None

    def _match_with_identity(self, db: sqlite3.Connection, match_id: str,
                             row: sqlite3.Row) -> tuple[StoredAnalysis, Identity]:
        analysis = self._analysis(row)
        names = {r["number"]: r["name"] for r in db.execute(
            "SELECT number, name FROM participants WHERE match_id = ?", (match_id,))}
        for player in analysis.players:
            player.name = names.get(player.number)
        return analysis, self._identity(db, match_id, analysis.header.owner)

    def get_report_data(self, match_id: str, signature: str) -> ReportData | None:
        with self.connect() as db:
            db.execute("BEGIN")
            row = self._match_row(db, match_id, signature)
            if row is None:
                return None
            analysis, identity = self._match_with_identity(db, match_id, row)
            key = (match_id, row["signature"])
            build = db.execute("""SELECT row_json FROM build_order WHERE match_id = ? AND signature = ?
                                ORDER BY position""", key)
            orders = db.execute("""SELECT row_json FROM investment_orders WHERE match_id = ? AND signature = ?
                                 ORDER BY position""", key)
            return (analysis, identity, [BuildEvent.model_validate_json(r["row_json"]) for r in build],
                    [INVESTMENT_ORDER.validate_json(r["row_json"], strict=True) for r in orders])

    def get_build_order(self, match_id: str, signature: str, player: int | None, offset: int, limit: int) -> BuildPage:
        with self.connect() as db:
            db.execute("BEGIN")
            match = self._match_row(db, match_id, signature)
            if match is None:
                raise ApiError("not_found")
            analysis = self._analysis(match)
            totals = analysis.build_order_totals
            total = sum(totals.values()) if player is None else totals.get(player, 0)
            if offset >= total:
                return BuildPage(total=total, offset=offset, limit=limit, rows=[])
            if player is None:
                rows = db.execute("""
                    SELECT row_json FROM build_order WHERE match_id = ? AND signature = ?
                    ORDER BY position LIMIT ? OFFSET ?
                    """, (match_id, match["signature"], limit, offset)).fetchall()
            else:
                rows = db.execute("""
                    SELECT row_json FROM build_order WHERE match_id = ? AND signature = ? AND player = ?
                    ORDER BY position LIMIT ? OFFSET ?
                    """, (match_id, match["signature"], player, limit, offset)).fetchall()
        build = name_build(analysis)
        catalog, _ = load_catalog(build, self.catalog_dir) if build is not None and self.catalog_dir else (None, None)
        return BuildPage(total=total, offset=offset, limit=limit,
                         rows=[named_event(BuildEvent.model_validate_json(row["row_json"]), catalog) for row in rows])

    @staticmethod
    def _setting(db: sqlite3.Connection, key: str) -> str | None:
        row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    @classmethod
    def _salt(cls, db: sqlite3.Connection) -> bytes:
        value = cls._setting(db, "participant_salt")
        if value is None:
            raise ApiError("analysis_failed")
        return bytes.fromhex(value)

    def get_profile(self) -> Profile:
        with self.connect() as db:
            db.execute("BEGIN")
            return profile_view(self._setting(db, "profile_id"), remembered=self._setting(db, "profile_hash") is not None)

    def set_profile(self, profile_id: str | None) -> Profile:
        with self.connect() as db:
            db.execute("DELETE FROM settings WHERE key = 'profile_hash'")
            if profile_id is None:
                db.execute("DELETE FROM settings WHERE key = 'profile_id'")
            else:
                db.execute("""
                    INSERT INTO settings (key, value) VALUES ('profile_id', ?)
                    ON CONFLICT (key) DO UPDATE SET value = excluded.value
                    """, (profile_id,))
        return profile_view(profile_id)

    def _profile_digest(self, db: sqlite3.Connection) -> str | None:
        digest = self._setting(db, "profile_hash")
        if digest is not None:
            return digest
        profile_id = self._setting(db, "profile_id")
        return participant_hash(self._salt(db), profile_id) if profile_id is not None else None

    def _identity(self, db: sqlite3.Connection, match_id: str, recorder: int | None) -> Identity:
        override = db.execute("SELECT player FROM identity_overrides WHERE match_id = ?", (match_id,)).fetchone()
        candidates = []
        digest = self._profile_digest(db)
        if digest is not None and override is None:
            candidates = [r["number"] for r in db.execute(
                "SELECT number FROM participants WHERE match_id = ? AND id_hash = ?", (match_id, digest))]
        return resolve_identity(override["player"] if override else None, candidates,
                                configured=digest is not None, recorder=recorder)

    @staticmethod
    def _save_override(db: sqlite3.Connection, match_id: str, player: int):
        db.execute("""INSERT INTO identity_overrides (match_id, player) VALUES (?, ?)
                      ON CONFLICT (match_id) DO UPDATE SET player = excluded.player""", (match_id, player))

    def remember_profile(self, match_id: str, signature: str, player: int) -> Identity:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._match_row(db, match_id, signature)
            if row is None:
                raise ApiError("not_found")
            match = self._analysis(row)
            entry = db.execute("SELECT id_hash FROM participants WHERE match_id = ? AND number = ?",
                               (match_id, player)).fetchone()
            if player not in {p.number for p in match.players} or not entry or not entry["id_hash"]:
                raise ApiError("bad_request", "Este participante no tiene un perfil que se pueda recordar.", status=422)
            db.execute("DELETE FROM settings WHERE key = 'profile_id'")
            db.execute("""INSERT INTO settings (key, value) VALUES ('profile_hash', ?)
                          ON CONFLICT (key) DO UPDATE SET value = excluded.value""", (entry["id_hash"],))
            self._save_override(db, match_id, player)
            return self._identity(db, match_id, match.header.owner)

    def set_identity(self, match_id: str, signature: str, player: int | None) -> Identity:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._match_row(db, match_id, signature)
            if row is None:
                raise ApiError("not_found")
            match = self._analysis(row)
            if player is None:
                db.execute("DELETE FROM identity_overrides WHERE match_id = ?", (match_id,))
            elif player in {p.number for p in match.players}:
                self._save_override(db, match_id, player)
            else:
                raise ApiError("bad_request", "Elige un participante de esta partida.", status=422)
            return self._identity(db, match_id, match.header.owner)

    def find_match(self, sha: str, signature: str) -> str | None:
        with self.connect() as db:
            row = db.execute("SELECT match_id FROM matches WHERE sha = ? AND signature = ?", (sha, signature)).fetchone()
        return row["match_id"] if row else None

    def recover(self, uploads: Path, signature: str, *, engines: bool = False) -> set[str]:
        retained = set()
        interrupted = ApiError("analysis_failed", "El análisis se interrumpió.").detail.model_dump_json()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("""
                SELECT jobs.job_id, jobs.status, jobs.attempts, jobs.identity_only, matches.match_id,
                       COALESCE(recordings.identity_version, 0) AS identity_version FROM jobs
                LEFT JOIN matches ON jobs.sha = matches.sha AND jobs.signature = matches.signature
                LEFT JOIN recordings ON jobs.sha = recordings.sha
                WHERE jobs.status IN ('running', 'queued')
                """).fetchall()
            for row in rows:
                job_id, status, attempts, identity_only, match_id, identity_version = row
                source = uploads / job_id
                source_exists = not source.is_symlink() and source.is_file()
                needs_identity = identity_only and identity_version < IDENTITY_VERSION and source_exists
                needs_engines = (engines and status == "queued" and source_exists
                                 and match_id is not None and self._pending_engines(db, match_id))
                if match_id is not None and not (needs_identity or needs_engines):
                    db.execute("UPDATE jobs SET status = 'done', match_id = ?, finished_at = ? WHERE job_id = ?",
                               (match_id, utc_now(), job_id))
                elif source_exists and attempts < 2:
                    db.execute("""
                        UPDATE jobs SET status = 'queued', signature = CASE WHEN identity_only THEN signature ELSE ? END
                        WHERE job_id = ?
                        """, (signature, job_id))
                    retained.add(job_id)
                else:
                    db.execute("UPDATE jobs SET status = 'failed', error_json = ?, finished_at = ? WHERE job_id = ?",
                               (interrupted, utc_now(), job_id))
        return retained
