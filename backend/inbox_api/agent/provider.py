"""The model port (decisión 0007): what the agent needs from a model, and nothing else.

Messages use the OpenAI chat format, which most providers speak, so the loop
can be read without knowing any SDK.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol

Message = dict[str, Any]
ToolSpec = dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, as the model wrote it; parsed and validated by the tool
    # Provider data that must be sent back with the call (Gemini's thought signature).
    extra: dict[str, Any] | None = None


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass(frozen=True)
class AssistantTurn:
    text: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""

    def as_message(self) -> Message:
        """The turn as it must be sent back in the next request."""
        message: Message = {"role": "assistant", "content": self.text}
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments},
                    **({"extra_content": call.extra} if call.extra else {}),
                }
                for call in self.tool_calls
            ]
        return message


class ModelUnavailable(Exception):
    """Every configured model failed for a temporary reason (overloaded, network)."""


class QuotaExhausted(Exception):
    """The provider refused for quota or rate limits: try again another day."""


class ModelProvider(Protocol):
    def complete(self, messages: list[Message], tools: list[ToolSpec]) -> AssistantTurn: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...
