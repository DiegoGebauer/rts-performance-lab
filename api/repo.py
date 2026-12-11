import json
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .errors import ApiError
from pydantic import ValidationError

from .identity import participant_hash, profile_view, resolve_identity
from .schemas import (
    BuildEvent, BuildPage, ChildAnalysis, Error, Identity, INVESTMENT_ORDER, InvestmentOrder, JobStatus, Profile, StoredAnalysis,
    UploadResult,
)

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
"""

DELETE_MATCH_DETAILS = """
CREATE TRIGGER delete_match_details BEFORE DELETE ON matches BEGIN
    DELETE FROM build_order WHERE match_id = OLD.match_id AND signature = OLD.signature;
    DELETE FROM investment_orders WHERE match_id = OLD.match_id AND signature = OLD.signature;
    DELETE FROM participants WHERE match_id = OLD.match_id
        AND NOT EXISTS (SELECT 1 FROM matches WHERE match_id = OLD.match_id AND signature <> OLD.signature);
    DELETE FROM identity_overrides WHERE match_id = OLD.match_id
        AND NOT EXISTS (SELECT 1 FROM matches WHERE match_id = OLD.match_id AND signature <> OLD.signature);
END;
"""

ReportData = tuple[StoredAnalysis, Identity, list[BuildEvent], list[InvestmentOrder]]


@dataclass(frozen=True)
class Work:
    job_id: str
    sha: str
    signature: str
    attempts: int


class Repository(Protocol):
    def create_job(self, job_id: str, sha: str, signature: str) -> UploadResult: ...
    def get_job(self, job_id: str) -> JobStatus | None: ...
    def claim_next(self) -> Work | None: ...
    def finish_job(self, job_id: str, *, match_id: str | None = None, error: Error | None = None): ...
    def retry_job(self, job_id: str): ...
    def save_match(self, work: Work, result: ChildAnalysis) -> str: ...
    def get_match(self, match_id: str, signature: str) -> tuple[StoredAnalysis, Identity] | None: ...
    def get_report_data(self, match_id: str, signature: str) -> ReportData | None: ...
    def get_build_order(self, match_id: str, signature: str, player: int | None, offset: int, limit: int) -> BuildPage: ...
    def get_profile(self) -> Profile: ...
    def set_profile(self, profile_id: str | None) -> Profile: ...
    def set_identity(self, match_id: str, signature: str, player: int | None) -> Identity: ...
    def remember_profile(self, match_id: str, signature: str, player: int) -> Identity: ...
    def find_match(self, sha: str, signature: str) -> str | None: ...
    def recover(self, uploads: Path, signature: str) -> set[str]: ...


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteRepository:
    def __init__(self, path: Path):
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            # Las bases existentes conservan el disparador anterior hasta reemplazarlo.
            db.execute("DROP TRIGGER IF EXISTS delete_match_details")
            db.execute(DELETE_MATCH_DETAILS)
            if "name" not in {row["name"] for row in db.execute("PRAGMA table_info(participants)")}:
                db.execute("ALTER TABLE participants ADD COLUMN name TEXT")
            db.execute("INSERT INTO settings (key, value) VALUES ('participant_salt', ?) ON CONFLICT (key) DO NOTHING",
                       (secrets.token_hex(32),))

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

    def create_job(self, job_id: str, sha: str, signature: str) -> UploadResult:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            match = db.execute("SELECT match_id FROM matches WHERE sha = ? AND signature = ?",
                               (sha, signature)).fetchone()
            if match:
                return UploadResult(job_id=None, status="done", match_id=match["match_id"], duplicate=True)
            active = db.execute(
                "SELECT job_id FROM jobs WHERE sha = ? AND signature = ? AND status IN ('queued', 'running')",
                (sha, signature)).fetchone()
            if active:
                return UploadResult(job_id=active["job_id"], status="queued", match_id=None, duplicate=False)
            db.execute("INSERT INTO jobs (job_id, sha, signature, status, created_at) VALUES (?, ?, ?, 'queued', ?)",
                       (job_id, sha, signature, utc_now()))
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
                RETURNING job_id, sha, signature, attempts
                """).fetchone()
        return Work(**dict(row)) if row else None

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
        match_id = work.sha[:32]
        with self.connect() as db:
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
        return match_id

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
        return BuildPage(total=total, offset=offset, limit=limit,
                         rows=[BuildEvent.model_validate_json(row["row_json"]) for row in rows])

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

    def _identity(self, db: sqlite3.Connection, match_id: str, recorder: int | None) -> Identity:
        override = db.execute("SELECT player FROM identity_overrides WHERE match_id = ?", (match_id,)).fetchone()
        profile_id = self._setting(db, "profile_id")
        candidates = []
        digest = self._setting(db, "profile_hash")
        if digest is None and profile_id is not None:
            digest = participant_hash(self._salt(db), profile_id)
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

    def recover(self, uploads: Path, signature: str) -> set[str]:
        retained = set()
        interrupted = ApiError("analysis_failed", "El análisis se interrumpió.").detail.model_dump_json()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("""
                SELECT jobs.job_id, matches.match_id FROM jobs
                LEFT JOIN matches ON jobs.sha = matches.sha AND jobs.signature = matches.signature
                WHERE jobs.status IN ('running', 'queued')
                """).fetchall()
            for row in rows:
                job_id, match_id = row
                source = uploads / job_id
                if match_id is not None:
                    db.execute("UPDATE jobs SET status = 'done', match_id = ?, finished_at = ? WHERE job_id = ?",
                               (match_id, utc_now(), job_id))
                elif not source.is_symlink() and source.is_file():
                    db.execute("UPDATE jobs SET status = 'queued', signature = ? WHERE job_id = ?", (signature, job_id))
                    retained.add(job_id)
                else:
                    db.execute("UPDATE jobs SET status = 'failed', error_json = ?, finished_at = ? WHERE job_id = ?",
                               (interrupted, utc_now(), job_id))
        return retained
