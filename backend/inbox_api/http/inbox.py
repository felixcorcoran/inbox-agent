"""The team's inbox: conversations, replies, the widget's settings, and live updates."""

import base64
import json
import secrets
import time
import uuid
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy import Connection, text

from inbox_api import conversations
from inbox_api.db import app_transaction
from inbox_api.http.deps import CurrentMember, UserDb
from inbox_api.http.errors import ApiError
from inbox_api.jobs.queue import drain

router = APIRouter(prefix="/tenants/{tenant_id}")

PAGE_SIZE = 30
ThreadStatus = Literal["open", "awaiting_approval", "answered", "closed"]


# ------------------------------------------------------------ conversations


class ThreadSummary(BaseModel):
    id: uuid.UUID
    contact_name: str
    status: ThreadStatus
    last_message_at: datetime
    preview: str
    last_direction: Literal["inbound", "outbound"]
    last_by_assistant: bool = Field(description="The last message was sent by the assistant")


class ThreadPage(BaseModel):
    threads: list[ThreadSummary]
    next_before: str | None = Field(
        description="Pass as `before` to get the next page; null on the last one"
    )


class MessageOut(BaseModel):
    id: uuid.UUID
    direction: Literal["inbound", "outbound"]
    body: str
    author_name: str | None
    created_at: datetime


class CitationOut(BaseModel):
    chunk_id: str
    quote: str


class ProposedBooking(BaseModel):
    type: Literal["create_booking"]
    service_id: uuid.UUID
    resource_id: uuid.UUID
    start: datetime
    end: datetime
    service: str
    resource: str


class DraftOut(BaseModel):
    id: uuid.UUID
    thread_version: int
    run_id: uuid.UUID
    body: str
    citations: list[CitationOut]
    proposed_actions: list[ProposedBooking]
    needs_human_reason: str | None
    created_at: datetime


class ThreadDetail(BaseModel):
    id: uuid.UUID
    status: ThreadStatus
    version: int = Field(description="Send back with a reply: it changes when the customer writes")
    contact_name: str
    contact_email: str | None
    created_at: datetime
    messages: list[MessageOut]
    draft: DraftOut | None = Field(description="The assistant's pending draft, if any")
    assistant_working: bool = Field(description="A draft is being prepared right now")


class Reply(BaseModel):
    id: uuid.UUID = Field(description="Chosen by the client, so a retried request saves it once")
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    expected_version: int


class StatusChange(BaseModel):
    status: Literal["open", "closed"]


def _cursor(at: datetime, thread_id: uuid.UUID) -> str:
    # base64url: an ISO timestamp's "+" would turn into a space in a query string.
    return base64.urlsafe_b64encode(f"{at.isoformat()}|{thread_id}".encode()).decode()


def _parse_cursor(value: str) -> tuple[datetime, uuid.UUID]:
    try:
        at, thread_id = base64.urlsafe_b64decode(value.encode()).decode().split("|")
        return datetime.fromisoformat(at), uuid.UUID(thread_id)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(422, "invalid-cursor", "This page cursor is not valid") from exc


@router.get("/threads")
def list_threads(
    member: CurrentMember,
    db: UserDb,
    status_: Annotated[
        Literal["needs_reply", "answered", "closed", "all"], Query(alias="status")
    ] = "needs_reply",
    before: str | None = None,
) -> ThreadPage:
    """Newest activity first, a page at a time (keyset pagination: no OFFSET)."""
    statuses = {
        "needs_reply": ["open", "awaiting_approval"],
        "answered": ["answered"],
        "closed": ["closed"],
        "all": ["open", "awaiting_approval", "answered", "closed"],
    }[status_]
    before_at, before_id = _parse_cursor(before) if before else (None, None)
    rows = db.execute(
        text(
            "select th.id, c.display_name as contact_name, th.status, th.last_message_at,"
            " left(m.body, 140) as preview, m.direction as last_direction,"
            " m.direction = 'outbound' and m.author_user_id is null as last_by_assistant"
            " from threads th"
            " join contacts c on c.tenant_id = th.tenant_id and c.id = th.contact_id"
            " cross join lateral ("
            "   select body, direction, author_user_id from messages"
            "   where tenant_id = th.tenant_id and thread_id = th.id"
            "   order by created_at desc, id desc limit 1"
            " ) m"
            " where th.tenant_id = :t and th.status = any(:statuses)"
            " and (cast(:before_at as timestamptz) is null"
            "      or (th.last_message_at, th.id) < (:before_at, :before_id))"
            " order by th.last_message_at desc, th.id desc"
            " limit :limit"
        ),
        {
            "t": member.tenant_id,
            "statuses": statuses,
            "before_at": before_at,
            "before_id": before_id,
            "limit": PAGE_SIZE + 1,
        },
    ).all()
    page = [ThreadSummary.model_validate(r._asdict()) for r in rows[:PAGE_SIZE]]
    more = len(rows) > PAGE_SIZE
    return ThreadPage(
        threads=page,
        next_before=_cursor(page[-1].last_message_at, page[-1].id) if more else None,
    )


