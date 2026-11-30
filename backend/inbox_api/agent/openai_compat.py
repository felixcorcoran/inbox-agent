"""An OpenAI-compatible chat and embeddings API, called with plain HTTP.

Used with Gemini's compatible endpoint by default. No SDK: fewer dependencies
for a serverless cold start, and every byte sent is visible here.
"""

import logging
from typing import Any

import httpx

from inbox_api.agent.provider import (
    AssistantTurn,
    Message,
    ModelUnavailable,
    QuotaExhausted,
    ToolCall,
    ToolSpec,
    Usage,
)

log = logging.getLogger(__name__)

EMBEDDING_DIMENSIONS = 768
TIMEOUT = httpx.Timeout(25.0, connect=5.0)


class OpenAICompatible:
    """Chat with tools and embeddings over an OpenAI-compatible API.

    Errors map to the port's two kinds: ModelUnavailable (overloaded, per-minute
    limits on every model, network) is retried later; QuotaExhausted (a daily
    quota) stops the assistant until the next day.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        models: list[str],
        embedding_model: str,
        client: httpx.Client | None = None,
    ) -> None:
        if not models:
            raise ValueError("at least one model is needed")
        self.models = models
        self.embedding_model = embedding_model
        self.client = client or httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT,
        )

    def complete(self, messages: list[Message], tools: list[ToolSpec]) -> AssistantTurn:
        """Tries each model in order; overloaded or failing ones are skipped."""
        problems: list[str] = []
        for model in self.models:
            try:
                response = self.client.post(
                    "/chat/completions",
                    json={
                        "model": model,
                        "messages": messages,
                        "tools": tools,
                        "temperature": 0.2,
                    },
                )
            except httpx.HTTPError as exc:
                problems.append(f"{model}: {type(exc).__name__}")
                continue
            if response.status_code == 429:
                if _per_minute(response):
                    # Free tiers limit requests per minute and per model: the next
                    # model has its own allowance, and this one is back in seconds.
                    problems.append(f"{model}: per-minute limit")
                    continue
                raise QuotaExhausted(f"{model}: {_error_text(response)}")
            if response.status_code >= 500 or response.status_code == 404:
                # Overloaded, or retired for new keys: the next model may work.
                problems.append(f"{model}: {response.status_code}")
                continue
            if response.status_code >= 400:
                raise ModelUnavailable(f"{model}: {response.status_code} {_error_text(response)}")
            return _parse_turn(response.json(), model)
        raise ModelUnavailable("; ".join(problems))

    def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = self.client.post(
                "/embeddings",
                json={
                    "model": self.embedding_model,
                    "input": texts,
                    "dimensions": EMBEDDING_DIMENSIONS,
                },
            )
        except httpx.HTTPError as exc:
            raise ModelUnavailable(type(exc).__name__) from exc
        if response.status_code == 429:
            raise QuotaExhausted(_error_text(response))
        if response.status_code >= 400:
            raise ModelUnavailable(f"{response.status_code} {_error_text(response)}")
        data = response.json()["data"]
        # OpenAI sends an index per item; Gemini's compatible endpoint does not,
        # and returns them in input order.
        if all("index" in item for item in data):
            data = sorted(data, key=lambda item: item["index"])
        return [item["embedding"] for item in data]


def _error_text(response: httpx.Response) -> str:
    return response.text[:300]


def _per_minute(response: httpx.Response) -> bool:
    """Whether a 429 is a per-minute rate limit (wait) rather than a daily quota (stop).

    Gemini names the exhausted quota, e.g. GenerateRequestsPerMinutePerProjectPerModel.
    Without a name, a short retry delay also means per-minute.
    """
    text = response.text
    if "PerDay" in text:
        return False
    return "PerMinute" in text or "retryDelay" in text


def _parse_turn(body: Any, model: str) -> AssistantTurn:
    # Gemini's compatible endpoint wraps errors in a list.
    if isinstance(body, list):
        raise ModelUnavailable(f"{model}: {str(body)[:300]}")
    message = body["choices"][0]["message"]
    calls = [
        ToolCall(
            id=call.get("id") or f"call_{index}",
            name=call["function"]["name"],
            arguments=call["function"].get("arguments") or "{}",
            extra=call.get("extra_content"),
        )
        for index, call in enumerate(message.get("tool_calls") or [])
    ]
    usage = body.get("usage") or {}
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    # Models that "think" (gemini-3.5-flash) report those tokens only in the
    # total, and they are billed as output: count them as completion.
    completion = max(completion, int(usage.get("total_tokens") or 0) - prompt)
    return AssistantTurn(
        text=message.get("content"),
        tool_calls=calls,
        usage=Usage(prompt_tokens=prompt, completion_tokens=completion),
        model=model,
    )
