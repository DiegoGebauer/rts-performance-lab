import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .errors import ApiError
from .schemas import Error, JobStatus, MatchAnalysis, UploadResult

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
"""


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
    def save_match(self, work: Work, analysis: MatchAnalysis) -> str: ...
    def get_match(self, match_id: str, signature: str) -> MatchAnalysis | None: ...
    def find_match(self, sha: str, signature: str) -> str | None: ...
    def recover(self, uploads: Path, signature: str) -> set[str]: ...


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteRepository:
    def __init__(self, path: Path):
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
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

    def save_match(self, work: Work, analysis: MatchAnalysis) -> str:
        match_id = work.sha[:32]
        with self.connect() as db:
            db.execute("""
                INSERT INTO matches (match_id, sha, signature, result_json) VALUES (?, ?, ?, ?)
                ON CONFLICT (sha, signature) DO NOTHING
                """, (match_id, work.sha, work.signature, analysis.model_dump_json()))
        return match_id

    def get_match(self, match_id: str, signature: str) -> MatchAnalysis | None:
        with self.connect() as db:
            row = db.execute("""
                SELECT result_json FROM matches WHERE match_id = ?
                ORDER BY CASE WHEN signature = ? THEN 0 ELSE 1 END, signature DESC LIMIT 1
                """, (match_id, signature)).fetchone()
        return MatchAnalysis.model_validate_json(row["result_json"]) if row else None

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
