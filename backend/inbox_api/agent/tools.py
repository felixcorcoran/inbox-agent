"""The agent's tools. All read-only (decisión 0006): nothing here books or sends.

Each tool opens its own short transaction scoped to the run's business. The
business always comes from the run, never from the model's arguments.
"""

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import bindparam, text

from inbox_api import scheduling
from inbox_api.agent.provider import ModelProvider, ToolSpec
from inbox_api.db import app_transaction

MAX_CHUNKS = 5
MAX_SLOTS_SHOWN = 16


@dataclass
class RunContext:
    tenant_id: uuid.UUID
    tz: ZoneInfo
    now: datetime
    provider: ModelProvider
    # What the run has seen, for the checks after it ends.
    retrieved: dict[str, str] = field(default_factory=dict)  # chunk id -> text
    evidence: list[str] = field(default_factory=list)  # every tool result, as text
    proposals: dict[str, dict[str, Any]] = field(default_factory=dict)  # proposal id -> booking


class ToolError(Exception):
    """Told back to the model as the tool's result, so it can correct itself."""


# ------------------------------------------------------------------ arguments


class SearchKnowledge(BaseModel):
    query: str = Field(min_length=2, max_length=300, description="What to look for, in words")


class CheckAvailability(BaseModel):
    service_id: uuid.UUID
    day: date = Field(description="First day to look at, YYYY-MM-DD, in the business's time zone")
    days: int = Field(default=3, ge=1, le=7)


class ProposeBooking(BaseModel):
    service_id: uuid.UUID
    start: datetime = Field(
        description="Day and start time as check_availability listed them: YYYY-MM-DDTHH:MM"
    )
    resource_id: uuid.UUID | None = Field(default=None, description="Only if the customer asked")


class Citation(BaseModel):
    chunk_id: str
    quote: str = Field(max_length=300, description="Words copied exactly from that chunk")


class SubmitDraft(BaseModel):
    reply: str = Field(min_length=1, max_length=2000, description="The answer to send, as written")
    citations: list[Citation] = Field(default_factory=list, max_length=5)
    proposal_ids: list[str] = Field(
        default_factory=list, max_length=1, description="Bookings to propose, from propose_booking"
    )
    needs_human_reason: str | None = Field(
        default=None, max_length=300, description="Why a person must look at this, if so"
    )


# --------------------------------------------------------------- the tools


def search_knowledge(ctx: RunContext, args: SearchKnowledge) -> list[dict[str, str]]:
    [embedding] = ctx.provider.embed([args.query])
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        rows = db.execute(
            text(
                "select c.id::text as chunk_id, d.title, c.content from knowledge_chunks c"
                " join knowledge_documents d on d.tenant_id = c.tenant_id and d.id = c.document_id"
                " where c.tenant_id = :t order by c.embedding <=> :embedding limit :limit"
            ).bindparams(bindparam("embedding", type_=Vector(768))),
            {"t": ctx.tenant_id, "embedding": embedding, "limit": MAX_CHUNKS},
        ).all()
    for row in rows:
        ctx.retrieved[row.chunk_id] = row.content
    return [{"chunk_id": r.chunk_id, "document": r.title, "text": r.content} for r in rows]


# The services go in the system prompt instead of being a tool: the model asked
# for them first in most runs, and every round resends the whole conversation.
SERVICES_HEADER = "Services offered (service_id, name, duration in minutes, price):"


def list_services(ctx: RunContext) -> list[dict[str, Any]]:
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        rows = db.execute(
            text(
                "select id, name, duration_minutes, price_cents from services"
                " where tenant_id = :t and active order by name"
            ),
            {"t": ctx.tenant_id},
        ).all()
    return [
        {
            "service_id": str(r.id),
            "name": r.name,
            "duration_minutes": r.duration_minutes,
            "price": _euros(r.price_cents) if r.price_cents is not None else "a consultar",
        }
        for r in rows
    ]


def services_for_prompt(ctx: RunContext) -> tuple[str, str]:
    """The services as a block for the system prompt, and as JSON for the run's steps.

    They count as evidence, like any tool result, for the checks on prices.
    """
    output = json.dumps(list_services(ctx), ensure_ascii=False)
    ctx.evidence.append(output)
    return f"{SERVICES_HEADER}\n{output}\n", output


def preloaded_services(messages: list[Any]) -> list[dict[str, Any]]:
    """The services given in the system prompt. For scripted models."""
    system = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
    _, found, rest = system.partition(SERVICES_HEADER + "\n")
    services: list[dict[str, Any]] = json.loads(rest.splitlines()[0]) if found else []
    return services


