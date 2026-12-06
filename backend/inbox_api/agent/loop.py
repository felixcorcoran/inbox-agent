"""The agent loop: our own code, about a hundred lines (decisión 0007).

Call the model with the tools, run the tools it asks for, repeat. It stops when
the model calls submit_draft, or after MAX_ROUNDS rounds or MAX_SECONDS
seconds; then the run ends as needing a person, with the reason.
"""

import json
import re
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
    # False when a check failed: then a person must read it before it goes out,
    # even if the business lets the assistant reply on its own (decisión 0019).
    # The assistant's own "the team will confirm" is still safe to send.
    safe_to_send: bool = True
    steps: list[dict[str, Any]] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""


FALLBACK_REPLY = "Gracias por escribirnos. Lo revisamos y te respondemos enseguida."

# The model's internal ids ("n1", "s2") in brackets, as it sometimes writes them
# in the reply despite the prompt. The customer must never see them.
INTERNAL_IDS = re.compile(r"\s*[(\[]\s*[ns]\d+(?:\s*,\s*[ns]\d+)*\s*[)\]]")


def strip_internal_ids(reply: str) -> str:
    return INTERNAL_IDS.sub("", reply)


# A few very common words of each language. Enough to tell Spanish from English
# in a customer's message; anything else is left to the model.
_WORDS = {
    "Spanish": set(
        "el la los las de del que y en un una es por para con hola hay cuánto cuanto "
        "tenéis tienes tiene dónde donde qué puedo quiero cita gracias mañana hoy "
        "sí vale bien perfecto mejor otra hora".split()
    ),
    "English": set(
        "the a an is are do does you have how much what where when can i my for to and "
        "hi hello please thanks there any free tomorrow today "
        "yes it that works fine great perfect better another time".split()
    ),
}


def customer_language(text: str) -> str | None:
    """'Spanish' or 'English' when the words make it clear; otherwise None."""
    words = re.findall(r"[a-záéíóúñü]+", text.lower())
    counts = {language: sum(w in common for w in words) for language, common in _WORDS.items()}
    best = max(counts, key=lambda language: counts[language])
    others = sum(c for language, c in counts.items() if language != best)
    return best if counts[best] >= 2 and counts[best] > others else None


def run(ctx: RunContext, system: str, conversation: list[Message]) -> RunResult:
    services, listed = services_for_prompt(ctx)
    said = [str(m.get("content") or "") for m in conversation if m["role"] == "user"]
    # A short answer ("Yes, 17:00 works") may not say enough: then the whole
    # conversation decides.
    language = customer_language(said[-1] if said else "") or customer_language(" ".join(said))
    # Said last, where the model weighs it most: the business's data is often in
    # another language, and the model tends to answer in that one.
    hint = f"The customer's last message is in {language}: write the reply in {language}.\n"
    system = system + services + (hint if language else "")
    messages: list[Message] = [{"role": "system", "content": system}, *conversation]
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
    submitted = submitted.model_copy(update={"reply": strip_internal_ids(submitted.reply)})
    problems = check_draft(ctx, submitted.reply, submitted.citations)
    proposals = []
    for proposal_id in submitted.proposal_ids:
        if proposal_id in ctx.proposals:
            proposals.append(ctx.proposals[proposal_id])
        else:
            problems.append("Propone una cita que no comprobó.")
    if extra_reason:
        problems.append(extra_reason)
    reasons = list(problems)
    if submitted.needs_human_reason:
        reasons.insert(0, submitted.needs_human_reason)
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
        safe_to_send=not problems,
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
