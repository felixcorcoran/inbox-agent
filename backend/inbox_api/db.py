from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.pool import NullPool

from inbox_api.settings import get_settings


@lru_cache
def get_engine() -> Engine:
    """One engine per process, created on first use.

    Each serverless invocation may run in a fresh process, and Neon's pooler
    (PgBouncer) already pools connections on its side, so the app keeps no
    pool of its own: NullPool opens a connection per checkout and closes it.
    """
    return create_engine(
        get_settings().database_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 5},
    )
