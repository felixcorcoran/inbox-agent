"""A scripted model for tests and local development without a key."""

import hashlib
import json
import math
from collections.abc import Callable
from typing import Any

from inbox_api.agent.openai_compat import EMBEDDING_DIMENSIONS
from inbox_api.agent.provider import AssistantTurn, Message, ToolCall, ToolSpec, Usage
from inbox_api.agent.tools import preloaded_services

Script = Callable[[list[Message]], AssistantTurn]


def call(name: str, **arguments: Any) -> ToolCall:
    return ToolCall(id=f"call_{name}", name=name, arguments=json.dumps(arguments))


def turn(*calls: ToolCall, text: str | None = None) -> AssistantTurn:
    return AssistantTurn(text=text, tool_calls=list(calls), usage=Usage(10, 5), model="fake")


class ScriptedProvider:
    """Plays back turns in order, or asks a function for the next one.

    Embeddings are deterministic bags of words, so texts that share words are
    near each other and retrieval can be tested without a model.
    """

    def __init__(self, turns: list[AssistantTurn] | Script | None = None) -> None:
        self.turns = turns if turns is not None else []
        self.requests: list[list[Message]] = []

    def complete(self, messages: list[Message], tools: list[ToolSpec]) -> AssistantTurn:
        self.requests.append(list(messages))
        if callable(self.turns):
            return self.turns(messages)
        if not self.turns:
            raise AssertionError("the scripted model has no turns left")
        return self.turns.pop(0)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [bag_of_words(text) for text in texts]


def bag_of_words(text: str) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for word in text.lower().split():
        word = word.strip(".,;:¿?¡!()\"'")
        if len(word) < 3:
            continue
        slot = int(hashlib.sha256(word.encode()).hexdigest(), 16) % EMBEDDING_DIMENSIONS
        vector[slot] += 1.0
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


def _tool_results(messages: list[Message]) -> dict[str, Any]:
    names = {
        c["id"]: c["function"]["name"]
        for m in messages
        if m["role"] == "assistant"
        for c in m.get("tool_calls") or []
    }
    return {
        names[m["tool_call_id"]]: json.loads(m["content"])
        for m in messages
        if m["role"] == "tool" and m["tool_call_id"] in names
    }


def receptionist(messages: list[Message]) -> AssistantTurn:
    """A predictable stand-in for a real model (LLM_FAKE=true).

    It takes the first service, checks the next week for it, proposes
    the first free start and writes a short reply from those results only.
    Used by the end-to-end tests and for local development without a key.
    """
    from datetime import datetime, timedelta

    seen = _tool_results(messages)
    services = preloaded_services(messages)
    if not services:
        return turn(call("submit_draft", reply="Gracias por escribirnos. Te respondemos enseguida.",
                         needs_human_reason="No hay servicios dados de alta."))  # fmt: skip
    service = services[0]
    if "check_availability" not in seen:
        tomorrow = (datetime.now() + timedelta(days=1)).date().isoformat()
        return turn(
            call("check_availability", service_id=service["service_id"], day=tomorrow, days=7)
        )
    starts = [
        f"{day}T{slot[:5]}"
        for day, slots in (seen["check_availability"].get("free_starts") or {}).items()
        for slot in slots
    ]
    if not starts:
        return turn(call("submit_draft", reply="Ahora mismo no tenemos huecos libres esta semana.",
                         needs_human_reason="No hay huecos en los próximos 7 días."))  # fmt: skip
    if "propose_booking" not in seen:
        return turn(call("propose_booking", service_id=service["service_id"], start=starts[0]))
    proposal = seen["propose_booking"]
    if "error" in proposal:
        return turn(call("submit_draft", reply="Lo revisamos y te decimos una hora.",
                         needs_human_reason=proposal["error"]))  # fmt: skip
    at = datetime.fromisoformat(proposal["start"])
    return turn(
        call(
            "submit_draft",
            reply=(
                f"¡Hola! {service['name']} cuesta {service['price']}. "
                f"Te proponemos el día {at:%d/%m} a las {at:%H:%M}. ¿Te va bien?"
            ),
            proposal_ids=[proposal["proposal_id"]],
        )
    )
