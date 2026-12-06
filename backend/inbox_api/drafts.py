"""Drafts: the agent writes the reply; it goes out on its own or after a person.

- draft_reply jobs run the agent and save a draft for one thread version.
  The model is called outside any transaction; the draft is saved only if
  the thread has not moved on meanwhile.
- Approving is the only step with side effects: in one transaction it checks
  the slot again, creates the booking, sends the reply and queues the email.
- Unless the business reviews replies first, the assistant approves its own
  draft right away, through that same step (decisión 0019). It does not when a
  check failed, or when the conversation already has an appointment coming up:
  those wait for a person.
"""

import uuid
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from psycopg import errors as pg
from sqlalchemy import Connection, bindparam, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError

from inbox_api import conversations, scheduling
from inbox_api.agent import loop
from inbox_api.agent.openai_compat import OpenAICompatible
from inbox_api.agent.prompt import system_prompt
from inbox_api.agent.provider import Message, ModelProvider, ModelUnavailable, QuotaExhausted
from inbox_api.agent.tools import RunContext
from inbox_api.db import app_transaction
from inbox_api.http.errors import ApiError
from inbox_api.jobs.queue import Job, RetryLater, enqueue, handler
from inbox_api.settings import get_settings

HISTORY = 20

# Who approved, booked and wrote what the assistant sent on its own.
ASSISTANT = "assistant"

_override: ModelProvider | None = None


def use_provider(provider: ModelProvider | None) -> None:
    """Tests and local development swap the model here."""
    global _override
    _override = provider


@lru_cache
def _configured_provider() -> ModelProvider:
    settings = get_settings()
    if settings.llm_fake:
        from inbox_api.agent.fake import ScriptedProvider, receptionist

        return ScriptedProvider(receptionist)
    assert settings.llm_api_key
    return OpenAICompatible(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        models=settings.llm_models,
        embedding_model=settings.embedding_model,
    )


def provider() -> ModelProvider | None:
    if _override is not None:
        return _override
    return _configured_provider() if get_settings().agent_configured else None


# ------------------------------------------------------------ queueing


def request_draft(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID, version: int) -> None:
    """Queues a draft for this thread version, if the business uses the assistant."""
    if provider() is None:
        return
    enabled = db.execute(
        text("select assistant_enabled from tenants where id = :t"), {"t": tenant_id}
    ).scalar_one()
    if not enabled:
        return
    enqueue(
        db,
        "draft_reply",
        {"thread_id": str(thread_id), "version": version},
        idempotency_key=f"{thread_id}:v{version}",
        tenant_id=tenant_id,
    )


def supersede_pending(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID) -> None:
    db.execute(
        text(
            "update drafts set status = 'superseded'"
            " where tenant_id = :t and thread_id = :th and status = 'pending'"
        ),
        {"t": tenant_id, "th": thread_id},
    )


# ------------------------------------------------------------ the job


def _record_run(
    db: Connection,
    tenant_id: uuid.UUID,
    thread_id: uuid.UUID,
    version: int,
    *,
    outcome: str,
    result: loop.RunResult | None = None,
    error: str | None = None,
    latency_ms: int | None = None,
) -> uuid.UUID:
    run_id = uuid.uuid4()
    db.execute(
        text(
            "insert into agent_runs (id, tenant_id, thread_id, thread_version, model,"
            " prompt_tokens, completion_tokens, latency_ms, steps, outcome, error)"
            " values (:id, :t, :th, :v, :model, :pt, :ct, :ms, :steps, :outcome, :error)"
        ).bindparams(bindparam("steps", type_=JSONB)),
        {
            "id": run_id,
            "t": tenant_id,
            "th": thread_id,
            "v": version,
            "model": result.model if result else None,
            "pt": result.usage.prompt_tokens if result else None,
            "ct": result.usage.completion_tokens if result else None,
            "ms": latency_ms,
            "steps": result.steps if result else [],
            "outcome": outcome,
            "error": error,
        },
    )
    return run_id


