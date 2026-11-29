from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from inbox_api.settings import get_settings
from tests.conftest import alembic_config


def installed_extensions() -> set[str]:
    engine = create_engine(get_settings().database_url, poolclass=NullPool)
    with engine.connect() as connection:
        return set(connection.execute(text("select extname from pg_extension")).scalars())


def test_migrations_go_down_to_nothing_and_back_up() -> None:
    config = alembic_config()

    command.downgrade(config, "base")
    assert {"vector", "btree_gist", "citext"}.isdisjoint(installed_extensions())

    command.upgrade(config, "head")
    assert {"vector", "btree_gist", "citext"} <= installed_extensions()
