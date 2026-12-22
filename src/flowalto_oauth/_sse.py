from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any


class SSEDecoder:
    """Turns server-sent event text, in chunks of any size, into JSON events."""

    def __init__(self) -> None:
        self._partial_line = ""
        self._event_name: str | None = None
        self._data: list[str] = []

    def feed(self, text: str) -> Iterator[dict[str, Any]]:
        # Split on "\n" only: str.splitlines() also breaks on characters such as
        # U+2028, which can appear unescaped inside the JSON.
        *lines, self._partial_line = (self._partial_line + text).split("\n")
        for line in lines:
            line = line.removesuffix("\r")
            if line.startswith("event:"):
                self._event_name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                self._data.append(line[len("data:") :].strip())
            elif not line:
                yield from self._dispatch()

    def close(self) -> Iterator[dict[str, Any]]:
        """Flush a final event that was not followed by a blank line."""
        yield from self.feed("\n\n")

    def _dispatch(self) -> Iterator[dict[str, Any]]:
        data, name = "\n".join(self._data), self._event_name
        self._data, self._event_name = [], None
        if not data or data == "[DONE]":
            return
        event = json.loads(data)
        if isinstance(event, dict):
            if name:
                event.setdefault("type", name)
            yield event


def decode_sse(text: str) -> Iterator[dict[str, Any]]:
    decoder = SSEDecoder()
    yield from decoder.feed(text)
    yield from decoder.close()
