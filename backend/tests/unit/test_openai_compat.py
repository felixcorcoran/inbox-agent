import json
from typing import Any

import httpx
import pytest

from inbox_api.agent.openai_compat import OpenAICompatible
from inbox_api.agent.provider import ModelUnavailable, QuotaExhausted


def provider(handler: Any) -> OpenAICompatible:
    client = httpx.Client(base_url="https://llm.test/v1", transport=httpx.MockTransport(handler))
    return OpenAICompatible(
        base_url="unused", api_key="unused", models=["first", "second"],
        embedding_model="embed", client=client,
    )  # fmt: skip


def answer(message: dict[str, Any]) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": message}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3},
        },
    )


def test_tool_calls_keep_the_providers_extra_data_for_the_next_turn() -> None:
    signature = {"google": {"thought_signature": "abc"}}

    def handle(request: httpx.Request) -> httpx.Response:
        return answer(
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "1",
                        "type": "function",
                        "function": {"name": "list_services", "arguments": "{}"},
                        "extra_content": signature,
                    }
                ],
            }
        )

    turn = provider(handle).complete([{"role": "user", "content": "hola"}], [])

    assert turn.model == "first"
    assert turn.tool_calls[0].name == "list_services"
    assert turn.usage.prompt_tokens == 12
    assert turn.as_message()["tool_calls"][0]["extra_content"] == signature


def test_hidden_thinking_tokens_count_as_completion() -> None:
    # gemini-3.5-flash reports its thinking only in the total, and bills it as output.
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Hola"}}],
                "usage": {"prompt_tokens": 35, "completion_tokens": 17, "total_tokens": 615},
            },
        )

    usage = provider(handle).complete([{"role": "user", "content": "hola"}], []).usage

    assert (usage.prompt_tokens, usage.completion_tokens) == (35, 580)


@pytest.mark.parametrize("status", [503, 500, 404])
def test_an_overloaded_or_retired_model_falls_back_to_the_next(status: int) -> None:
    asked: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        asked.append(model)
        if model == "first":
            return httpx.Response(status, json=[{"error": {"code": status}}])
        return answer({"content": "ok"})

    turn = provider(handle).complete([], [])

    assert asked == ["first", "second"]
    assert (turn.model, turn.text) == ("second", "ok")


def test_when_every_model_fails_the_run_can_be_retried() -> None:
    with pytest.raises(ModelUnavailable):
        provider(lambda request: httpx.Response(503, json=[])).complete([], [])


def test_quota_errors_stop_at_once() -> None:
    asked: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content)["model"])
        return httpx.Response(429, json={"error": "quota"})

    with pytest.raises(QuotaExhausted):
        provider(handle).complete([], [])
    assert asked == ["first"]


def test_embeddings_ask_for_768_dimensions_and_keep_order() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["dimensions"] == 768
        return httpx.Response(
            200,
            json={"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]},
        )

    assert provider(handle).embed(["a", "b"]) == [[1.0], [2.0]]


def test_embeddings_without_an_index_keep_input_order() -> None:
    # Gemini's compatible endpoint leaves the index out.
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"embedding": [1.0]}, {"embedding": [2.0]}]})

    assert provider(handle).embed(["a", "b"]) == [[1.0], [2.0]]


def test_a_per_minute_limit_moves_on_to_the_next_model() -> None:
    asked: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        asked.append(model)
        if model == "first":
            return httpx.Response(
                429,
                json=[{"error": {"code": 429, "details": [{"violations": [
                    {"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}
                ]}, {"retryDelay": "25s"}]}}],
            )  # fmt: skip
        return answer({"content": "ok"})

    assert provider(handle).complete([], []).model == "second"
    assert asked == ["first", "second"]


def test_when_every_model_is_rate_limited_the_run_is_retried_not_stopped() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json=[{"error": {"details": [{"retryDelay": "10s"}]}}])

    with pytest.raises(ModelUnavailable):
        provider(handle).complete([], [])


def test_a_daily_quota_stops_for_the_day() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429, json=[{"error": {"details": [{"violations": [
                {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}
            ]}]}}],
        )  # fmt: skip

    with pytest.raises(QuotaExhausted):
        provider(handle).complete([], [])
