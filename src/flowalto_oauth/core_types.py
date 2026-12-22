"""Core public data types.

`Message` is a single input message, and `listMessage` is the list passed to
methods such as `client.chat.completions.create(...)`:

    [{"role": "user", "content": "hello"}]
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Protocol, TypeAlias

Message: TypeAlias = dict[str, Any]
listMessage: TypeAlias = list[Message]


@dataclass
class OAuthTokens:
    access_token: str
    api_key: str | None = None
    refresh_token: str | None = None
    id_token: str | None = None
    token_type: str = "Bearer"
    scope: str | None = None
    expires_at: float | None = None
    account_id: str | None = None
    last_refresh: float | None = None

    def is_expired(self, *, leeway_seconds: int = 0) -> bool:
        if self.expires_at is None:
            return False
        return time.time() + max(leeway_seconds, 0) >= self.expires_at


class TokenStore(Protocol):
    def load(self) -> OAuthTokens | None: ...

    def save(self, tokens: OAuthTokens) -> None: ...

    def delete(self) -> None: ...