@handler("draft_reply")
def handle_draft_reply(job: Job) -> None:
    model = provider()
    if model is None:
        return
    tenant_id = job.tenant_id
    thread_id = uuid.UUID(job.payload["thread_id"])
    version = int(job.payload["version"])
    settings = get_settings()
    now = datetime.now(UTC)

    # 1. Read what the agent needs, in a short transaction.
    with app_transaction(tenant_id=str(tenant_id)) as db:
        head = db.execute(
            text(
                "select th.version, t.name as business, t.assistant_enabled, t.is_demo,"
                " t.review_replies,"
                " coalesce((select plan from subscriptions s where s.tenant_id = t.id), 'free')"
                "   as plan,"
                " c.display_name as customer"
                " from threads th join tenants t on t.id = th.tenant_id"
                " join contacts c on c.tenant_id = th.tenant_id and c.id = th.contact_id"
                " where th.tenant_id = :t and th.id = :th"
            ),
            {"t": tenant_id, "th": thread_id},
        ).one_or_none()
        if head is None or head.version != version or not head.assistant_enabled:
            return  # the thread moved on, or was deleted: a newer job handles it
        exists = db.execute(
            text(
                "select 1 from drafts where tenant_id = :t and thread_id = :th"
                " and thread_version = :v and status in ('pending', 'approved', 'edited')"
            ),
            {"t": tenant_id, "th": thread_id, "v": version},
        ).first()
        if exists:
            return  # already drafted: this job ran before
        # The business's own limit first: `all` stops at the first refusal, so a
        # business over its limit does not use up everyone's daily budget.
        within_budget = all(
            db.execute(
                text("select hit_rate_limit(:scope, 86400, :limit)"),
                {"scope": scope, "limit": limit},
            ).scalar_one()
            for scope, limit in (
                (
                    f"agent:tenant:{tenant_id}",
                    settings.agent_runs_per_demo_per_day
                    if head.is_demo
                    else settings.agent_runs_per_pro_per_day
                    if head.plan == "pro"
                    else settings.agent_runs_per_tenant_per_day,
                ),
                ("agent:global", settings.agent_runs_per_day),
            )
        )
        if not within_budget:
            _record_run(db, tenant_id, thread_id, version, outcome="quota_exhausted")
            return
        tz = scheduling.tenant_timezone(db, tenant_id)
        rows = db.execute(
            text(
                "select direction, body from messages where tenant_id = :t and thread_id = :th"
                " order by created_at desc, id desc limit :n"
            ),
            {"t": tenant_id, "th": thread_id, "n": HISTORY},
        ).all()
    conversation: list[Message] = [
        {"role": "user" if r.direction == "inbound" else "assistant", "content": r.body}
        for r in reversed(rows)
    ]

    # 2. Run the agent, outside any transaction.
    ctx = RunContext(tenant_id=tenant_id, tz=tz, now=now, provider=model)
    sends_itself = not head.review_replies
    system = (
        system_prompt(head.business, tz, now, sends_itself=sends_itself)
        + f"The customer's name is {head.customer}.\n"
    )
    started = datetime.now(UTC)
    try:
        result = loop.run(ctx, system, conversation)
    except QuotaExhausted as exc:
        with app_transaction(tenant_id=str(tenant_id)) as db:
            _record_run(
                db, tenant_id, thread_id, version, outcome="quota_exhausted", error=str(exc)
            )
        return
    except ModelUnavailable as exc:
        raise RetryLater(str(exc)) from exc
    latency = int((datetime.now(UTC) - started).total_seconds() * 1000)

    # 3. Save it, if the thread is still where it was.
    with app_transaction(tenant_id=str(tenant_id)) as db:
        current = db.execute(
            text("select version from threads where tenant_id = :t and id = :th for update"),
            {"t": tenant_id, "th": thread_id},
        ).scalar_one_or_none()
        run_id = _record_run(
            db, tenant_id, thread_id, version, outcome=result.outcome, result=result,
            latency_ms=latency,
        )  # fmt: skip
        if current != version:
            return
        supersede_pending(db, tenant_id, thread_id)
        reasons = list(result.needs_human_reasons)
        send = sends_itself and result.safe_to_send
        books = any(a.get("type") == "create_booking" for a in result.proposed_actions)
        if send and books and _has_upcoming_booking(db, tenant_id, thread_id):
            # Changing or adding to an appointment is the team's call: the assistant
            # cannot cancel, and a second booking may be a mistake or an attack.
            reasons.append("Ya tiene una cita pendiente en esta conversación.")
            send = False
        draft_id = db.execute(
            text(
                "insert into drafts (tenant_id, thread_id, thread_version, run_id, body,"
                " citations, proposed_actions, needs_human_reason)"
                " values (:t, :th, :v, :run, :body, :citations, :actions, :reason)"
                " returning id"
            ).bindparams(bindparam("citations", type_=JSONB), bindparam("actions", type_=JSONB)),
            {
                "t": tenant_id,
                "th": thread_id,
                "v": version,
                "run": run_id,
                "body": result.reply,
                "citations": result.citations,
                "actions": result.proposed_actions,
                "reason": " ".join(reasons) or None,
            },
        ).scalar_one()
        db.execute(
            text(
                "update threads set status = 'awaiting_approval'"
                " where tenant_id = :t and id = :th and status <> 'closed'"
            ),
            {"t": tenant_id, "th": thread_id},
        )
        if send:
            _send_now(db, tenant_id, thread_id, draft_id, version, handed_over=bool(reasons))


