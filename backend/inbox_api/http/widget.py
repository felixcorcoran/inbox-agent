"""The public chat widget: no account, only the business's public key and,
after the first message, the conversation's own token.

The widget page is served from our own origin inside an iframe; which sites
may show it is enforced there with `frame-ancestors` (see proxy.ts). These
endpoints only accept the key and the token, and are rate limited.
"""

import uuid
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Path, Query, Request, status
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import Connection, text

from inbox_api import conversations, drafts
from inbox_api.db import app_transaction, set_tenant
from inbox_api.http.errors import ApiError
from inbox_api.http.ratelimit import ip_scope, limit
from inbox_api.jobs.queue import drain
from inbox_api.settings import get_settings

router = APIRouter(prefix="/widget")

Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
PublicKey = Annotated[str, Path(pattern=r"^w_[A-Za-z0-9_-]{20,100}$")]


def drain_soon(tasks: BackgroundTasks) -> None:
    """Sends the emails this request queued, after the response (spike S1)."""
    tasks.add_task(drain, limit=5, budget_seconds=10)


def public_transaction() -> Iterator[Connection]:
    with app_transaction() as connection:
        yield connection


PublicDb = Annotated[Connection, Depends(public_transaction, scope="function")]


class WidgetInfo(BaseModel):
    business_name: str
    allowed_origins: list[str]


class Opening(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    email: EmailStr | None = Field(default=None, description="To get the answer by email too")
    body: Body


class Opened(BaseModel):
    thread_id: uuid.UUID
    token: str = Field(description="Shown once. Send it as X-Thread-Token from now on.")


class NewMessage(BaseModel):
    body: Body


class WidgetMessage(BaseModel):
    id: uuid.UUID
    direction: str
    body: str
    created_at: datetime


class WidgetThread(BaseModel):
    business_name: str
    status: str
    answers_right_away: bool = Field(
        description="The assistant replies on its own, so an answer is seconds away"
    )
    messages: list[WidgetMessage]


def resolve_widget(db: Connection, public_key: str) -> tuple[uuid.UUID, str, list[str]]:
    row = db.execute(text("select * from resolve_widget(:key)"), {"key": public_key}).one_or_none()
    if row is None:
        raise ApiError(404, "widget-not-found", "This chat is not available")
    return row.tenant_id, row.tenant_name, list(row.allowed_origins)


def resolve_thread(db: Connection, token: str | None) -> tuple[uuid.UUID, uuid.UUID]:
    """The conversation the token belongs to, with the transaction scoped to its business."""
    if not token or len(token) > 200:
        raise ApiError(401, "thread-token-missing", "This conversation needs its token")
    row = db.execute(
        text("select * from resolve_thread(:hash)"), {"hash": conversations.token_hash(token)}
    ).one_or_none()
    if row is None:
        raise ApiError(404, "thread-not-found", "This conversation no longer exists")
    set_tenant(db, str(row.tenant_id))
    return row.tenant_id, row.thread_id


ThreadToken = Annotated[str | None, Header(alias="X-Thread-Token")]


@router.post("/thread/messages", status_code=status.HTTP_201_CREATED)
def send_message(
    body: NewMessage,
    request: Request,
    tasks: BackgroundTasks,
    db: PublicDb,
    token: ThreadToken = None,
) -> WidgetMessage:
    tenant_id, thread_id = resolve_thread(db, token)
    settings = get_settings()
    limit(
        db,
        f"thread:{thread_id}",
        per_seconds=3600,
        max_hits=settings.widget_messages_per_thread_per_hour,
    )
    limit(
        db,
        ip_scope(request) + ":messages",
        per_seconds=3600,
        max_hits=settings.widget_messages_per_ip_per_hour,
    )
    message_id, version = conversations.add_customer_message(db, tenant_id, thread_id, body.body)
    drafts.request_draft(db, tenant_id, thread_id, version)
    drain_soon(tasks)
    row = db.execute(
        text(
            "select id, direction, body, created_at from messages where tenant_id = :t and id = :id"
        ),
        {"t": tenant_id, "id": message_id},
    ).one()
    return WidgetMessage.model_validate(row._asdict())


@router.get("/thread")
def read_thread(
    db: PublicDb,
    token: ThreadToken = None,
    after: Annotated[datetime | None, Query(description="Only messages after this instant")] = None,
) -> WidgetThread:
    tenant_id, thread_id = resolve_thread(db, token)
    head = db.execute(
        text(
            "select t.name as business_name, th.status,"
            " t.assistant_enabled and not t.review_replies as sends_itself from threads th"
            " join tenants t on t.id = th.tenant_id where th.tenant_id = :t and th.id = :id"
        ),
        {"t": tenant_id, "id": thread_id},
    ).one()
    rows = db.execute(
        text(
            "select id, direction, body, created_at from messages"
            " where tenant_id = :t and thread_id = :th"
            " and (cast(:after as timestamptz) is null or created_at > :after)"
            " order by created_at, id limit 200"
        ),
        {"t": tenant_id, "th": thread_id, "after": after},
    ).all()
    return WidgetThread(
        business_name=head.business_name,
        status=head.status,
        answers_right_away=head.sends_itself and drafts.provider() is not None,
        messages=[WidgetMessage.model_validate(r._asdict()) for r in rows],
    )


# Declared last: "/widget/{public_key}" would otherwise also match "/widget/thread".
@router.get("/{public_key}")
def widget_info(public_key: PublicKey, db: PublicDb) -> WidgetInfo:
    _, name, origins = resolve_widget(db, public_key)
    return WidgetInfo(business_name=name, allowed_origins=origins)


@router.post("/{public_key}/threads", status_code=status.HTTP_201_CREATED)
def open_thread(
    public_key: PublicKey,
    body: Opening,
    request: Request,
    tasks: BackgroundTasks,
    db: PublicDb,
) -> Opened:
    tenant_id, _, _ = resolve_widget(db, public_key)
    settings = get_settings()
    limit(
        db,
        ip_scope(request) + ":threads",
        per_seconds=3600,
        max_hits=settings.widget_threads_per_ip_per_hour,
    )
    limit(
        db,
        f"tenant:{tenant_id}:threads",
        per_seconds=86400,
        max_hits=settings.widget_threads_per_tenant_per_day,
    )
    set_tenant(db, str(tenant_id))
    new = conversations.start_thread(
        db, tenant_id, name=body.name, email=body.email, body=body.body
    )
    drafts.request_draft(db, tenant_id, new.thread_id, version=1)
    drain_soon(tasks)
    return Opened(thread_id=new.thread_id, token=new.token)
