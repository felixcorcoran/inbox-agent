"""Endpoints for our own automation, not for people. Protected by a bearer token."""

import hmac
from typing import Annotated

from fastapi import APIRouter, Header
from pydantic import BaseModel
from sqlalchemy import text

from inbox_api.db import app_transaction
from inbox_api.http.errors import ApiError
from inbox_api.jobs.queue import drain
from inbox_api.settings import get_settings

router = APIRouter(prefix="/internal")


class Drained(BaseModel):
    done: int
    seconds: float
    forgotten_usage_windows: int
    expired_demos: int


def require_internal_token(authorization: str | None) -> None:
    expected = get_settings().internal_token
    if not expected:
        # Not configured: behave as if the endpoint did not exist.
        raise ApiError(404, "http-404", "Not Found")
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token.encode(), expected.encode()):
        raise ApiError(401, "not-authenticated", "Sign in to continue")


@router.post("/jobs:drain")
def drain_jobs(authorization: Annotated[str | None, Header()] = None) -> Drained:
    """Called every few minutes by a scheduled GitHub Action, as the backstop of the queue."""
    require_internal_token(authorization)
    result = drain(limit=50, budget_seconds=45)
    with app_transaction() as db:
        forgotten = db.execute(text("select forget_old_usage()")).scalar_one()
        expired = db.execute(text("select delete_expired_demos()")).scalar_one()
    return Drained(
        done=result.done,
        seconds=result.seconds,
        forgotten_usage_windows=forgotten,
        expired_demos=expired,
    )
