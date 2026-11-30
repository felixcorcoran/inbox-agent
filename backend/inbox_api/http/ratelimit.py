"""Fixed-window rate limits stored in Postgres (usage_counters)."""

import hashlib
import hmac

from fastapi import Request
from sqlalchemy import Connection, text

from inbox_api.http.errors import ApiError
from inbox_api.settings import get_settings


def client_ip(request: Request) -> str:
    """The caller's IP. On Vercel, x-forwarded-for is set by the platform, not the client."""
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    return first or (request.client.host if request.client else "unknown")


def ip_scope(request: Request) -> str:
    """A stable, non-reversible name for the caller's IP: raw IPs are never stored."""
    key = get_settings().ip_hash_secret.encode()
    digest = hmac.new(key, client_ip(request).encode(), hashlib.sha256).hexdigest()
    return f"ip:{digest[:32]}"


def limit(db: Connection, scope: str, *, per_seconds: int, max_hits: int) -> None:
    """Counts one hit for `scope`; raises 429 once the window is full."""
    allowed = db.execute(
        text("select hit_rate_limit(:scope, :window, :limit)"),
        {"scope": scope, "window": per_seconds, "limit": max_hits},
    ).scalar_one()
    if not allowed:
        raise ApiError(429, "rate-limited", "Too many messages, try again later")
