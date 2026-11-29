import time
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from tests.conftest import MakeToken, SigningKey


def me(client: TestClient, token: str | None, scheme: str = "Bearer") -> Any:
    headers = {"Authorization": f"{scheme} {token}"} if token is not None else {}
    return client.get("/api/v1/me", headers=headers)


def test_a_valid_token_identifies_the_caller(client: TestClient, make_token: MakeToken) -> None:
    response = me(client, make_token("ana", email="ana@salon.es", name="Ana"))

    assert response.status_code == 200
    assert response.json() == {"id": "ana", "email": "ana@salon.es", "name": "Ana", "tenants": []}


def test_no_token_is_a_401_problem(client: TestClient) -> None:
    response = me(client, None)

    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["type"] == "not-authenticated"


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"exp": int(time.time()) - 120}, id="expired"),
        pytest.param({"aud": "someone-else"}, id="wrong audience"),
        pytest.param({"iss": "someone-else"}, id="wrong issuer"),
        pytest.param({"sub": None}, id="no subject"),
        pytest.param({"email": None}, id="no email"),
    ],
)
def test_tokens_with_wrong_claims_are_rejected(
    client: TestClient, make_token: MakeToken, overrides: dict[str, Any]
) -> None:
    assert me(client, make_token("ana", **overrides)).status_code == 401


def test_a_token_signed_by_another_key_is_rejected(
    client: TestClient, make_token: MakeToken, signing_key: SigningKey
) -> None:
    claims = jwt.decode(make_token("ana"), options={"verify_signature": False})
    forged = jwt.encode(
        claims, Ed25519PrivateKey.generate(), algorithm="EdDSA", headers={"kid": signing_key.kid}
    )

    assert me(client, forged).status_code == 401


def test_a_token_naming_an_unknown_key_is_rejected(client: TestClient) -> None:
    claims = {"sub": "ana", "iss": "inbox-agent", "aud": "inbox-api", "iat": 1, "exp": 2**31}
    forged = jwt.encode(claims, Ed25519PrivateKey.generate(), "EdDSA", headers={"kid": "nope"})

    assert me(client, forged).status_code == 401


def test_a_symmetric_token_is_rejected(client: TestClient, signing_key: SigningKey) -> None:
    # Algorithm confusion: HS256 signed with a guessable secret must never pass.
    claims = {"sub": "ana", "iss": "inbox-agent", "aud": "inbox-api", "iat": 1, "exp": 2**31}
    forged = jwt.encode(claims, "secret", "HS256", headers={"kid": signing_key.kid})

    assert me(client, forged).status_code == 401


@pytest.mark.parametrize("token", ["garbage", "a.b.c", ""])
def test_malformed_tokens_are_rejected(client: TestClient, token: str) -> None:
    assert me(client, token).status_code == 401


def test_other_schemes_are_rejected(client: TestClient, make_token: MakeToken) -> None:
    assert me(client, make_token("ana"), scheme="Basic").status_code == 401
