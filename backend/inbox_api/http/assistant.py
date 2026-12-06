"""The assistant in the inbox: drafts, their reasons, the business's notes, bookings."""

import hashlib
import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Query, Response, status
from psycopg import errors as pg
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import bindparam, text
from sqlalchemy.exc import IntegrityError

from inbox_api import drafts, scheduling
from inbox_api.db import app_transaction
from inbox_api.domain.chunking import chunks
from inbox_api.http.deps import CurrentMember, UserDb
from inbox_api.http.errors import ApiError
from inbox_api.http.inbox import ThreadDetail, thread_detail
from inbox_api.jobs.queue import GiveUp, Job, RetryLater, drain, enqueue, handler

router = APIRouter(prefix="/tenants/{tenant_id}")


# ----------------------------------------------------------------- drafts


class Approval(BaseModel):
    expected_version: int
    body: Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=4000)] = Field(
        default=None, description="Edited text; omit to send the draft as written"
    )


@router.post("/drafts/{draft_id}:approve")
def approve_draft(
    draft_id: uuid.UUID,
    body: Approval,
    member: CurrentMember,
    db: UserDb,
    tasks: BackgroundTasks,
) -> ThreadDetail:
    thread_id = drafts.approve(
        db,
        member.tenant_id,
        draft_id,
        expected_version=body.expected_version,
        edited_body=body.body,
        user_id=member.user.id,
        user_name=member.user.name,
    )
    tasks.add_task(drain, limit=5, budget_seconds=10)
    return thread_detail(db, member.tenant_id, thread_id)


@router.post("/drafts/{draft_id}:reject")
def reject_draft(draft_id: uuid.UUID, member: CurrentMember, db: UserDb) -> ThreadDetail:
    thread_id = drafts.reject(db, member.tenant_id, draft_id, member.user.id)
    return thread_detail(db, member.tenant_id, thread_id)


@router.post("/threads/{thread_id}/drafts:regenerate", status_code=status.HTTP_202_ACCEPTED)
def regenerate_draft(
    thread_id: uuid.UUID, member: CurrentMember, db: UserDb, tasks: BackgroundTasks
) -> ThreadDetail:
    drafts.regenerate(db, member.tenant_id, thread_id)
    tasks.add_task(drain, limit=3, budget_seconds=40)
    return thread_detail(db, member.tenant_id, thread_id)


class RunOut(BaseModel):
    id: uuid.UUID
    model: str | None
    outcome: str
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int | None
    steps: list[Any]
    created_at: datetime


@router.get("/agent-runs/{run_id}")
def get_run(run_id: uuid.UUID, member: CurrentMember, db: UserDb) -> RunOut:
    """What the assistant did for a draft: the "Why?" panel."""
    row = db.execute(
        text(
            "select id, model, outcome, prompt_tokens, completion_tokens, latency_ms, steps,"
            " created_at from agent_runs where tenant_id = :t and id = :id"
        ),
        {"t": member.tenant_id, "id": run_id},
    ).one_or_none()
    if row is None:
        raise ApiError(404, "run-not-found", "Not found")
    return RunOut.model_validate(row._asdict())


# --------------------------------------------------------------- knowledge

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
MAX_DOCUMENTS = 20
MAX_TOTAL_CHARS = 1_000_000


class DocumentIn(BaseModel):
    title: Title
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200_000)
    ]


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    status: Literal["pending", "ready", "failed"]
    characters: int
    created_at: datetime


class DocumentDetail(DocumentOut):
    content: str


def _documents(db: Any, tenant_id: uuid.UUID) -> list[DocumentOut]:
    rows = db.execute(
        text(
            "select id, title, status, length(content) as characters, created_at"
            " from knowledge_documents where tenant_id = :t order by created_at desc, id"
        ),
        {"t": tenant_id},
    ).all()
    return [DocumentOut.model_validate(r._asdict()) for r in rows]


@router.get("/knowledge/documents")
def list_documents(member: CurrentMember, db: UserDb) -> list[DocumentOut]:
    return _documents(db, member.tenant_id)


@router.get("/knowledge/documents/{document_id}")
def get_document(document_id: uuid.UUID, member: CurrentMember, db: UserDb) -> DocumentDetail:
    row = db.execute(
        text(
            "select id, title, status, length(content) as characters, created_at, content"
            " from knowledge_documents where tenant_id = :t and id = :id"
        ),
        {"t": member.tenant_id, "id": document_id},
    ).one_or_none()
    if row is None:
        raise ApiError(404, "document-not-found", "Not found")
    return DocumentDetail.model_validate(row._asdict())