def thread_detail(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID) -> ThreadDetail:
    head = db.execute(
        text(
            "select th.id, th.status, th.version, th.created_at,"
            " c.display_name as contact_name, c.email as contact_email"
            " from threads th"
            " join contacts c on c.tenant_id = th.tenant_id and c.id = th.contact_id"
            " where th.tenant_id = :t and th.id = :id"
        ),
        {"t": tenant_id, "id": thread_id},
    ).one_or_none()
    if head is None:
        raise ApiError(404, "thread-not-found", "Conversation not found")
    messages = db.execute(
        text(
            "select id, direction, body, author_name, created_at from messages"
            " where tenant_id = :t and thread_id = :id order by created_at, id"
        ),
        {"t": tenant_id, "id": thread_id},
    ).all()
    return ThreadDetail(
        **head._asdict(),
        messages=[MessageOut.model_validate(m._asdict()) for m in messages],
        draft=_pending_draft(db, tenant_id, thread_id),
        assistant_working=_assistant_working(db, tenant_id, thread_id),
    )


def _pending_draft(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID) -> DraftOut | None:
    row = db.execute(
        text(
            "select id, thread_version, run_id, body, citations, proposed_actions,"
            " needs_human_reason, created_at from drafts"
            " where tenant_id = :t and thread_id = :th and status = 'pending'"
        ),
        {"t": tenant_id, "th": thread_id},
    ).one_or_none()
    return DraftOut.model_validate(row._asdict()) if row else None


def _assistant_working(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID) -> bool:
    return bool(
        db.execute(
            text(
                "select exists (select 1 from jobs where tenant_id = :t and kind = 'draft_reply'"
                " and payload->>'thread_id' = :th and status in ('queued', 'running'))"
            ),
            {"t": tenant_id, "th": str(thread_id)},
        ).scalar_one()
    )


@router.get("/threads/{thread_id}")
def get_thread(thread_id: uuid.UUID, member: CurrentMember, db: UserDb) -> ThreadDetail:
    return thread_detail(db, member.tenant_id, thread_id)


@router.post("/threads/{thread_id}/replies", status_code=status.HTTP_201_CREATED)
def reply(
    thread_id: uuid.UUID,
    body: Reply,
    member: CurrentMember,
    db: UserDb,
    tasks: BackgroundTasks,
) -> ThreadDetail:
    current = db.execute(
        text("select version from threads where tenant_id = :t and id = :id for update"),
        {"t": member.tenant_id, "id": thread_id},
    ).scalar_one_or_none()
    if current is None:
        raise ApiError(404, "thread-not-found", "Conversation not found")
    saved = conversations.reply(
        db,
        member.tenant_id,
        thread_id,
        message_id=body.id,
        body=body.body,
        author_user_id=member.user.id,
        author_name=member.user.name,
    )
    # A retry of a reply that was already saved is fine whatever happened since;
    # a new reply written before reading the customer's latest message is not.
    if saved and current != body.expected_version:
        raise ApiError(
            409,
            "thread-changed",
            "The customer wrote again: read the new message before replying",
        )
    tasks.add_task(drain, limit=5, budget_seconds=10)
    return thread_detail(db, member.tenant_id, thread_id)


@router.patch("/threads/{thread_id}")
def change_status(
    thread_id: uuid.UUID, body: StatusChange, member: CurrentMember, db: UserDb
) -> ThreadDetail:
    """Close a conversation that needs nothing more, or reopen it."""
    changed = db.execute(
        text(
            "update threads set status = case when :status = 'closed' then 'closed'"
            "   when exists (select 1 from messages m where m.tenant_id = threads.tenant_id"
            "     and m.thread_id = threads.id and m.direction = 'outbound') then 'answered'"
            "   else 'open' end"
            " where tenant_id = :t and id = :id"
        ),
        {"status": body.status, "t": member.tenant_id, "id": thread_id},
    ).rowcount
    if changed == 0:
        raise ApiError(404, "thread-not-found", "Conversation not found")
    return thread_detail(db, member.tenant_id, thread_id)


