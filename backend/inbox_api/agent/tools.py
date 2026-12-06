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
    retrieved: dict[str, str] = field(default_factory=dict)  # short note id -> text
    evidence: list[str] = field(default_factory=list)  # every tool result, as text
    proposals: dict[str, dict[str, Any]] = field(default_factory=dict)  # proposal id -> booking
    # The model sees short ids ("s1", "n1"), not UUIDs: they are resent on
    # every round, and a UUID costs about twenty tokens.
    services: dict[str, uuid.UUID] = field(default_factory=dict)  # "s1" -> service id
    chunks: dict[str, str] = field(default_factory=dict)  # "n1" -> chunk id


class ToolError(Exception):
    """Told back to the model as the tool's result, so it can correct itself."""


# ------------------------------------------------------------------ arguments


class SearchKnowledge(BaseModel):
    query: str = Field(min_length=2, max_length=300, description="What to look for, in words")


class CheckAvailability(BaseModel):
    service_id: str = Field(description="As in the services list, e.g. s1")
    day: date = Field(description="First day to look at, YYYY-MM-DD, in the business's time zone")
    days: int = Field(default=3, ge=1, le=7)


class ProposeBooking(BaseModel):
    service_id: str = Field(description="As in the services list, e.g. s1")
    start: datetime = Field(
        description="Day and start time as check_availability listed them: YYYY-MM-DDTHH:MM"
    )
    person: str | None = Field(
        default=None, description="Only if the customer asked for someone: the name listed"
    )


class Citation(BaseModel):
    chunk_id: str = Field(description="The note's id from search_knowledge, e.g. n1")
    quote: str = Field(max_length=300, description="Words copied exactly from that chunk")


class SubmitDraft(BaseModel):
    # Before the reply on purpose: naming the customer's language first keeps
    # the model from answering in the language of the business's data.
    customer_language: str | None = Field(
        default=None, max_length=40, description="The language the customer wrote in"
    )
    reply: str = Field(
        min_length=1, max_length=2000, description="The answer to send, in customer_language"
    )
    citations: list[Citation] = Field(default_factory=list, max_length=5)
    proposal_ids: list[str] = Field(
        default_factory=list,
        max_length=1,
        description="The booking the customer chose, from propose_booking",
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
    found = []
    for row in rows:
        short = next((k for k, v in ctx.chunks.items() if v == row.chunk_id), None)
        if short is None:
            short = f"n{len(ctx.chunks) + 1}"
            ctx.chunks[short] = row.chunk_id
        ctx.retrieved[short] = row.content
        found.append({"id": short, "note": row.title, "text": row.content})
    return found


# The services go in the system prompt instead of being a tool: the model asked
# for them first in most runs, and every round resends the whole conversation.
SERVICES_HEADER = "Services offered (id, name, minutes, price):"


def list_services(ctx: RunContext) -> list[dict[str, Any]]:
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        rows = db.execute(
            text(
                "select id, name, duration_minutes, price_cents from services"
                " where tenant_id = :t and active order by name"
            ),
            {"t": ctx.tenant_id},
        ).all()
    listed = []
    for n, r in enumerate(rows, start=1):
        ctx.services[f"s{n}"] = r.id
        price = _euros(r.price_cents) if r.price_cents is not None else "a consultar"
        listed.append(
            {"id": f"s{n}", "name": r.name, "minutes": r.duration_minutes, "price": price}
        )
    return listed


def _service(ctx: RunContext, db: Any, short: str) -> scheduling.Service:
    found = ctx.services.get(short.strip())
    service = scheduling.active_service(db, ctx.tenant_id, found) if found else None
    if service is None:
        raise ToolError("No active service with that service_id. Use one from the list.")
    return service


HOURS_HEADER = "Opening hours, in the business's time zone:"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def opening_hours(ctx: RunContext) -> str:
    """The week in one line: "Monday 10:00-14:00, 17:00-20:00; …; Sunday closed".

    In the prompt so the model knows a closed day without searching for it.
    """
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        week = scheduling.week(db, ctx.tenant_id)
    days = []
    for number, name in enumerate(WEEKDAYS, start=1):
        spans = [f"{i.opens:%H:%M}-{i.closes:%H:%M}" for i in week if i.weekday == number]
        days.append(f"{name} {', '.join(spans) if spans else 'closed'}")
    return "; ".join(days)


def services_for_prompt(ctx: RunContext) -> tuple[str, str]:
    """The services and the opening hours as a block for the system prompt, and the
    services as JSON for the run's steps.

    Both count as evidence, like any tool result, for the checks on prices and times.
    """
    output = json.dumps(list_services(ctx), ensure_ascii=False)
    hours = opening_hours(ctx)
    ctx.evidence.extend([output, hours])
    return f"{SERVICES_HEADER}\n{output}\n{HOURS_HEADER} {hours}\n", output


def preloaded_services(messages: list[Any]) -> list[dict[str, Any]]:
    """The services given in the system prompt. For scripted models."""
    system = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
    _, found, rest = system.partition(SERVICES_HEADER + "\n")
    services: list[dict[str, Any]] = json.loads(rest.splitlines()[0]) if found else []
    return services


def check_availability(ctx: RunContext, args: CheckAvailability) -> dict[str, Any]:
    with app_transaction(tenant_id=str(ctx.tenant_id)) as db:
        service = _service(ctx, db, args.service_id)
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
        service = _service(ctx, db, args.service_id)
        names = scheduling.active_resources(db, ctx.tenant_id)
        wanted = None
        if args.person:
            wanted = next(
                (i for i, name in names.items() if name.casefold() == args.person.casefold()),
                None,
            )
            if wanted is None:
                raise ToolError("Nobody with that name. Use a name check_availability listed.")
        resource_id = scheduling.free_resource_at(
            db, ctx.tenant_id, service, start, wanted, now=ctx.now
        )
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
    booking = ctx.proposals[proposal_id]
    return {
        "proposal_id": proposal_id,
        "service": booking["service"],
        "with": booking["resource"],
        "start": booking["start"],
        "end": booking["end"],
        "note": "Not booked yet: attach it to your reply with proposal_ids.",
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
        "Check the one time the customer chose and prepare it as a booking to attach to "
        "your reply. Only after they chose it; to offer times, use check_availability.",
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


# Pydantic's schemas carry titles, nested definitions and "or null" unions the
# model does not need. They are sent on every round, so only what guides the
# model stays; the arguments are still validated in full by Pydantic.
_DROP = {"title", "minLength", "maxLength"}


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    full = model.model_json_schema()
    definitions = full.pop("$defs", {})

    def compact(node: Any) -> Any:
        if isinstance(node, list):
            return [compact(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return compact(definitions[node["$ref"].rsplit("/", 1)[-1]])
        options = [o for o in node.get("anyOf", []) if o != {"type": "null"}]
        if len(options) == 1:  # "X or null": optional already says it
            node = {**{k: v for k, v in node.items() if k != "anyOf"}, **options[0]}
        return {
            key: compact(value)
            for key, value in node.items()
            if key not in _DROP and not (key == "default" and value in (None, []))
        }

    schema: dict[str, Any] = compact(full)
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