@router.post("/knowledge/documents", status_code=status.HTTP_201_CREATED)
def add_document(
    body: DocumentIn, member: CurrentMember, db: UserDb, tasks: BackgroundTasks
) -> DocumentOut:
    """Stores the text and queues its embedding; the assistant can use it once ready."""
    member.require_owner()
    count, total = db.execute(
        text(
            "select count(*), coalesce(sum(length(content)), 0) from knowledge_documents"
            " where tenant_id = :t"
        ),
        {"t": member.tenant_id},
    ).one()
    if count >= MAX_DOCUMENTS or total + len(body.content) > MAX_TOTAL_CHARS:
        raise ApiError(409, "knowledge-full", "There is no room for more notes")
    try:
        with db.begin_nested():
            document_id = db.execute(
                text(
                    "insert into knowledge_documents (tenant_id, title, content, content_sha256)"
                    " values (:t, :title, :content, :hash) returning id"
                ),
                {
                    "t": member.tenant_id,
                    "title": body.title,
                    "content": body.content,
                    "hash": hashlib.sha256(body.content.encode()).digest(),
                },
            ).scalar_one()
    except IntegrityError as exc:
        if isinstance(exc.orig, pg.UniqueViolation):
            raise ApiError(409, "document-duplicate", "This text is already there") from exc
        raise
    enqueue(
        db,
        "embed_document",
        {"document_id": str(document_id)},
        idempotency_key=str(document_id),
        tenant_id=member.tenant_id,
    )
    tasks.add_task(drain, limit=3, budget_seconds=30)
    return next(d for d in _documents(db, member.tenant_id) if d.id == document_id)