def check_availability(ctx: RunContext, args: CheckAvailability) -> dict[str, Any]:
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        service = scheduling.active_service(db, ctx.tenant_id, args.service_id)
        if service is None:
            raise ToolError("No active service with that service_id. Use one from the list.")
        names = scheduling.active_resources(db, ctx.tenant_id)
        _, found = scheduling.slots(db, ctx.tenant_id, service, args.day, args.days, now=ctx.now)
    shown = found[:MAX_SLOTS_SHOWN]
    # Compact on purpose: this result is resent on every later round.
    # {"2030-01-08": ["10:00 Javi, Ana", "10:30 Javi"]}, in local time.
    free: dict[str, list[str]] = {}
    for s in shown:
        local = s.start.astimezone(ctx.tz)
        who = ", ".join(names[r] for r in s.resource_ids)
        free.setdefault(local.date().isoformat(), []).append(f"{local:%H:%M} {who}")
    return {
        "service": service.name,
        "free_starts": free,
        "more_not_shown": len(found) - len(shown),
    }


def propose_booking(ctx: RunContext, args: ProposeBooking) -> dict[str, Any]:
    start = args.start if args.start.tzinfo else args.start.replace(tzinfo=ctx.tz)
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        service = scheduling.active_service(db, ctx.tenant_id, args.service_id)
        if service is None:
            raise ToolError("No active service with that service_id. Use one from the list.")
        resource_id = scheduling.free_resource_at(
            db, ctx.tenant_id, service, start, args.resource_id, now=ctx.now
        )
        names = scheduling.active_resources(db, ctx.tenant_id)
    if resource_id is None:
        raise ToolError("That time is not free. Use check_availability and pick a listed start.")
    proposal_id = f"p{len(ctx.proposals) + 1}"
    end = start + timedelta(minutes=service.duration_minutes)
    ctx.proposals[proposal_id] = {
        "type": "create_booking",
        "service_id": str(service.id),
        "resource_id": str(resource_id),
        "start": start.astimezone(ctx.tz).isoformat(),
        "end": end.astimezone(ctx.tz).isoformat(),
        "service": service.name,
        "resource": names[resource_id],
    }
    return {
        "proposal_id": proposal_id,
        **ctx.proposals[proposal_id],
        "note": "Not booked yet: a person approves it with your reply.",
    }


def _euros(cents: int) -> str:
    whole, rest = divmod(cents, 100)
    return f"{whole} €" if rest == 0 else f"{whole},{rest:02d} €"


# ---------------------------------------------------------------- registry

Impl = Callable[[RunContext, Any], Any]

TOOLS: dict[str, tuple[type[BaseModel], Impl, str]] = {
    "search_knowledge": (
        SearchKnowledge,
        search_knowledge,
        "Search the business's own notes (policies, FAQ, aftercare, location) for text "
        "relevant to the question. Cite what you use.",
    ),
    "check_availability": (
        CheckAvailability,
        check_availability,
        "Free start times for a service from a given day.",
    ),
    "propose_booking": (
        ProposeBooking,
        propose_booking,
        "Check a start time and prepare a booking for a person to approve. It does not book.",
    ),
}

SUBMIT = "submit_draft"
SUBMIT_DESCRIPTION = (
    "Finish: the reply to send to the customer, the citations and booking proposals it "
    "relies on, and a reason if a person must check it. Always call this last."
)


def specs() -> list[ToolSpec]:
    entries = [(name, model, description) for name, (model, _, description) in TOOLS.items()]
    entries.append((SUBMIT, SubmitDraft, SUBMIT_DESCRIPTION))
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": _schema(model),
            },
        }
        for name, model, description in entries
    ]


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    return schema


def run_tool(ctx: RunContext, name: str, arguments: str) -> str:
    """Runs a tool and returns its result as JSON text; errors are results too."""
    if name not in TOOLS:
        return json.dumps({"error": f"Unknown tool {name}."})
    model, impl, _ = TOOLS[name]
    try:
        parsed = model.model_validate_json(arguments or "{}")
        result = impl(ctx, parsed)
    except ValidationError as exc:
        return json.dumps({"error": f"Invalid arguments: {exc.errors(include_url=False)}"[:500]})
    except ToolError as exc:
        return json.dumps({"error": str(exc)})
    output = json.dumps(result, ensure_ascii=False, default=str)
    ctx.evidence.append(output)
    return output