# ------------------------------------------------------------------ widget


def normalized_origin(value: str) -> str:
    """https://example.com, without path or trailing slash. http only for localhost."""
    parts = urlsplit(value.strip())
    local = parts.hostname in ("localhost", "127.0.0.1")
    if (
        parts.scheme not in ("https", "http")
        or (parts.scheme == "http" and not local)
        or not parts.hostname
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
        or parts.username
    ):
        raise ValueError(f"not a website address: {value}")
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{parts.hostname}{port}"


Origin = Annotated[str, AfterValidator(normalized_origin)]


class WidgetSettings(BaseModel):
    public_key: str
    allowed_origins: list[str]
    active: bool


class WidgetUpdate(BaseModel):
    allowed_origins: list[Origin] = Field(max_length=10)
    active: bool = True


def new_public_key() -> str:
    return "w_" + secrets.token_urlsafe(18)


def read_widget(db: Connection, tenant_id: uuid.UUID) -> WidgetSettings | None:
    row = db.execute(
        text("select public_key, allowed_origins, active from widgets where tenant_id = :t"),
        {"t": tenant_id},
    ).one_or_none()
    return WidgetSettings.model_validate(row._asdict()) if row else None


@router.get("/widget")
def get_widget(member: CurrentMember, db: UserDb) -> WidgetSettings:
    widget = read_widget(db, member.tenant_id)
    if widget is None:
        raise ApiError(404, "widget-not-set-up", "The chat has not been set up yet")
    return widget


@router.put("/widget")
def put_widget(body: WidgetUpdate, member: CurrentMember, db: UserDb) -> WidgetSettings:
    """Creates the chat on first use, or updates where it may be shown."""
    member.require_owner()
    origins = sorted(set(body.allowed_origins))
    db.execute(
        text(
            "insert into widgets (public_key, tenant_id, allowed_origins)"
            " values (:key, :t, :origins)"
            " on conflict (tenant_id) do update set allowed_origins = excluded.allowed_origins,"
            " active = :active"
        ),
        {"key": new_public_key(), "t": member.tenant_id, "origins": origins, "active": body.active},
    )
    widget = read_widget(db, member.tenant_id)
    assert widget is not None
    return widget


@router.post("/widget:rotate-key")
def rotate_widget_key(member: CurrentMember, db: UserDb) -> WidgetSettings:
    """A new public key: the old snippet stops working, conversations stay."""
    member.require_owner()
    changed = db.execute(
        text("update widgets set public_key = :key where tenant_id = :t"),
        {"key": new_public_key(), "t": member.tenant_id},
    ).rowcount
    if changed == 0:
        raise ApiError(404, "widget-not-set-up", "The chat has not been set up yet")
    widget = read_widget(db, member.tenant_id)
    assert widget is not None
    return widget


# ------------------------------------------------------------ live updates

STREAM_SECONDS = 55
POLL_SECONDS = 2.0


def _latest_activity(tenant_id: uuid.UUID, user_id: str) -> str | None:
    with app_transaction(user_id=user_id, tenant_id=str(tenant_id)) as db:
        latest = db.execute(
            text(
                "select max(last_message_at)::text || ':' || count(*)::text from threads"
                " where tenant_id = :t"
            ),
            {"t": tenant_id},
        ).scalar_one()
    return str(latest) if latest else None


@router.get(
    "/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
def events(member: CurrentMember, last_seen: str | None = None) -> Response:
    """Server-sent events: `inbox.changed` whenever a conversation moves (decisión 0010).

    It checks every 2 seconds and closes after 55; the browser reconnects.
    Each check is its own short transaction: nothing is held open between them.
    """
    tenant_id, user_id = member.tenant_id, member.user.id

    def stream() -> Iterator[str]:
        seen = last_seen
        deadline = time.monotonic() + STREAM_SECONDS
        yield "retry: 3000\n\n"
        while time.monotonic() < deadline:
            current = _latest_activity(tenant_id, user_id)
            if current != seen:
                seen = current
                yield f"event: inbox.changed\ndata: {json.dumps({'version': current})}\n\n"
            else:
                yield ": still here\n\n"
            time.sleep(POLL_SECONDS)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        # no-transform: a proxy that compresses (Next.js's server does) would
        # otherwise hold events back in its gzip buffer.
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )
