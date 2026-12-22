"""Objects returned by the client."""

from __future__ import annotations

from typing import Any, Literal

from ._models import BaseModel


class FunctionCall(BaseModel):
    name: str
    arguments: str


class ToolCall(BaseModel):
    id: str
    type: Literal["function"] = "function"
    function: FunctionCall


class ChatCompletionMessage(BaseModel):
    role: str
    content: str | None = None
    tool_calls: list[ToolCall] | None = None


class ChatCompletionChoice(BaseModel):
    index: int
    message: ChatCompletionMessage
    finish_reason: str | None = None


class ChatCompletionUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatCompletion(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[ChatCompletionChoice]
    usage: ChatCompletionUsage | None = None
    #: The backend's own response object, unmodified in meaning.
    raw_response: dict[str, Any] | None = None


class TokenUsage(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class Response(BaseModel):
    id: str
    model: str | None = None
    status: str | None = None
    output: list[dict[str, Any]] = []
    output_text: str = ""
    usage: TokenUsage | None = None
    #: Why the output stopped early, e.g. ``"length"``. None when it is complete.
    finish_reason: str | None = None
    raw_response: dict[str, Any] | None = None


class ResponseStreamEvent(BaseModel):
    #: The backend's event name, e.g. ``"response.output_text.delta"``.
    type: str
    delta: str | None = None
    error: str | None = None
    #: The complete event as the backend sent it.
    raw: dict[str, Any]


class Model(BaseModel):
    """A model the account can use. The backend's other fields are kept as extras."""

    id: str
    object: str = "model"


class ModelList(BaseModel):
    object: str = "list"
    data: list[Model]


__all__ = [
    "ChatCompletion",
    "ChatCompletionChoice",
    "ChatCompletionMessage",
    "ChatCompletionUsage",
    "FunctionCall",
    "Model",
    "ModelList",
    "Response",
    "ResponseStreamEvent",
    "TokenUsage",
    "ToolCall",
]
