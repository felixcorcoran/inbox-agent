"""Who is calling: verify the JWT that Better Auth issued in Next.js.

The token only identifies the user (decisión 0014). Which businesses they
belong to is checked against the database on every request, in
`inbox_api.http.deps`.
"""

import json
import logging
import threading
import time
from dataclasses import dataclass

import jwt
from sqlalchemy import text

from inbox_api.db import app_transaction

# Must match JWT_ISSUER / JWT_AUDIENCE in lib/server/auth.ts.
JWT_ISSUER = "inbox-agent"
JWT_AUDIENCE = "inbox-api"
ALGORITHMS = ["EdDSA"]
CLOCK_SKEW_SECONDS = 30
MIN_SECONDS_BETWEEN_KEY_RELOADS = 60

log = logging.getLogger(__name__)


class InvalidToken(Exception):
    """The request carries no usable token. The reason is for logs, not for the caller."""


@dataclass(frozen=True)
class User:
    id: str
    email: str
    name: str
    is_anonymous: bool = False  # a demo visitor without an account


class SigningKeys:
    """Public keys from `auth.jwks`, cached by key id.

    An unknown `kid` triggers a reload (Better Auth may have rotated keys),
    at most once a minute so that forged tokens cannot hammer the database.
    """

    def __init__(self) -> None:
        self._keys: dict[str, jwt.PyJWK] = {}
        # None, not 0.0: time.monotonic() counts from boot, and a freshly
        # started machine (a cold serverless function, a CI runner) can be
        # less than a minute old, which would block the first load.
        self._loaded_at: float | None = None
        self._lock = threading.Lock()

    def get(self, kid: str) -> jwt.PyJWK | None:
        if kid not in self._keys:
            with self._lock:
                if kid not in self._keys and self._may_reload():
                    self._reload()
        return self._keys.get(kid)

    def clear(self) -> None:
        with self._lock:
            self._keys = {}
            self._loaded_at = None

    def _may_reload(self) -> bool:
        return (
            self._loaded_at is None
            or time.monotonic() - self._loaded_at >= MIN_SECONDS_BETWEEN_KEY_RELOADS
        )

    def _reload(self) -> None:
        with app_transaction() as connection:
            rows = connection.execute(
                text(
                    'select id, "publicKey", alg from auth.jwks'
                    ' where "expiresAt" is null or "expiresAt" > now()'
                )
            ).all()
        keys: dict[str, jwt.PyJWK] = {}
        for kid, public_key, alg in rows:
            try:
                keys[kid] = jwt.PyJWK(json.loads(public_key), algorithm=alg or "EdDSA")
            except (ValueError, jwt.PyJWKError):
                log.warning("skipping unreadable signing key", extra={"kid": kid})
        self._keys = keys
        self._loaded_at = time.monotonic()


signing_keys = SigningKeys()


def verify_token(token: str) -> User:
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.InvalidTokenError as exc:
        raise InvalidToken("malformed token") from exc
    if not isinstance(kid, str):
        raise InvalidToken("token without kid")

    key = signing_keys.get(kid)
    if key is None:
        raise InvalidToken("unknown signing key")

    try:
        claims = jwt.decode(
            token,
            key=key,
            algorithms=ALGORITHMS,
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            leeway=CLOCK_SKEW_SECONDS,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.InvalidTokenError as exc:
        raise InvalidToken(type(exc).__name__) from exc

    email, name = claims.get("email"), claims.get("name")
    if not isinstance(email, str) or not isinstance(name, str):
        raise InvalidToken("token without email or name")
    return User(
        id=claims["sub"],
        email=email,
        name=name,
        is_anonymous=claims.get("is_anonymous") is True,
    )
