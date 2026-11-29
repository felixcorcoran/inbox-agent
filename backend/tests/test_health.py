from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from inbox_api.main import create_app


def test_healthz_is_ok_when_the_database_answers(client: TestClient) -> None:
    response = client.get("/api/v1/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    assert response.headers["cache-control"] == "no-store"


@pytest.fixture
def unreachable_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Port 1 on localhost refuses connections immediately.
    engine = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/none", poolclass=NullPool)
    monkeypatch.setattr("inbox_api.http.health.get_engine", lambda: engine)
    yield


@pytest.mark.usefixtures("unreachable_database")
def test_healthz_is_a_503_problem_when_the_database_is_down() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/healthz")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["type"] == "database-unreachable"
    assert body["request_id"] == response.headers["x-request-id"]


def test_unknown_routes_are_problems_too(client: TestClient) -> None:
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


def test_a_well_formed_request_id_is_kept_and_anything_else_is_replaced(
    client: TestClient,
) -> None:
    ours = "0123456789abcdef0123456789abcdef"
    kept = client.get("/api/v1/healthz", headers={"X-Request-Id": ours})
    replaced = client.get("/api/v1/healthz", headers={"X-Request-Id": "<script>"})

    assert kept.headers["x-request-id"] == ours
    assert replaced.headers["x-request-id"] != "<script>"
    assert len(replaced.headers["x-request-id"]) == 32
