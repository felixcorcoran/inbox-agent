"""The job queue in Postgres (decisión 0009).

Jobs are inserted in the same transaction as the change that causes them,
and drained in three ways that all call `drain`: after the response that
enqueued them, at the start of later requests, and by a scheduled GitHub
Action. Handlers must be idempotent: a job can run more than once.
"""

import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import bindparam

from inbox_api.db import app_transaction

log = logging.getLogger(__name__)

LEASE_SECONDS = 120


class RetryLater(Exception):
    """A temporary failure: run the job again after a delay."""


class GiveUp(Exception):
    """A permanent failure: retrying will not help."""


@dataclass(frozen=True)
class Job:
    id: int
    tenant_id: uuid.UUID
    kind: str
    payload: dict[str, Any]
    idempotency_key: str
    attempts: int


# Handlers open their own short transactions (app_transaction with the job's
# tenant): a handler that calls a model must not hold a transaction meanwhile.
Handler = Callable[[Job], None]
HANDLERS: dict[str, Handler] = {}


def handler(kind: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        HANDLERS[kind] = fn
        return fn

    return register


def enqueue(
    db: Connection,
    kind: str,
    payload: dict[str, Any],
    *,
    idempotency_key: str,
    tenant_id: uuid.UUID,
    run_after: datetime | None = None,
) -> None:
    """Adds a job inside the caller's transaction. Enqueuing the same key twice is a no-op."""
    db.execute(
        text(
            "insert into jobs (tenant_id, kind, payload, idempotency_key, run_after)"
            " values (:t, :kind, :payload, :key, coalesce(:run_after, now()))"
            " on conflict (tenant_id, kind, idempotency_key) do nothing"
        ).bindparams(bindparam("payload", type_=JSONB)),
        {
            "t": tenant_id,
            "kind": kind,
            "payload": payload,
            "key": idempotency_key,
            "run_after": run_after,
        },
    )


def backoff_seconds(attempts: int) -> int:
    """30 s, 2 min, 8 min, 32 min… capped at 6 hours."""
    return int(min(30 * 4 ** (attempts - 1), 6 * 3600))


def _claim(limit: int) -> list[Job]:
    with app_transaction() as db:
        rows = db.execute(
            text("select * from claim_jobs(:limit, :lease)"),
            {"limit": limit, "lease": LEASE_SECONDS},
        ).all()
    return [Job(r.id, r.tenant_id, r.kind, r.payload, r.idempotency_key, r.attempts) for r in rows]


def _finish(job: Job, error: str | None = None, retry_in: int = 0, permanent: bool = False) -> None:
    with app_transaction() as db:
        if error is None:
            db.execute(text("select complete_job(:id)"), {"id": job.id})
        else:
            db.execute(
                text("select fail_job(:id, :error, :retry, :permanent)"),
                {"id": job.id, "error": error, "retry": retry_in, "permanent": permanent},
            )


def run(job: Job) -> None:
    """Runs one claimed job in its tenant's context and records how it ended."""
    handle = HANDLERS.get(job.kind)
    try:
        if handle is None:
            raise GiveUp(f"no handler for {job.kind}")
        handle(job)
    except RetryLater as exc:
        log.warning("job %s (%s) will be retried: %s", job.id, job.kind, exc)
        _finish(job, error=str(exc) or "retry", retry_in=backoff_seconds(job.attempts))
    except GiveUp as exc:
        log.error("job %s (%s) gave up: %s", job.id, job.kind, exc)
        _finish(job, error=str(exc) or "gave up", permanent=True)
    except Exception as exc:
        log.exception("job %s (%s) crashed", job.id, job.kind)
        _finish(job, error=type(exc).__name__, retry_in=backoff_seconds(job.attempts))
    else:
        _finish(job)


@dataclass(frozen=True)
class DrainResult:
    done: int
    seconds: float


def drain(*, limit: int = 20, budget_seconds: float = 20.0) -> DrainResult:
    """Claims and runs ready jobs until there are none left or the time budget is spent."""
    started = time.monotonic()
    done = 0
    while done < limit and time.monotonic() - started < budget_seconds:
        batch = _claim(min(5, limit - done))
        if not batch:
            break
        for job in batch:
            run(job)
            done += 1
    return DrainResult(done=done, seconds=round(time.monotonic() - started, 3))
