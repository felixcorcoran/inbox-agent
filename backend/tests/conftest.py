"""Tests run against a real Postgres (see docs/decisiones/0013).

Set DATABASE_URL to an empty database you do not mind losing; CI uses a
pgvector/pgvector container. Migrations run once per session.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from inbox_api.main import create_app

ROOT = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    if not os.environ.get("DATABASE_URL"):
        pytest.exit("DATABASE_URL is not set: these tests need a real Postgres", returncode=2)
    command.upgrade(alembic_config(), "head")
    yield


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client
