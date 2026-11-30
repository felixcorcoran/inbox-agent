"""Record a real model once; replay it in CI with no network and no quota.

Each request is identified by a hash of exactly what was sent. If the prompt,
the tools or the data change, the hash changes and the replay stops with a
clear message instead of quietly answering something else.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from inbox_api.agent.provider import (
    AssistantTurn,
    Message,
    ModelProvider,
    ToolCall,
    ToolSpec,
    Usage,
)


class StaleRecording(Exception):
    """What is being asked now was never recorded: record again."""


def _sha(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()[:16]


def _turn_to_json(turn: AssistantTurn) -> dict[str, Any]:
    return {
        "text": turn.text,
        "tool_calls": [
            {"id": c.id, "name": c.name, "arguments": c.arguments, "extra": c.extra}
            for c in turn.tool_calls
        ],
        "usage": [turn.usage.prompt_tokens, turn.usage.completion_tokens],
        "model": turn.model,
    }


def _turn_from_json(data: dict[str, Any]) -> AssistantTurn:
    return AssistantTurn(
        text=data["text"],
        tool_calls=[ToolCall(**call) for call in data["tool_calls"]],
        usage=Usage(*data["usage"]),
        model=data["model"],
    )


class Recorder:
    """Passes everything to the real model and keeps a copy."""

    def __init__(self, real: ModelProvider) -> None:
        self.real = real
        self.entries: list[dict[str, Any]] = []

    def complete(self, messages: list[Message], tools: list[ToolSpec]) -> AssistantTurn:
        turn = self.real.complete(messages, tools)
        self.entries.append(
            {
                "kind": "complete",
                "request": _sha([messages, tools]),
                "response": _turn_to_json(turn),
            }
        )
        return turn

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.real.embed(texts)
        self.entries.append(
            {
                "kind": "embed",
                "request": _sha(texts),
                "response": [[round(v, 6) for v in vector] for vector in vectors],
            }
        )
        return vectors

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.entries, ensure_ascii=False, indent=1) + "\n")


class Replayer:
    """Answers from a recording, in order, checking each request is the one recorded."""

    def __init__(self, path: Path) -> None:
        if not path.exists():
            raise StaleRecording(f"no recording at {path}: run with --record")
        self.entries: list[dict[str, Any]] = json.loads(path.read_text())
        self.path = path

    def _next(self, kind: str, request: str) -> Any:
        if not self.entries:
            raise StaleRecording(f"{self.path.name}: the agent asked for more than was recorded")
        entry = self.entries.pop(0)
        if entry["kind"] != kind or entry["request"] != request:
            raise StaleRecording(
                f"{self.path.name}: the {kind} request changed since it was recorded"
                " (prompt, tools or data): run with --record and review the diff"
            )
        return entry["response"]

    def complete(self, messages: list[Message], tools: list[ToolSpec]) -> AssistantTurn:
        return _turn_from_json(self._next("complete", _sha([messages, tools])))

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = self._next("embed", _sha(texts))
        return vectors
