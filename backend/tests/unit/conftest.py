"""Unit tests: pure code, no database.

These override the database fixtures of the parent conftest, so they run
without DATABASE_URL.
"""

from collections.abc import Iterator

import pytest


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    yield


@pytest.fixture(autouse=True)
def empty_tables() -> Iterator[None]:
    yield
