from __future__ import annotations

import inspect
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from .._request_payload import build_request_payload, function_call_output
from ..tooling import call_tool, require_pydantic_model
from ..types import ChatCompletion, ToolCall

if TYPE_CHECKING:
    from .._client import AsyncClient, Client


def _payload(model: str, messages: list[Any], params: dict[str, Any]) -> dict[str, Any]:
    if params.pop("stream", False):
        raise ValueError("Chat completions cannot be streamed; use client.responses.stream")
    return build_request_payload({"model": model, "messages": messages, **params})


def _to_completion(response: dict[str, Any], requested_model: str) -> ChatCompletion:
    tool_calls = [
        {
            "id": item["call_id"],
            "type": "function",
            "function": {"name": item["name"], "arguments": item.get("arguments") or "{}"},
        }
        for item in response["output"]
        if item.get("type") == "function_call"
    ]
    usage = response.get("usage") or {}
    finish_reason = response.get("finish_reason") or ("tool_calls" if tool_calls else "stop")
    return ChatCompletion.model_validate(
        {
            "id": response["id"],
            "created": int(response.get("created_at") or time.time()),
            "model": response.get("model") or requested_model,
            "choices": [
                {
                    "index": 0,
                    "finish_reason": finish_reason,
                    "message": {
                        "role": "assistant",
                        "content": response["output_text"] or (None if tool_calls else ""),
                        "tool_calls": tool_calls or None,
                    },
                }
            ],
            "usage": {
                "prompt_tokens": usage.get("input_tokens") or 0,
                "completion_tokens": usage.get("output_tokens") or 0,
                "total_tokens": usage.get("total_tokens") or 0,
            },
            "raw_response": response,
        }
    )


def _with_parsed(completion: ChatCompletion, model: type[BaseModel]) -> ChatCompletion:
    message = completion.choices[0].message
    parsed = model.model_validate_json(message.content or "")
    setattr(completion, "parsed", parsed)
    setattr(message, "parsed", parsed)
    return completion


class _ToolLoop:
    """The conversation and tools of one run_tools call.

    The backend stores nothing between requests, so every round sends the whole
    conversation, including the model's own tool calls.
    """

    def __init__(self, messages: list[Any], tools: list[Any], max_rounds: int) -> None:
        if max_rounds < 1:
            raise ValueError("max_rounds must be >= 1")
        self.functions: dict[str, Callable[..., Any]] = {
            tool.__name__: tool for tool in tools if callable(tool)
        }
        if not self.functions:
            raise ValueError("run_tools requires callable tools")
        self.messages = list(messages)

    def pending_calls(self, completion: ChatCompletion) -> list[ToolCall]:
        message = completion.choices[0].message
        self.messages.append(message)
        return message.tool_calls or []

    def call(self, call: ToolCall) -> Any:
        return call_tool(self.functions, call.function.name, call.function.arguments)

    def add_output(self, call: ToolCall, output: Any) -> None:
        self.messages.append(function_call_output(call.id, output))


_OUT_OF_ROUNDS = "run_tools exceeded max_rounds without reaching a final response"


class Completions:
    """OpenAI-style chat completions.

    ``params`` are sent to the backend, after the translations described in
    ``build_request_payload``.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

    def create(self, *, model: str, messages: list[Any], **params: Any) -> ChatCompletion:
        payload = _payload(model, messages, params)
        return _to_completion(self._client._create_response(payload), model)

    def parse(
        self, *, model: str, messages: list[Any], response_format: type[BaseModel], **params: Any
    ) -> ChatCompletion:
        """Create a completion whose ``parsed`` is an instance of ``response_format``."""
        require_pydantic_model(response_format)
        completion = self.create(
            model=model, messages=messages, response_format=response_format, **params
        )
        return _with_parsed(completion, response_format)

    def run_tools(
        self,
        *,
        model: str,
        messages: list[Any],
        tools: list[Any],
        max_rounds: int = 10,
        **params: Any,
    ) -> ChatCompletion:
        """Call the functions in ``tools`` as the model asks, until it answers."""
        loop = _ToolLoop(messages, tools, max_rounds)
        for _ in range(max_rounds):
            completion = self.create(model=model, messages=loop.messages, tools=tools, **params)
            calls = loop.pending_calls(completion)
            if not calls:
                return completion
            for call in calls:
                output = loop.call(call)
                if inspect.iscoroutine(output):
                    output.close()
                    raise TypeError(
                        f"Tool '{call.function.name}' is async; use AsyncClient and arun_tools"
                    )
                loop.add_output(call, output)
        raise RuntimeError(_OUT_OF_ROUNDS)


class AsyncCompletions:
    """Async counterpart of :class:`Completions`."""

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def create(self, *, model: str, messages: list[Any], **params: Any) -> ChatCompletion:
        payload = _payload(model, messages, params)
        return _to_completion(await self._client._create_response(payload), model)

    async def aparse(
        self, *, model: str, messages: list[Any], response_format: type[BaseModel], **params: Any
    ) -> ChatCompletion:
        """Create a completion whose ``parsed`` is an instance of ``response_format``."""
        require_pydantic_model(response_format)
        completion = await self.create(
            model=model, messages=messages, response_format=response_format, **params
        )
        return _with_parsed(completion, response_format)

    async def arun_tools(
        self,
        *,
        model: str,
        messages: list[Any],
        tools: list[Any],
        max_rounds: int = 10,
        **params: Any,
    ) -> ChatCompletion:
        """Call the functions in ``tools``, sync or async, until the model answers."""
        loop = _ToolLoop(messages, tools, max_rounds)
        for _ in range(max_rounds):
            completion = await self.create(
                model=model, messages=loop.messages, tools=tools, **params
            )
            calls = loop.pending_calls(completion)
            if not calls:
                return completion
            for call in calls:
                output = loop.call(call)
                if inspect.isawaitable(output):
                    output = await output
                loop.add_output(call, output)
        raise RuntimeError(_OUT_OF_ROUNDS)


class Chat:
    def __init__(self, completions: Completions) -> None:
        self.completions = completions


class AsyncChat:
    def __init__(self, completions: AsyncCompletions) -> None:
        self.completions = completions
