from __future__ import annotations

import json
from typing import Any

from .tooling import is_pydantic_model, strict_response_format, to_responses_tool

_MAX_TOKEN_NAMES = ("max_output_tokens", "max_completion_tokens", "max_tokens")


def _flatten_named(value: Any, key: str) -> Any:
    """Lift ``{"type": key, key: {...}}`` (chat shape) to ``{"type": key, ...}``."""
    if isinstance(value, dict) and isinstance(value.get(key), dict):
        rest = {k: v for k, v in value.items() if k != key}
        return {**rest, **value[key]}
    return value


def _as_dict(value: Any) -> dict[str, Any]:
    """Accept plain dicts and message objects taken from a completion."""
    return value if isinstance(value, dict) else value.model_dump(exclude_none=True)


def _content(content: Any) -> Any:
    """Rename Chat Completions content parts to their Responses types."""
    if not isinstance(content, list):
        return content
    parts: list[Any] = []
    for part in content:
        kind = part.get("type") if isinstance(part, dict) else None
        if kind == "text":
            part = {**part, "type": "input_text"}
        elif kind == "image_url":
            image = part["image_url"]
            image = image if isinstance(image, dict) else {"url": image}
            rest = {k: v for k, v in image.items() if k != "url"}
            part = {"type": "input_image", "image_url": image["url"], **rest}
        parts.append(part)
    return parts


def function_call_output(call_id: str, output: Any) -> dict[str, Any]:
    if not isinstance(output, str):
        output = json.dumps(output, default=str)
    return {"type": "function_call_output", "call_id": call_id, "output": output}


def _messages_to_input(messages: list[Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for message in map(_as_dict, messages):
        if message.get("type") in {"function_call", "function_call_output"}:
            items.append(message)
            continue
        if message["role"] == "tool":
            items.append(
                function_call_output(message["tool_call_id"], message.get("content", ""))
            )
            continue

        tool_calls = message.get("tool_calls") or []
        content = message.get("content")
        if content is not None and (content or not tool_calls):
            items.append({"role": message["role"], "content": _content(content)})
        for call in map(_as_dict, tool_calls):
            function = _as_dict(call["function"])
            arguments = function.get("arguments") or "{}"
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments)
            items.append(
                {
                    "type": "function_call",
                    "call_id": call["id"],
                    "name": function["name"],
                    "arguments": arguments,
                }
            )
    return items


def build_request_payload(values: dict[str, Any]) -> dict[str, Any]:
    """Build the body for the Codex backend's ``/responses`` endpoint.

    Chat Completions spellings that have an exact Responses equivalent are
    translated. Everything else is sent as given, so the backend names any
    parameter it does not support instead of it being dropped unnoticed.
    """
    payload = {k: v for k, v in values.items() if v is not None}

    # The backend rejects requests that are not streamed or that ask to be stored.
    payload["stream"] = True
    payload.setdefault("store", False)

    messages = payload.pop("messages", None)
    if messages is not None:
        if "input" in payload:
            raise ValueError("Pass either input or messages, not both")
        payload["input"] = _messages_to_input(messages)

    # The backend accepts only a list of input items.
    if isinstance(payload.get("input"), str):
        payload["input"] = [{"role": "user", "content": payload["input"]}]
    elif isinstance(payload.get("input"), dict):
        payload["input"] = [payload["input"]]

    if "tools" in payload:
        payload["tools"] = [
            to_responses_tool(_flatten_named(tool, "function")) for tool in payload["tools"]
        ]
    if "tool_choice" in payload:
        payload["tool_choice"] = _flatten_named(payload["tool_choice"], "function")

    response_format = payload.pop("response_format", None)
    if response_format is not None:
        text = dict(payload.get("text") or {})
        if "format" in text:
            raise ValueError("Pass either response_format or text.format, not both")
        if is_pydantic_model(response_format):
            text["format"] = strict_response_format(response_format)
        else:
            text["format"] = _flatten_named(response_format, "json_schema")
        payload["text"] = text

    effort = payload.pop("reasoning_effort", None)
    if effort is not None:
        reasoning = dict(payload.get("reasoning") or {})
        if "effort" in reasoning:
            raise ValueError("Pass either reasoning_effort or reasoning.effort, not both")
        payload["reasoning"] = {**reasoning, "effort": effort}

    limits = [name for name in _MAX_TOKEN_NAMES if name in payload]
    if len(limits) > 1:
        raise ValueError(f"Pass only one of {', '.join(limits)}")
    if limits:
        payload["max_output_tokens"] = payload.pop(limits[0])

    return payload
