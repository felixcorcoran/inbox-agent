from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.pool import NullPool

from inbox_api.settings import get_settings

APP_ROLE = "inbox_app"


@lru_cache
def get_engine() -> Engine:
    """One engine per process, created on first use.

    Each serverless invocation may run in a fresh process, and Neon's pooler
    (PgBouncer in transaction mode) already pools connections, so the app keeps
    no pool of its own and does not use server-side prepared statements.
    """
    return create_engine(
        get_settings().database_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
    )


@contextmanager
def app_transaction(
    user_id: str | None = None, tenant_id: str | None = None
) -> Iterator[Connection]:
    """A transaction that runs as `inbox_app`, so row-level security applies.

    Every request goes through here (decisión 0014). `set local` lasts until
    the end of the transaction, so nothing leaks to the next one even when the
    pooler hands the connection to someone else.
    """
    with get_engine().begin() as connection:
        connection.execute(text(f"set local role {APP_ROLE}"))
        connection.execute(
            text(
                "select set_config('app.user_id', :user_id, true),"
                " set_config('app.tenant_id', :tenant_id, true)"
            ),
            {"user_id": user_id or "", "tenant_id": tenant_id or ""},
        )
        yield connection


def set_tenant(connection: Connection, tenant_id: str) -> None:
    connection.execute(
        text("select set_config('app.tenant_id', :tenant_id, true)"), {"tenant_id": tenant_id}
    )
