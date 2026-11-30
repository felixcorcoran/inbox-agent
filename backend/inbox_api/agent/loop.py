"""The agent loop: our own code, about a hundred lines (decisión 0007).

Call the model with the tools, run the tools it asks for, repeat. It stops when
the model calls submit_draft, or after MAX_ROUNDS rounds or MAX_SECONDS
seconds; then the run ends as needing a person, with the reason.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import ValidationError

from inbox_api.agent.checks import check_draft
from inbox_api.agent.provider import Message, Usage
from inbox_api.agent.tools import (
    SUBMIT,
    RunContext,
    SubmitDraft,
    run_tool,
    services_for_prompt,
    specs,
)

MAX_ROUNDS = 5
MAX_SECONDS = 30.0

Outcome = Literal["draft", "needs_human"]


@dataclass
class RunResult:
    outcome: Outcome
    reply: str
    citations: list[dict[str, str]] = field(default_factory=list)
    proposed_actions: list[dict[str, Any]] = field(default_factory=list)
    needs_human_reasons: list[str] = field(default_factory=list)
    steps: list[dict[str, Any]] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""


FALLBACK_REPLY = "Gracias por escribirnos. Lo revisamos y te respondemos enseguida."


def run(ctx: RunContext, system: str, conversation: list[Message]) -> RunResult:
    services, listed = services_for_prompt(ctx)
    messages: list[Message] = [{"role": "system", "content": system + services}, *conversation]
    tools = specs()
    # Shown in the "¿Por qué?" panel like any other step.
    steps: list[dict[str, Any]] = [{"tool": "list_services", "arguments": {}, "result": listed}]
    prompt_tokens = completion_tokens = 0
    model = ""
    started = time.monotonic()

    for _ in range(MAX_ROUNDS):
        if time.monotonic() - started > MAX_SECONDS:
            break
        turn = ctx.provider.complete(messages, tools)
        model = turn.model or model
        prompt_tokens += turn.usage.prompt_tokens
        completion_tokens += turn.usage.completion_tokens
        messages.append(turn.as_message())

        if not turn.tool_calls:
            # A plain answer without submit_draft: keep it, but a person must check it.
            steps.append({"text": turn.text})
            if turn.text and turn.text.strip():
                return _finish(
                    ctx,
                    SubmitDraft(reply=turn.text.strip()[:2000]),
                    steps,
                    Usage(prompt_tokens, completion_tokens),
                    model,
                    extra_reason="El asistente no terminó como se le pide.",
                )
            continue

        for call in turn.tool_calls:
            if call.name == SUBMIT:
                steps.append({"tool": SUBMIT, "arguments": _loads(call.arguments)})
                try:
                    submitted = SubmitDraft.model_validate_json(call.arguments)
                except ValidationError:
                    messages.append(_tool_result(call.id, {"error": "Invalid submit_draft."}))
                    continue
                return _finish(
                    ctx, submitted, steps, Usage(prompt_tokens, completion_tokens), model
                )
            output = run_tool(ctx, call.name, call.arguments)
            steps.append({"tool": call.name, "arguments": _loads(call.arguments), "result": output})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})

    return RunResult(
        outcome="needs_human",
        reply=FALLBACK_REPLY,
        needs_human_reasons=["El asistente no llegó a una respuesta a tiempo."],
        steps=steps,
        usage=Usage(prompt_tokens, completion_tokens),
        model=model,
    )


def _finish(
    ctx: RunContext,
    submitted: SubmitDraft,
    steps: list[dict[str, Any]],
    usage: Usage,
    model: str,
    extra_reason: str | None = None,
) -> RunResult:
    reasons = check_draft(ctx, submitted.reply, submitted.citations)
    proposals = []
    for proposal_id in submitted.proposal_ids:
        if proposal_id in ctx.proposals:
            proposals.append(ctx.proposals[proposal_id])
        else:
            reasons.append("Propone una cita que no comprobó.")
    if submitted.needs_human_reason:
        reasons.insert(0, submitted.needs_human_reason)
    if extra_reason:
        reasons.append(extra_reason)
    return RunResult(
        outcome="needs_human" if reasons else "draft",
        reply=submitted.reply,
        # Stored with the chunk's real id; the model only saw "n1", "n2"…
        citations=[
            {**c.model_dump(), "chunk_id": ctx.chunks.get(c.chunk_id, c.chunk_id)}
            for c in submitted.citations
        ],
        proposed_actions=proposals,
        needs_human_reasons=reasons,
        steps=steps,
        usage=usage,
        model=model,
    )


def _loads(arguments: str) -> Any:
    try:
        return json.loads(arguments or "{}")
    except json.JSONDecodeError:
        return arguments


def _tool_result(call_id: str, content: dict[str, Any]) -> Message:
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(content)}
