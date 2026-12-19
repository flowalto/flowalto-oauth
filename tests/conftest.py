from __future__ import annotations

from dataclasses import replace
from typing import Any, AsyncIterator, Iterator

import pytest

from oauth_codex.core_types import OAuthTokens
from oauth_codex.resources.responses._helpers import event_from_engine
from oauth_codex.types.responses import ResponseStreamEvent


def _engine_event(data: dict[str, Any]) -> ResponseStreamEvent:
    # Same shape the SSE parser produces: the event dict carries itself as raw.
    data = dict(data)
    data.setdefault("raw", dict(data))
    return event_from_engine(data)


class StubResponse:
    """A canned Responses API result for tests that patch ``responses.create``.

    Chat completions stream every request, so ``responses.stream`` calls the
    patched ``create`` and iterates the result. Iterating plays the payload
    back through the real engine event conversion: an output text delta, then
    ``response.completed`` carrying the payload.
    """

    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def to_dict(self, **_kwargs: Any) -> dict[str, Any]:
        return self._payload

    def _events(self) -> list[ResponseStreamEvent]:
        events = []
        text = self._payload.get("output_text")
        if isinstance(text, str) and text:
            events.append(_engine_event({"type": "response.output_text.delta", "delta": text}))
        events.append(_engine_event({"type": "response.completed", "response": self._payload}))
        return events

    def __iter__(self) -> Iterator[ResponseStreamEvent]:
        return iter(self._events())

    async def __aiter__(self) -> AsyncIterator[ResponseStreamEvent]:
        for event in self._events():
            yield event


class InMemoryTokenStore:
    def __init__(self, tokens: OAuthTokens | None = None) -> None:
        self.tokens = tokens

    def load(self) -> OAuthTokens | None:
        return self.tokens

    def save(self, tokens: OAuthTokens) -> None:
        self.tokens = replace(tokens)

    def delete(self) -> None:
        self.tokens = None


@pytest.fixture
def valid_tokens() -> OAuthTokens:
    return OAuthTokens(
        access_token="access-1",
        refresh_token="refresh-1",
        expires_at=9_999_999_999,
        token_type="Bearer",
        account_id="acct-1",
    )