@router.delete("/knowledge/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, member: CurrentMember, db: UserDb) -> Response:
    member.require_owner()
    deleted = db.execute(
        text("delete from knowledge_documents where tenant_id = :t and id = :id"),
        {"t": member.tenant_id, "id": document_id},
    ).rowcount
    if deleted == 0:
        raise ApiError(404, "document-not-found", "Not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@handler("embed_document")
def handle_embed_document(job: Job) -> None:
    from pgvector.sqlalchemy import Vector

    from inbox_api.agent.provider import ModelUnavailable, QuotaExhausted

    model = drafts.provider()
    if model is None:
        raise GiveUp("no model configured")
    document_id = uuid.UUID(job.payload["document_id"])
    with app_transaction(tenant_id=str(job.tenant_id)) as db:
        content = db.execute(
            text("select content from knowledge_documents where tenant_id = :t and id = :id"),
            {"t": job.tenant_id, "id": document_id},
        ).scalar_one_or_none()
    if content is None:
        return  # deleted meanwhile
    pieces = chunks(content)
    try:
        vectors = [
            v
            for start in range(0, len(pieces), 50)
            for v in model.embed(pieces[start : start + 50])
        ]
    except (ModelUnavailable, QuotaExhausted) as exc:
        raise RetryLater(str(exc)) from exc
    with app_transaction(tenant_id=str(job.tenant_id)) as db:
        db.execute(
            text("delete from knowledge_chunks where tenant_id = :t and document_id = :d"),
            {"t": job.tenant_id, "d": document_id},
        )
        if pieces:
            db.execute(
                text(
                    "insert into knowledge_chunks"
                    " (tenant_id, document_id, ordinal, content, embedding)"
                    " values (:t, :d, :n, :content, :embedding)"
                ).bindparams(bindparam("embedding", type_=Vector(768))),
                [
                    {
                        "t": job.tenant_id,
                        "d": document_id,
                        "n": n,
                        "content": piece,
                        "embedding": vector,
                    }
                    for n, (piece, vector) in enumerate(zip(pieces, vectors, strict=True))
                ],
            )
        db.execute(
            text(
                "update knowledge_documents set status = 'ready' where tenant_id = :t and id = :d"
            ),
            {"t": job.tenant_id, "d": document_id},
        )


# ---------------------------------------------------------------- bookings


class BookingOut(BaseModel):
    id: uuid.UUID
    start: datetime
    end: datetime
    status: Literal["confirmed", "cancelled"]
    service: str
    resource: str
    contact_name: str
    thread_id: uuid.UUID | None


@router.get("/bookings")
def list_bookings(
    member: CurrentMember,
    db: UserDb,
    from_: Annotated[date, Query(alias="from")],
    days: Annotated[int, Query(ge=1, le=31)] = 7,
) -> list[BookingOut]:
    tz = scheduling.tenant_timezone(db, member.tenant_id)
    start = datetime.combine(from_, datetime.min.time(), tzinfo=tz)
    rows = db.execute(
        text(
            "select b.id, lower(b.during) as start, upper(b.during) as end, b.status,"
            " s.name as service, r.name as resource, c.display_name as contact_name,"
            " d.thread_id"
            " from bookings b"
            " join services s on s.tenant_id = b.tenant_id and s.id = b.service_id"
            " join resources r on r.tenant_id = b.tenant_id and r.id = b.resource_id"
            " join contacts c on c.tenant_id = b.tenant_id and c.id = b.contact_id"
            " left join drafts d on d.tenant_id = b.tenant_id and d.id = b.draft_id"
            " where b.tenant_id = :t and b.during && tstzrange(:start, :end, '[)')"
            " order by lower(b.during), b.id"
        ),
        {"t": member.tenant_id, "start": start, "end": start + timedelta(days=days)},
    ).all()
    return [
        BookingOut.model_validate(
            {**r._asdict(), "start": r.start.astimezone(tz), "end": r.end.astimezone(tz)}
        )
        for r in rows
    ]


@router.post("/bookings/{booking_id}:cancel")
def cancel_booking(booking_id: uuid.UUID, member: CurrentMember, db: UserDb) -> Response:
    """Frees the slot. The customer is not told automatically: reply in the conversation."""
    changed = db.execute(
        text(
            "update bookings set status = 'cancelled'"
            " where tenant_id = :t and id = :id and status = 'confirmed'"
        ),
        {"t": member.tenant_id, "id": booking_id},
    ).rowcount
    if changed == 0:
        raise ApiError(404, "booking-not-found", "No confirmed booking with this id")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ usage


class Usage(BaseModel):
    runs_today: int = Field(description="Assistant runs since midnight UTC")
    runs_limit: int
    drafts_sent_by_assistant: int = Field(
        description="Last 30 days, sent by the assistant itself, with no person in between"
    )
    drafts_approved: int = Field(description="Last 30 days, a person sent them as written")
    drafts_edited: int = Field(description="Last 30 days, sent after a person changed them")
    drafts_rejected: int
    drafts_needing_review: int = Field(description="Flagged for a person by the checks")
    median_minutes_to_decision: float | None


@router.get("/usage")
def usage(member: CurrentMember, db: UserDb) -> Usage:
    """How the assistant is doing. The edited share is its honest quality measure."""
    from inbox_api.settings import get_settings

    settings = get_settings()
    row = db.execute(
        text(
            "select"
            " (select count(*) from agent_runs where tenant_id = :t"
            "   and created_at >= date_trunc('day', now() at time zone 'utc') at time zone 'utc'"
            "   and outcome <> 'quota_exhausted') as runs_today,"
            " (select is_demo from tenants where id = :t) as is_demo,"
            " coalesce((select plan from subscriptions where tenant_id = :t), 'free') as plan,"
            " count(*) filter (where decided_by = :assistant) as by_assistant,"
            " count(*) filter (where status = 'approved' and decided_by <> :assistant)"
            "   as approved,"
            " count(*) filter (where status = 'edited') as edited,"
            " count(*) filter (where status = 'rejected') as rejected,"
            " count(*) filter (where needs_human_reason is not null) as needing_review,"
            " percentile_cont(0.5) within group ("
            "   order by extract(epoch from decided_at - created_at) / 60"
            " ) filter (where decided_at is not null and decided_by <> :assistant)"
            "   as median_minutes"
            " from drafts where tenant_id = :t and created_at > now() - interval '30 days'"
        ),
        {"t": member.tenant_id, "assistant": drafts.ASSISTANT},
    ).one()
    return Usage(
        runs_today=row.runs_today,
        runs_limit=settings.agent_runs_per_demo_per_day
        if row.is_demo
        else settings.agent_runs_per_pro_per_day
        if row.plan == "pro"
        else settings.agent_runs_per_tenant_per_day,
        drafts_sent_by_assistant=row.by_assistant,
        drafts_approved=row.approved,
        drafts_edited=row.edited,
        drafts_rejected=row.rejected,
        drafts_needing_review=row.needing_review,
        median_minutes_to_decision=round(row.median_minutes, 1)
        if row.median_minutes is not None
        else None,
    )
