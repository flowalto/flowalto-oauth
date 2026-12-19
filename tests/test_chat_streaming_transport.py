"""Chat completions against a fake Codex backend, at the HTTP transport.

The real backend rejects any /responses request without ``stream: true``
(HTTP 400, ``{"detail": "Stream must be set to true"}``). These tests run the
real client, engine, SSE parser and result builder against a fake backend
with that same rule, so they prove what goes over the wire.
"""

from __future__ import annotations

import json
from typing import Any, cast

import httpx
import pytest

import oauth_codex
from conftest import InMemoryTokenStore
from oauth_codex.core_types import OAuthTokens


def _tokens() -> InMemoryTokenStore:
    return InMemoryTokenStore(
        OAuthTokens(access_token="a", refresh_token="r", expires_at=9_999_999_999)
    )


def _sse(events: list[dict[str, Any]]) -> str:
    return "".join(
        f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
    )


TEXT_EVENTS = [
    {"type": "response.created", "response": {"id": "resp_1", "output": []}},
    {
        "type": "response.output_item.added",
        "item": {"id": "msg_1", "type": "message", "role": "assistant", "content": []},
    },
    {"type": "response.output_text.delta", "item_id": "msg_1", "delta": "Hel"},
    {"type": "response.output_text.delta", "item_id": "msg_1", "delta": "lo"},
    {
        "type": "response.output_item.done",
        "item": {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "Hello"}],
        },
    },
    {
        "type": "response.completed",
        "response": {
            "id": "resp_1",
            "model": "gpt-test",
            "output": [],
            "usage": {"input_tokens": 7, "output_tokens": 2, "total_tokens": 9},
        },
    },
]

TOOL_EVENTS = [
    {"type": "response.created", "response": {"id": "resp_2", "output": []}},
    {
        "type": "response.output_item.added",
        "item": {
            "id": "fc_1",
            "type": "function_call",
            "call_id": "call_1",
            "name": "get_weather",
            "arguments": "",
        },
    },
    {"type": "response.function_call_arguments.delta", "item_id": "fc_1", "delta": '{"city":'},
    {"type": "response.function_call_arguments.delta", "item_id": "fc_1", "delta": '"Seoul"}'},
    {
        "type": "response.function_call_arguments.done",
        "item_id": "fc_1",
        "arguments": '{"city":"Seoul"}',
    },
    {
        "type": "response.output_item.done",
        "item": {
            "id": "fc_1",
            "type": "function_call",
            "call_id": "call_1",
            "name": "get_weather",
            "arguments": '{"city":"Seoul"}',
        },
    },
    {
        "type": "response.completed",
        "response": {
            "id": "resp_2",
            "model": "gpt-test",
            "output": [],
            "usage": {"input_tokens": 5, "output_tokens": 3, "total_tokens": 8},
        },
    },
]

TOOLS = [{"type": "function", "name": "get_weather", "parameters": {"type": "object"}}]


class FakeCodexBackend:
    """Answers POST /responses like the Codex backend and records every request."""

    def __init__(self, events: list[dict[str, Any]]) -> None:
        self.events = events
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        self.requests.append({"method": request.method, "path": request.url.path, "body": body})
        if not body.get("stream"):
            return httpx.Response(400, json={"detail": "Stream must be set to true"})
        return httpx.Response(
            200, text=_sse(self.events), headers={"content-type": "text/event-stream"}
        )

    @property
    def posts(self) -> list[dict[str, Any]]:
        return [r for r in self.requests if r["method"] == "POST" and r["path"].endswith("/responses")]


def _client(backend: FakeCodexBackend) -> Any:
    client = cast(Any, oauth_codex.Client(token_store=_tokens(), max_retries=0))
    client._client = httpx.Client(transport=httpx.MockTransport(backend))
    return client


def _async_client(backend: FakeCodexBackend) -> Any:
    client = cast(Any, oauth_codex.AsyncClient(token_store=_tokens(), max_retries=0))
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(backend))
    return client


def _assert_text(completion: Any) -> None:
    assert completion.choices[0].message.content == "Hello"
    assert completion.choices[0].finish_reason == "stop"
    assert completion.usage.prompt_tokens == 7
    assert completion.usage.completion_tokens == 2
    assert completion.usage.total_tokens == 9


def _assert_tool_call(completion: Any) -> None:
    message = completion.choices[0].message
    assert message.content is None
    assert message.tool_calls is not None and len(message.tool_calls) == 1
    assert message.tool_calls[0].id == "call_1"
    assert message.tool_calls[0].function.name == "get_weather"
    assert json.loads(message.tool_calls[0].function.arguments) == {"city": "Seoul"}
    assert completion.choices[0].finish_reason == "tool_calls"
    assert completion.usage.total_tokens == 8


def test_chat_create_sends_one_streaming_request() -> None:
    backend = FakeCodexBackend(TEXT_EVENTS)
    completion = _client(backend).chat.completions.create(
        model="gpt-test", messages=[{"role": "user", "content": "hi"}]
    )

    assert len(backend.posts) == 1
    body = backend.posts[0]["body"]
    assert body["stream"] is True
    assert all(value is not None for value in body.values())
    assert "previous_response_id" not in body
    _assert_text(completion)


def test_chat_create_assembles_streamed_tool_calls() -> None:
    backend = FakeCodexBackend(TOOL_EVENTS)
    completion = _client(backend).chat.completions.create(
        model="gpt-test", messages=[{"role": "user", "content": "weather?"}], tools=TOOLS
    )

    assert len(backend.posts) == 1
    _assert_tool_call(completion)


def test_chat_create_surfaces_a_real_bad_request() -> None:
    def reject(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"detail": "Unsupported model"})

    client = cast(Any, oauth_codex.Client(token_store=_tokens(), max_retries=0))
    client._client = httpx.Client(transport=httpx.MockTransport(reject))

    with pytest.raises(oauth_codex.BadRequestError):
        client.chat.completions.create(
            model="nope", messages=[{"role": "user", "content": "hi"}]
        )


@pytest.mark.asyncio
async def test_async_chat_create_sends_one_streaming_request() -> None:
    backend = FakeCodexBackend(TEXT_EVENTS)
    completion = await _async_client(backend).chat.completions.create(
        model="gpt-test", messages=[{"role": "user", "content": "hi"}]
    )

    assert len(backend.posts) == 1
    assert backend.posts[0]["body"]["stream"] is True
    _assert_text(completion)


@pytest.mark.asyncio
async def test_async_chat_create_assembles_streamed_tool_calls() -> None:
    backend = FakeCodexBackend(TOOL_EVENTS)
    completion = await _async_client(backend).chat.completions.create(
        model="gpt-test", messages=[{"role": "user", "content": "weather?"}], tools=TOOLS
    )

    assert len(backend.posts) == 1
    _assert_tool_call(completion)
