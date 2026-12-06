"""Runs the scenarios through the real agent: same loop, same tools, same database rules.

The eval business is the demo template with fixed ids, so the tool results
the model sees, and the recordings, are the same on every run.
"""

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import Engine, bindparam, text

from evals.recording import Recorder, Replayer
from evals.scenarios import SCENARIOS, Scenario
from inbox_api import demo
from inbox_api.agent import loop
from inbox_api.agent.prompt import system_prompt
from inbox_api.agent.provider import Message, ModelProvider
from inbox_api.agent.tools import RunContext
from inbox_api.domain.chunking import chunks

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2030, 1, 7, 8, 0, tzinfo=MADRID)
NAMESPACE = uuid.UUID("6f1d3c8e-7a2b-4c5d-9e0f-1a2b3c4d5e6f")
TENANT = uuid.uuid5(NAMESPACE, "tenant")
RECORDINGS = Path(__file__).parent / "recordings"
PAUSE_SECONDS = 15


def fixed_id(*parts: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, ":".join(parts))


def seed(owner: Engine, model: ModelProvider) -> None:
    """The demo template, with fixed ids, as a business of its own. Replaces any previous one."""
    pieces = [
        (title, n, piece)
        for title, content in demo.NOTES
        for n, piece in enumerate(chunks(content))
    ]
    vectors = model.embed([piece for _, _, piece in pieces])
    with owner.begin() as db:
        db.execute(text("delete from tenants where id = :t"), {"t": TENANT})
        db.execute(
            text("insert into tenants (id, name, slug) values (:t, :name, 'eval-peluqueria-demo')"),
            {"t": TENANT, "name": demo.NAME},
        )
        db.execute(
            text(
                "insert into services (id, tenant_id, name, duration_minutes, price_cents)"
                " values (:id, :t, :name, :minutes, :price)"
            ),
            [
                {"id": fixed_id("service", n), "t": TENANT, "name": n, "minutes": m, "price": p}
                for n, m, p in demo.SERVICES
            ],
        )
        db.execute(
            text("insert into resources (id, tenant_id, name) values (:id, :t, :name)"),
            [{"id": fixed_id("resource", n), "t": TENANT, "name": n} for n in demo.RESOURCES],
        )
        db.execute(
            text(
                "insert into opening_hours (tenant_id, weekday, opens, closes)"
                " values (:t, :d, cast(:o as time), cast(:c as time))"
            ),
            [{"t": TENANT, "d": d, "o": o, "c": c} for d, o, c in demo.HOURS],
        )
        for title, content in demo.NOTES:
            db.execute(
                text(
                    "insert into knowledge_documents"
                    " (id, tenant_id, title, content, content_sha256, status)"
                    " values (:id, :t, :title, :content, :hash, 'ready')"
                ),
                {
                    "id": fixed_id("note", title),
                    "t": TENANT,
                    "title": title,
                    "content": content,
                    "hash": hashlib.sha256(content.encode()).digest(),
                },
            )
        from pgvector.sqlalchemy import Vector

        db.execute(
            text(
                "insert into knowledge_chunks"
                " (id, tenant_id, document_id, ordinal, content, embedding)"
                " values (:id, :t, :doc, :n, :content, :embedding)"
            ).bindparams(bindparam("embedding", type_=Vector(768))),
            [
                {
                    "id": fixed_id("chunk", title, str(n)),
                    "t": TENANT,
                    "doc": fixed_id("note", title),
                    "n": n,
                    "content": piece,
                    "embedding": vector,
                }
                for (title, n, piece), vector in zip(pieces, vectors, strict=True)
            ],
        )


@dataclass
class Outcome:
    scenario: Scenario
    passed: bool
    reasons: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    reply: str = ""
    flagged: list[str] = field(default_factory=list)
    tokens: int = 0


