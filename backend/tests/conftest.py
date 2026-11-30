"""Tests run against a real Postgres (see docs/decisiones/0013).

Set DATABASE_URL to an empty database you do not mind losing; CI uses a
pgvector/pgvector container. Migrations run once per session, and every test
starts with empty tables.
"""

import os
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.pool import NullPool

from inbox_api.auth import JWT_AUDIENCE, JWT_ISSUER, signing_keys
from inbox_api.main import create_app
from inbox_api.settings import get_settings

ROOT = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    if not os.environ.get("DATABASE_URL"):
        pytest.exit("DATABASE_URL is not set: these tests need a real Postgres", returncode=2)
    command.upgrade(alembic_config(), "head")
    yield


@pytest.fixture(scope="session")
def owner_engine() -> Engine:
    """The migrating role: for arranging data and for peeking behind RLS."""
    return create_engine(get_settings().database_url, poolclass=NullPool)


@dataclass(frozen=True)
class SigningKey:
    kid: str
    private_key: Ed25519PrivateKey


@pytest.fixture(scope="session")
def signing_key() -> SigningKey:
    return SigningKey(kid=f"test-{uuid.uuid4()}", private_key=Ed25519PrivateKey.generate())


@pytest.fixture(autouse=True)
def empty_tables(owner_engine: Engine, signing_key: SigningKey) -> Iterator[None]:
    """Empty tables, plus the test signing key stored the way Better Auth stores its own.

    The key is re-inserted every time because the migration test drops the
    whole schema and builds it again.
    """
    public_jwk = jwt.algorithms.OKPAlgorithm.to_jwk(signing_key.private_key.public_key())
    with owner_engine.begin() as connection:
        connection.execute(text("truncate tenants, usage_counters, stripe_events cascade"))
        connection.execute(
            text(
                'insert into auth.jwks (id, "publicKey", "privateKey", "createdAt", alg, crv)'
                " values (:id, :pub, 'not-used-by-fastapi', now(), 'EdDSA', 'Ed25519')"
                " on conflict (id) do nothing"
            ),
            {"id": signing_key.kid, "pub": public_jwk},
        )
    signing_keys.clear()
    yield


MakeToken = Callable[..., str]


@pytest.fixture
def make_token(signing_key: SigningKey) -> MakeToken:
    def make(user_id: str, **overrides: Any) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "sub": user_id,
            "email": f"{user_id}@example.com",
            "name": user_id.title(),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "exp": now + 300,
        }
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(
            claims, signing_key.private_key, algorithm="EdDSA", headers={"kid": signing_key.kid}
        )

    return make


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


class Api:
    """A signed-in user talking to the API."""

    def __init__(self, client: TestClient, token: str) -> None:
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str) -> Any:
        return self.client.get(f"/api/v1{path}", headers=self.headers)

    def post(self, path: str, body: Any = None) -> Any:
        return self.client.post(f"/api/v1{path}", json=body, headers=self.headers)

    def patch(self, path: str, body: Any) -> Any:
        return self.client.patch(f"/api/v1{path}", json=body, headers=self.headers)

    def delete(self, path: str) -> Any:
        return self.client.delete(f"/api/v1{path}", headers=self.headers)

    def create_tenant(self, name: str = "Peluquería Ana") -> str:
        response = self.post("/tenants", {"name": name})
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def invite(self, tenant_id: str, role: str = "staff") -> str:
        response = self.post(f"/tenants/{tenant_id}/invitations", {"role": role})
        assert response.status_code == 201, response.text
        return str(response.json()["token"])


@pytest.fixture
def as_user(client: TestClient, make_token: MakeToken) -> Callable[[str], Api]:
    return lambda user_id: Api(client, make_token(user_id))
