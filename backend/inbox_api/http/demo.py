"""The public demo: one call gives a visitor their own sandbox business."""

import uuid

from fastapi import APIRouter, BackgroundTasks, Request, status
from pydantic import BaseModel
from sqlalchemy import text

from inbox_api import demo
from inbox_api.http.deps import CurrentUser, UserDb
from inbox_api.http.ratelimit import ip_scope, limit
from inbox_api.jobs.queue import drain
from inbox_api.settings import get_settings

router = APIRouter(prefix="/demo")


class Sandbox(BaseModel):
    tenant_id: uuid.UUID
    widget_key: str


@router.post("/sandboxes", status_code=status.HTTP_201_CREATED)
def create_sandbox(
    request: Request, user: CurrentUser, db: UserDb, tasks: BackgroundTasks
) -> Sandbox:
    """Creates the caller's sandbox, or returns the one they already have."""
    settings = get_settings()
    limit(db, ip_scope(request) + ":demo", per_seconds=3600, max_hits=settings.demo_per_ip_per_hour)
    tenant_id = demo.create_sandbox(db, user)
    key = db.execute(
        text("select public_key from widgets where tenant_id = :t"), {"t": tenant_id}
    ).scalar_one()
    tasks.add_task(drain, limit=3, budget_seconds=20)  # embed the notes
    return Sandbox(tenant_id=tenant_id, widget_key=key)
