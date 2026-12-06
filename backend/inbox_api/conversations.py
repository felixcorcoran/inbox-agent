"""Conversations: what both the public widget and the team's inbox do to them.

Every function runs inside the caller's transaction, already scoped to one
business by row-level security. Emails are never sent here: they are
enqueued as jobs in the same transaction (decisión 0009), so a message is
never saved without its notification, and a slow email never slows a reply.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text

from inbox_api.adapters.email import Email, EmailRejected, EmailUnavailable, send_email
from inbox_api.jobs.queue import GiveUp, Job, RetryLater, enqueue, handler
from inbox_api.settings import get_settings


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


@dataclass(frozen=True)
class NewThread:
    thread_id: uuid.UUID
    token: str


def start_thread(
    db: Connection, tenant_id: uuid.UUID, *, name: str, email: str | None, body: str
) -> NewThread:
    """A customer's first message. The token is returned once; only its hash is kept."""
    token = secrets.token_urlsafe(32)
    contact_id = db.execute(
        text(
            "insert into contacts (tenant_id, display_name, email)"
            " values (:t, :name, :email) returning id"
        ),
        {"t": tenant_id, "name": name, "email": email},
    ).scalar_one()
    thread_id = db.execute(
        text(
            "insert into threads (tenant_id, contact_id, token_hash)"
            " values (:t, :c, :hash) returning id"
        ),
        {"t": tenant_id, "c": contact_id, "hash": token_hash(token)},
    ).scalar_one()
    message_id = _insert_inbound(db, tenant_id, thread_id, body)
    _notify_team(db, tenant_id, thread_id, message_id, name, body, first=True)
    return NewThread(thread_id=thread_id, token=token)


def add_customer_message(
    db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID, body: str
) -> tuple[uuid.UUID, int]:
    """Another message from the customer: the thread needs an answer again.

    Returns the message and the thread's new version. A pending draft answered
    the previous version, so it is set aside.
    """
    version: int = db.execute(
        text(
            "update threads set version = version + 1, status = 'open', last_message_at = now()"
            " where tenant_id = :t and id = :id returning version"
        ),
        {"t": tenant_id, "id": thread_id},
    ).scalar_one()
    db.execute(
        text(
            "update drafts set status = 'superseded'"
            " where tenant_id = :t and thread_id = :id and status = 'pending'"
        ),
        {"t": tenant_id, "id": thread_id},
    )
    return _insert_inbound(db, tenant_id, thread_id, body), version


def _insert_inbound(
    db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID, body: str
) -> uuid.UUID:
    message_id: uuid.UUID = db.execute(
        text(
            "insert into messages (tenant_id, thread_id, direction, body)"
            " values (:t, :th, 'inbound', :body) returning id"
        ),
        {"t": tenant_id, "th": thread_id, "body": body},
    ).scalar_one()
    return message_id


def _is_demo(db: Connection, tenant_id: uuid.UUID) -> bool:
    return bool(
        db.execute(text("select is_demo from tenants where id = :t"), {"t": tenant_id}).scalar_one()
    )


def _notify_team(
    db: Connection,
    tenant_id: uuid.UUID,
    thread_id: uuid.UUID,
    message_id: uuid.UUID,
    customer: str,
    body: str,
    *,
    first: bool,
) -> None:
    """Emails the owners about a new conversation. Demo businesses never send email."""
    if not first or _is_demo(db, tenant_id):
        return
    owners = db.execute(
        text("select email from memberships where tenant_id = :t and role = 'owner'"),
        {"t": tenant_id},
    ).scalars()
    link = f"{get_settings().app_url}/app/{tenant_id}/bandeja/{thread_id}"
    preview = body if len(body) <= 300 else body[:297] + "…"
    for owner in owners:
        enqueue(
            db,
            "send_email",
            {
                "to": owner,
                "subject": f"Nuevo mensaje de {customer}",
                "text": (
                    f"{customer} ha escrito:\n\n{preview}\n\nResponde desde la bandeja:\n{link}"
                ),
            },
            idempotency_key=f"new-thread:{message_id}:{owner}",
            tenant_id=tenant_id,
        )


def reply(
    db: Connection,
    tenant_id: uuid.UUID,
    thread_id: uuid.UUID,
    *,
    message_id: uuid.UUID,
    body: str,
    author_user_id: str | None,
    author_name: str | None,
    draft_id: uuid.UUID | None = None,
) -> bool:
    """A reply from the team, or the assistant's own (no author, a draft). False if this
    message id was already saved.

    The id comes from the client, so a retried request saves the reply once.
    """
    inserted = db.execute(
        text(
            "insert into messages (id, tenant_id, thread_id, direction, body,"
            " author_user_id, author_name, draft_id)"
            " values (:id, :t, :th, 'outbound', :body, :uid, :uname, :draft)"
            " on conflict (tenant_id, id) do nothing returning id"
        ),
        {
            "id": message_id,
            "t": tenant_id,
            "th": thread_id,
            "body": body,
            "uid": author_user_id,
            "uname": author_name,
            "draft": draft_id,
        },
    ).scalar_one_or_none()
    if inserted is None:
        return False
    db.execute(
        text(
            "update threads set status = 'answered', last_message_at = now()"
            " where tenant_id = :t and id = :id"
        ),
        {"t": tenant_id, "id": thread_id},
    )
    _email_customer(db, tenant_id, thread_id, message_id, body)
    return True


def _email_customer(
    db: Connection, tenant_id: uuid.UUID, thread_id: uuid.UUID, message_id: uuid.UUID, body: str
) -> None:
    row = db.execute(
        text(
            "select c.email, c.display_name, t.name as business, t.is_demo"
            " from threads th"
            " join contacts c on c.tenant_id = th.tenant_id and c.id = th.contact_id"
            " join tenants t on t.id = th.tenant_id"
            " where th.tenant_id = :t and th.id = :id"
        ),
        {"t": tenant_id, "id": thread_id},
    ).one()
    if row.email is None or row.is_demo:
        return
    enqueue(
        db,
        "send_email",
        {
            "to": row.email,
            "subject": f"{row.business} te ha respondido",
            "text": f"Hola, {row.display_name}:\n\n{body}\n\n— {row.business}",
        },
        idempotency_key=f"reply:{message_id}",
        tenant_id=tenant_id,
    )


@handler("send_email")
def handle_send_email(job: Job) -> None:
    payload = job.payload
    try:
        send_email(
            Email(
                to=str(payload["to"]),
                subject=str(payload["subject"]),
                text=str(payload["text"]),
                reply_to=payload.get("reply_to"),
            ),
            idempotency_key=f"{job.tenant_id}:{job.idempotency_key}",
        )
    except EmailUnavailable as exc:
        raise RetryLater(str(exc)) from exc
    except (EmailRejected, KeyError) as exc:
        raise GiveUp(str(exc)) from exc