def _send_now(
    db: Connection,
    tenant_id: uuid.UUID,
    thread_id: uuid.UUID,
    draft_id: uuid.UUID,
    version: int,
    *,
    handed_over: bool,
) -> None:
    """The assistant approves its own draft. If it cannot, the draft waits for a person."""
    try:
        with db.begin_nested():
            approve(
                db,
                tenant_id,
                draft_id,
                expected_version=version,
                edited_body=None,
                user_id=ASSISTANT,
                user_name=None,
            )
    except ApiError:
        return  # the slot was taken meanwhile: a person picks another
    if handed_over:
        # The reply said the team will confirm: the conversation stays theirs to answer.
        db.execute(
            text("update threads set status = 'open' where tenant_id = :t and id = :th"),
            {"t": tenant_id, "th": thread_id},
        )


def _has_upcoming_booking(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID) -> bool:
    return bool(
        db.execute(
            text(
                "select exists (select 1 from bookings b"
                " join drafts d on d.tenant_id = b.tenant_id and d.id = b.draft_id"
                " where b.tenant_id = :t and d.thread_id = :th and b.status = 'confirmed'"
                " and upper(b.during) > now())"
            ),
            {"t": tenant_id, "th": thread_id},
        ).scalar_one()
    )


# ------------------------------------------------------------ decisions


def approve(
    db: Connection,
    tenant_id: uuid.UUID,
    draft_id: uuid.UUID,
    *,
    expected_version: int,
    edited_body: str | None,
    user_id: str,
    user_name: str | None,
) -> uuid.UUID:
    """Sends the draft (as written or edited) and books what it proposed. Returns the thread.

    With no user_name it is the assistant sending its own draft.

    Approving an already approved draft again is a no-op, so a retried request is safe.
    """
    draft = db.execute(
        text(
            "select d.*, th.version as thread_now, th.contact_id from drafts d"
            " join threads th on th.tenant_id = d.tenant_id and th.id = d.thread_id"
            " where d.tenant_id = :t and d.id = :id for update of d, th"
        ),
        {"t": tenant_id, "id": draft_id},
    ).one_or_none()
    if draft is None:
        raise ApiError(404, "draft-not-found", "Draft not found")
    if draft.status in ("approved", "edited"):
        return uuid.UUID(str(draft.thread_id))
    if draft.status != "pending":
        raise ApiError(409, "draft-not-pending", "This draft was already decided or replaced")
    if draft.thread_now != draft.thread_version or expected_version != draft.thread_version:
        supersede_pending(db, tenant_id, draft.thread_id)
        raise ApiError(409, "draft-superseded", "The customer wrote again after this draft")

    for action in draft.proposed_actions:
        if action.get("type") == "create_booking":
            _book(db, tenant_id, draft, action, user_id)

    body = (edited_body or "").strip() or draft.body
    db.execute(
        text(
            "update drafts set status = :status, decided_by = :uid, decided_at = now()"
            " where tenant_id = :t and id = :id"
        ),
        {
            "status": "edited" if body != draft.body else "approved",
            "uid": user_id,
            "t": tenant_id,
            "id": draft_id,
        },
    )
    conversations.reply(
        db,
        tenant_id,
        draft.thread_id,
        message_id=uuid.uuid4(),
        body=body,
        author_user_id=user_id if user_name is not None else None,
        author_name=user_name,
        draft_id=draft_id,
    )
    return uuid.UUID(str(draft.thread_id))


