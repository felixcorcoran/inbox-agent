"""The job queue against a real Postgres: claiming, retries, giving up."""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Connection, Engine, text

from inbox_api.db import app_transaction
from inbox_api.jobs import queue
from inbox_api.jobs.queue import GiveUp, Job, RetryLater, drain, enqueue
from tests.conftest import Api


@pytest.fixture
def tenant(as_user: object) -> uuid.UUID:
    api: Api = as_user("ana")  # type: ignore[operator]
    return uuid.UUID(api.create_tenant())


@pytest.fixture
def outcomes(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """A test handler whose behaviour each job's payload chooses."""
    seen: list[str] = []

    def handle(job: Job, db: Connection) -> None:
        seen.append(job.idempotency_key)
        behaviour = job.payload["do"]
        if behaviour == "retry":
            raise RetryLater("try again")
        if behaviour == "give-up":
            raise GiveUp("never")
        if behaviour == "crash":
            raise RuntimeError("boom")

    monkeypatch.setitem(queue.HANDLERS, "send_email", handle)
    yield seen


def add(tenant: uuid.UUID, key: str, do: str = "ok") -> None:
    with app_transaction(tenant_id=str(tenant)) as db:
        enqueue(db, "send_email", {"do": do}, idempotency_key=key, tenant_id=tenant)


def state(owner_engine: Engine, key: str) -> tuple[str, int, bool]:
    with owner_engine.connect() as db:
        row = db.execute(
            text(
                "select status, attempts, run_after > now() as later from jobs"
                " where idempotency_key = :k"
            ),
            {"k": key},
        ).one()
    return row.status, row.attempts, row.later


def test_jobs_run_once_and_are_marked_done(
    tenant: uuid.UUID, outcomes: list[str], owner_engine: Engine
) -> None:
    add(tenant, "a")
    add(tenant, "a")  # same key: enqueued once

    first, second = drain(), drain()

    assert (first.done, second.done) == (1, 0)
    assert outcomes == ["a"]
    assert state(owner_engine, "a") == ("done", 1, False)


def test_temporary_failures_are_retried_later(
    tenant: uuid.UUID, outcomes: list[str], owner_engine: Engine
) -> None:
    add(tenant, "r", do="retry")
    add(tenant, "c", do="crash")

    drain()

    assert state(owner_engine, "r") == ("queued", 1, True)
    assert state(owner_engine, "c") == ("queued", 1, True)
    assert drain().done == 0  # not yet due


def test_permanent_failures_stop_at_once(
    tenant: uuid.UUID, outcomes: list[str], owner_engine: Engine
) -> None:
    add(tenant, "g", do="give-up")

    drain()

    assert state(owner_engine, "g")[0] == "failed"


def test_after_max_attempts_a_job_fails_for_good(
    tenant: uuid.UUID, outcomes: list[str], owner_engine: Engine
) -> None:
    add(tenant, "r", do="retry")
    for _ in range(5):
        with owner_engine.begin() as db:
            db.execute(text("update jobs set run_after = now() where idempotency_key = 'r'"))
        drain()

    assert state(owner_engine, "r")[:2] == ("failed", 5)


def test_a_job_whose_lease_expired_is_picked_up_again(
    tenant: uuid.UUID, outcomes: list[str], owner_engine: Engine
) -> None:
    add(tenant, "stuck")
    with owner_engine.begin() as db:
        # As if a drain claimed it and its function was killed.
        db.execute(
            text(
                "update jobs set status = 'running', attempts = 1,"
                " locked_until = now() - interval '1 second'"
            )
        )

    drain()

    assert state(owner_engine, "stuck")[:2] == ("done", 2)


def test_concurrent_drains_never_run_the_same_job_twice(
    tenant: uuid.UUID, outcomes: list[str]
) -> None:
    for n in range(40):
        add(tenant, f"job-{n}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: drain(limit=40), range(4)))

    assert sum(r.done for r in results) == 40
    assert sorted(outcomes) == sorted(f"job-{n}" for n in range(40))


def test_the_backoff_grows_and_is_capped() -> None:
    assert [queue.backoff_seconds(n) for n in (1, 2, 3)] == [30, 120, 480]
    assert queue.backoff_seconds(20) == 6 * 3600
