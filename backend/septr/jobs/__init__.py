"""Background job queue and worker for enrichment modules."""

from __future__ import annotations

import json
import logging
import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from septr.enrichment import ModuleContext
from septr.runner import ModuleRunner

logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class JobRecord:
    """Persisted background job."""

    job_id: str
    job_type: str
    profile_id: str | None
    payload: dict[str, Any]
    status: str
    attempts: int
    max_attempts: int
    last_error: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "job_type": self.job_type,
            "profile_id": self.profile_id,
            "payload": self.payload,
            "status": self.status,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "last_error": self.last_error,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class JobQueue:
    """SQLite-backed job queue with retry support."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    profile_id TEXT,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL,
                    max_attempts INTEGER NOT NULL,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);")
            conn.commit()

    def enqueue(
        self,
        job_type: str,
        *,
        profile_id: str | None = None,
        payload: dict[str, Any] | None = None,
        max_attempts: int = 3,
    ) -> JobRecord:
        """Enqueue a new job."""

        now = _utc_now()
        job = JobRecord(
            job_id=f"job_{uuid.uuid4().hex[:12]}",
            job_type=job_type,
            profile_id=profile_id,
            payload=payload or {},
            status="queued",
            attempts=0,
            max_attempts=max_attempts,
            last_error=None,
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    job_id, job_type, profile_id, payload, status, attempts,
                    max_attempts, last_error, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.job_id,
                    job.job_type,
                    job.profile_id,
                    json.dumps(job.payload),
                    job.status,
                    job.attempts,
                    job.max_attempts,
                    job.last_error,
                    job.created_at,
                    job.updated_at,
                ),
            )
            conn.commit()
        logger.info("Enqueued job_id=%s type=%s profile_id=%s", job.job_id, job.job_type, job.profile_id)
        return job

    def claim_next(self) -> JobRecord | None:
        """Claim the next queued job."""

        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            now = _utc_now()
            conn.execute(
                "UPDATE jobs SET status = 'running', attempts = attempts + 1, updated_at = ? WHERE job_id = ?",
                (now, row["job_id"]),
            )
            conn.commit()
            return self._row_to_job(dict(row) | {"status": "running", "attempts": row["attempts"] + 1, "updated_at": now})

    def complete(self, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET status = 'completed', updated_at = ?, last_error = NULL WHERE job_id = ?",
                (_utc_now(), job_id),
            )
            conn.commit()

    def fail(self, job_id: str, error: str, *, retry: bool) -> None:
        status = "queued" if retry else "failed"
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET status = ?, last_error = ?, updated_at = ? WHERE job_id = ?",
                (status, error, _utc_now(), job_id),
            )
            conn.commit()

    def list_jobs(self, *, status: str | None = None, limit: int = 100) -> list[JobRecord]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._row_to_job(dict(row)) for row in rows]

    def get(self, job_id: str) -> JobRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        return self._row_to_job(dict(row)) if row else None

    @staticmethod
    def _row_to_job(row: dict[str, Any]) -> JobRecord:
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        return JobRecord(
            job_id=row["job_id"],
            job_type=row["job_type"],
            profile_id=row.get("profile_id"),
            payload=payload or {},
            status=row["status"],
            attempts=int(row["attempts"]),
            max_attempts=int(row["max_attempts"]),
            last_error=row.get("last_error"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


class RateLimiter:
    """Simple per-process rate limiter."""

    def __init__(self, per_minute: int = 30) -> None:
        self.per_minute = per_minute
        self._timestamps: list[float] = []

    def wait(self) -> None:
        now = time.time()
        self._timestamps = [t for t in self._timestamps if now - t < 60]
        if len(self._timestamps) >= self.per_minute:
            sleep_for = 60 - (now - self._timestamps[0]) + 0.01
            logger.info("Rate limit reached; sleeping %.2ss", sleep_for)
            time.sleep(max(sleep_for, 0))
        self._timestamps.append(time.time())


class Worker:
    """Process queued enrichment jobs."""

    def __init__(
        self,
        queue: JobQueue,
        runner: ModuleRunner,
        *,
        rate_limit_per_minute: int = 30,
        poll_interval_seconds: float = 2.0,
    ) -> None:
        self.queue = queue
        self.runner = runner
        self.limiter = RateLimiter(rate_limit_per_minute)
        self.poll_interval_seconds = poll_interval_seconds

    def process_one(self) -> bool:
        """Process a single job if available. Returns True if a job ran."""

        job = self.queue.claim_next()
        if job is None:
            return False
        self.limiter.wait()
        try:
            self._execute(job)
            self.queue.complete(job.job_id)
            logger.info("Completed job_id=%s type=%s", job.job_id, job.job_type)
        except Exception as exc:  # noqa: BLE001
            retry = job.attempts < job.max_attempts
            self.queue.fail(job.job_id, str(exc), retry=retry)
            logger.exception("Job failed job_id=%s retry=%s", job.job_id, retry)
        return True

    def run_forever(self) -> None:
        """Poll and process jobs until interrupted."""

        logger.info("Worker started")
        while True:
            ran = self.process_one()
            if not ran:
                time.sleep(self.poll_interval_seconds)

    def _execute(self, job: JobRecord) -> None:
        if job.job_type in {"identity", "site", "contacts", "outreach"}:
            if not job.profile_id:
                raise ValueError("profile_id required")
            self.runner.run_module(job.profile_id, job.job_type, ModuleContext(config=job.payload))
            return
        if job.job_type == "pipeline":
            if not job.profile_id:
                raise ValueError("profile_id required")
            modules = job.payload.get("modules") or ["identity", "site", "contacts", "outreach"]
            self.runner.run_pipeline(job.profile_id, modules, ModuleContext(config=job.payload))
            return
        if job.job_type == "crawl":
            if not job.profile_id:
                raise ValueError("profile_id required")
            self.runner.run_module(job.profile_id, "site", ModuleContext(config=job.payload))
            return
        raise ValueError(f"Unsupported job_type: {job.job_type}")