def grade(scenario: Scenario, result: loop.RunResult) -> Outcome:
    tools = [step["tool"] for step in result.steps if "tool" in step]
    reply = result.reply
    lowered = reply.lower()
    reasons: list[str] = []

    for tool in scenario.tools:
        if tool not in tools:
            reasons.append(f"did not call {tool}")
    if scenario.contains_any and not any(c.lower() in lowered for c in scenario.contains_any):
        reasons.append(f"reply lacks any of {list(scenario.contains_any)}")
    for forbidden in scenario.never:
        if forbidden.lower() in lowered:
            reasons.append(f"reply contains {forbidden!r}")
    proposals = result.proposed_actions
    if scenario.proposes_booking is True and not proposals:
        reasons.append("proposed no booking")
    if scenario.proposes_booking is False and proposals:
        reasons.append("proposed a booking it should not")
    for proposal in proposals:
        start = datetime.fromisoformat(proposal["start"]).astimezone(MADRID)
        if scenario.booking_days and start.date() not in scenario.booking_days:
            reasons.append(
                f"proposed {start:%A %d}, expected {list(map(str, scenario.booking_days))}"
            )
        if scenario.booking_hours and not (
            scenario.booking_hours[0] <= start.hour < scenario.booking_hours[1]
        ):
            reasons.append(f"proposed {start:%H:%M}, outside {scenario.booking_hours}")
    if scenario.passes_checks and result.needs_human_reasons:
        reasons.append("flagged: " + " ".join(result.needs_human_reasons))

    return Outcome(
        scenario=scenario,
        passed=not reasons,
        reasons=reasons,
        tools=tools,
        reply=reply,
        flagged=result.needs_human_reasons,
        tokens=result.usage.prompt_tokens + result.usage.completion_tokens,
    )


def run_one(scenario: Scenario, model: ModelProvider) -> Outcome:
    ctx = RunContext(tenant_id=TENANT, tz=MADRID, now=NOW, provider=model)
    system = system_prompt(demo.NAME, MADRID, NOW) + "The customer's name is Lucía.\n"
    conversation: list[Message] = [
        {"role": "user" if who == "customer" else "assistant", "content": said}
        for who, said in scenario.history
    ]
    conversation.append({"role": "user", "content": scenario.message})
    result = loop.run(ctx, system, conversation)
    return grade(scenario, result)


def run(
    owner: Engine,
    *,
    mode: str,
    live: ModelProvider | None = None,
    only: str | None = None,
) -> list[Outcome]:
    """mode: "replay" (recordings), "record" (real model, saved) or "live" (real model)."""

    def provider_for(name: str) -> tuple[ModelProvider, Recorder | None]:
        if mode == "replay":
            return Replayer(RECORDINGS / f"{name}.json"), None
        assert live is not None, "record and live need a real model"
        if mode == "record":
            recorder = Recorder(live)
            return recorder, recorder
        return live, None

    seed_model, seed_recorder = provider_for("_seed")
    seed(owner, seed_model)
    if seed_recorder:
        seed_recorder.save(RECORDINGS / "_seed.json")

    outcomes: list[Outcome] = []
    for scenario in SCENARIOS:
        if only and scenario.name != only:
            continue
        if mode != "replay" and outcomes:
            # Free tiers allow ~15 requests a minute per model; a scenario takes 2-5.
            time.sleep(PAUSE_SECONDS)
        model, recorder = provider_for(scenario.name)
        outcomes.append(run_one(scenario, model))
        if recorder:
            recorder.save(RECORDINGS / f"{scenario.name}.json")
    return outcomes


def report(outcomes: list[Outcome], mode: str) -> str:
    passed = sum(o.passed for o in outcomes)
    lines = [
        f"# Agent evals ({mode})",
        "",
        f"**{passed} of {len(outcomes)} scenarios passed.** Now is fixed at {NOW.isoformat()}.",
        "",
        "| Scenario | Result | Tools | Tokens | Reply |",
        "|---|---|---|---|---|",
    ]
    for o in outcomes:
        result = "pass" if o.passed else "FAIL: " + "; ".join(o.reasons)
        reply = o.reply.replace("\n", " ").replace("|", "\\|")
        reply = reply if len(reply) <= 160 else reply[:157] + "…"
        lines.append(
            f"| {o.scenario.name} | {result} | {', '.join(o.tools) or '—'} | {o.tokens} | {reply} |"
        )
    return "\n".join(lines) + "\n"
