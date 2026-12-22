from __future__ import annotations

import asyncio
import itertools
import random
import time
from collections.abc import AsyncIterator, Iterator, Mapping
from typing import Any, Self

import httpx

from ._exceptions import APIConnectionError, APIStatusError, APITimeoutError, status_error
from ._sse import SSEDecoder, decode_sse
from ._stream_assembly import assemble_response, to_stream_event
from .auth._oauth import OAuthProvider
from .auth.config import OAuthConfig
from .core_types import TokenStore
from .resources.chat import AsyncChat, AsyncCompletions, Chat, Completions
from .resources.models import AsyncModels, Models
from .resources.responses import AsyncResponses, Responses
from .types import ResponseStreamEvent

DEFAULT_BASE_URL = "https://chatgpt.com/backend-api/codex"


class Beta:
    """``client.beta.chat`` is the same object as ``client.chat``."""

    def __init__(self, chat: Any) -> None:
        self.chat = chat


class _BaseClient:
    """Everything the sync and async clients share: all of it but the I/O."""

    def __init__(
        self,
        *,
        token_store: TokenStore | None = None,
        oauth_config: OAuthConfig | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.auth = OAuthProvider(
            token_store=token_store, oauth_config=oauth_config, timeout=timeout
        )
        self._setup()

    def _setup(self) -> None:
        raise NotImplementedError

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def _retry_delay(self, attempt: int, error: APIStatusError | APIConnectionError) -> float:
        """Seconds to wait before the next attempt. Raises when there is none."""
        status = error.status_code if isinstance(error, APIStatusError) else None
        retryable = status is None or status in {408, 409, 429} or status >= 500
        if not retryable or attempt >= self.max_retries:
            raise error
        return min(0.5 * 2**attempt, 8.0) + random.uniform(0.0, 0.25)


def _connection_error(error: httpx.RequestError) -> APIConnectionError:
    if isinstance(error, httpx.TimeoutException):
        converted: APIConnectionError = APITimeoutError(error.request)
    else:
        converted = APIConnectionError(message=str(error), request=error.request)
    converted.__cause__ = error
    return converted


class Client(_BaseClient):
    def _setup(self) -> None:
        self._http = httpx.Client(timeout=self.timeout)
        self.chat = Chat(Completions(self))
        self.beta = Beta(self.chat)
        self.responses = Responses(self)
        self.models = Models(self)

    def authenticate(self) -> None:
        """Log in through the browser unless a usable login is already stored."""
        self.auth.ensure_valid(interactive=True)

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        json_data: Any = None,
    ) -> httpx.Response:
        """Send an authenticated request and return the complete response."""
        headers = {**(headers or {}), **self.auth.get_headers()}
        for attempt in itertools.count():
            try:
                response = self._http.request(
                    method, self._url(path), params=params, headers=headers, json=json_data
                )
            except httpx.RequestError as error:
                delay = self._retry_delay(attempt, _connection_error(error))
            else:
                if response.status_code < 400:
                    return response
                delay = self._retry_delay(attempt, status_error(response))
            time.sleep(delay)
        raise AssertionError("unreachable")

    def _create_response(self, payload: dict[str, Any]) -> dict[str, Any]:
        # Read in full before parsing, so a dropped connection can be retried.
        response = self.request("POST", "/responses", json_data=payload)
        return assemble_response(decode_sse(response.text))

    def _stream_response(self, payload: dict[str, Any]) -> Iterator[ResponseStreamEvent]:
        headers = self.auth.get_headers()
        for attempt in itertools.count():
            started = False
            try:
                with self._http.stream(
                    "POST", self._url("/responses"), headers=headers, json=payload
                ) as response:
                    if response.status_code < 400:
                        started = True
                        decoder = SSEDecoder()
                        for chunk in response.iter_text():
                            yield from map(to_stream_event, decoder.feed(chunk))
                        yield from map(to_stream_event, decoder.close())
                        return
                    response.read()
                    delay = self._retry_delay(attempt, status_error(response))
            except httpx.RequestError as error:
                # Events already handed out cannot be taken back, so do not retry.
                if started:
                    raise _connection_error(error)
                delay = self._retry_delay(attempt, _connection_error(error))
            time.sleep(delay)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


class AsyncClient(_BaseClient):
    def _setup(self) -> None:
        self._http = httpx.AsyncClient(timeout=self.timeout)
        self.chat = AsyncChat(AsyncCompletions(self))
        self.beta = Beta(self.chat)
        self.responses = AsyncResponses(self)
        self.models = AsyncModels(self)

    async def authenticate(self) -> None:
        """Log in through the browser unless a usable login is already stored."""
        await self.auth.aensure_valid(interactive=True)

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        json_data: Any = None,
    ) -> httpx.Response:
        """Send an authenticated request and return the complete response."""
        headers = {**(headers or {}), **await self.auth.aget_headers()}
        for attempt in itertools.count():
            try:
                response = await self._http.request(
                    method, self._url(path), params=params, headers=headers, json=json_data
                )
            except httpx.RequestError as error:
                delay = self._retry_delay(attempt, _connection_error(error))
            else:
                if response.status_code < 400:
                    return response
                delay = self._retry_delay(attempt, status_error(response))
            await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    async def _create_response(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = await self.request("POST", "/responses", json_data=payload)
        return assemble_response(decode_sse(response.text))

    async def _stream_response(
        self, payload: dict[str, Any]
    ) -> AsyncIterator[ResponseStreamEvent]:
        headers = await self.auth.aget_headers()
        for attempt in itertools.count():
            started = False
            try:
                async with self._http.stream(
                    "POST", self._url("/responses"), headers=headers, json=payload
                ) as response:
                    if response.status_code < 400:
                        started = True
                        decoder = SSEDecoder()
                        async for chunk in response.aiter_text():
                            for event in decoder.feed(chunk):
                                yield to_stream_event(event)
                        for event in decoder.close():
                            yield to_stream_event(event)
                        return
                    await response.aread()
                    delay = self._retry_delay(attempt, status_error(response))
            except httpx.RequestError as error:
                if started:
                    raise _connection_error(error)
                delay = self._retry_delay(attempt, _connection_error(error))
            await asyncio.sleep(delay)

    async def close(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()
