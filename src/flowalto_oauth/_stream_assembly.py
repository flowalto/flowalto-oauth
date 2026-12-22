from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ._exceptions import APIError
from .types import ResponseStreamEvent

_FINISH_REASONS = {"max_output_tokens": "length"}


def _event_error(event: dict[str, Any]) -> Any:
    if event.get("type") == "response.failed":
        return (event.get("response") or {}).get("error")
    return event.get("error") or event.get("message")


def _error_message(error: Any) -> str:
    if isinstance(error, dict):
        return error.get("message") or str(error)
    return str(error) if error else "unknown server error"


def to_stream_event(event: dict[str, Any]) -> ResponseStreamEvent:
    delta = event.get("delta")
    failed = event.get("type") in {"error", "response.failed"}
    return ResponseStreamEvent(
        type=event.get("type", "event"),
        delta=delta if isinstance(delta, str) else None,
        error=_error_message(_event_error(event)) if failed else None,
        raw=event,
    )


def assemble_response(events: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Assemble one response object from a stream's events.

    A response cut short by the backend is returned with the output it produced
    and a ``finish_reason`` saying why. A failed one raises ``APIError``.
    """
    final: dict[str, Any] | None = None
    text: list[str] = []
    items: dict[str, dict[str, Any]] = {}

    for event in events:
        kind = event.get("type")
        if kind in {"error", "response.failed"}:
            error = _event_error(event)
            raise APIError(f"The response failed: {_error_message(error)}", body=error)
        if kind == "response.output_text.delta":
            text.append(event.get("delta") or "")
        elif kind == "response.output_item.done":
            item = event.get("item") or {}
            items[item.get("id") or f"item_{len(items)}"] = item
        elif kind in {"response.completed", "response.incomplete"}:
            final = event.get("response")

    if final is None:
        raise APIError("The stream ended without a final response event")

    response = dict(final)
    response.setdefault("output_text", "".join(text))
    # The final event can leave `output` empty; the items were sent on their own.
    if not response.get("output"):
        response["output"] = list(items.values())

    reason = (response.get("incomplete_details") or {}).get("reason")
    if reason:
        response["finish_reason"] = _FINISH_REASONS.get(reason, reason)
    return response