def _book(
    db: Connection, tenant_id: uuid.UUID, draft: Any, action: dict[str, Any], user: str
) -> None:
    service = scheduling.active_service(db, tenant_id, uuid.UUID(action["service_id"]))
    start = datetime.fromisoformat(action["start"])
    resource_id = uuid.UUID(action["resource_id"])
    if (
        service is None
        or scheduling.free_resource_at(db, tenant_id, service, start, resource_id) is None
    ):
        raise ApiError(409, "slot-taken", "That time is no longer free")
    end = start + (datetime.fromisoformat(action["end"]) - start)
    try:
        with db.begin_nested():
            db.execute(
                text(
                    "insert into bookings (tenant_id, service_id, resource_id, contact_id,"
                    " during, draft_id, created_by)"
                    " values (:t, :s, :r, :c, tstzrange(:start, :end, '[)'), :d, :by)"
                ),
                {
                    "t": tenant_id,
                    "s": service.id,
                    "r": resource_id,
                    "c": draft.contact_id,
                    "start": start,
                    "end": end,
                    "d": draft.id,
                    "by": user,
                },
            )
    except IntegrityError as exc:
        # The exclusion constraint: someone took the slot in the meantime.
        if isinstance(exc.orig, pg.ExclusionViolation):
            raise ApiError(409, "slot-taken", "That time is no longer free") from exc
        raise


def reject(db: Connection, tenant_id: uuid.UUID, draft_id: uuid.UUID, user_id: str) -> uuid.UUID:
    row = db.execute(
        text(
            "update drafts set status = 'rejected', decided_by = :uid, decided_at = now()"
            " where tenant_id = :t and id = :id and status = 'pending' returning thread_id"
        ),
        {"uid": user_id, "t": tenant_id, "id": draft_id},
    ).one_or_none()
    if row is None:
        raise ApiError(409, "draft-not-pending", "This draft was already decided or replaced")
    db.execute(
        text(
            "update threads set status = 'open'"
            " where tenant_id = :t and id = :th and status = 'awaiting_approval'"
        ),
        {"t": tenant_id, "th": row.thread_id},
    )
    return uuid.UUID(str(row.thread_id))


def regenerate(db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID) -> None:
    """Throws away the pending draft and asks for a new one for the same version."""
    version = db.execute(
        text("select version from threads where tenant_id = :t and id = :id for update"),
        {"t": tenant_id, "id": thread_id},
    ).scalar_one_or_none()
    if version is None:
        raise ApiError(404, "thread-not-found", "Conversation not found")
    if provider() is None:
        raise ApiError(409, "assistant-not-configured", "The assistant is not available")
    supersede_pending(db, tenant_id, thread_id)
    enqueue(
        db,
        "draft_reply",
        {"thread_id": str(thread_id), "version": version},
        idempotency_key=f"{thread_id}:v{version}:again:{uuid.uuid4()}",
        tenant_id=tenant_id,
    )
