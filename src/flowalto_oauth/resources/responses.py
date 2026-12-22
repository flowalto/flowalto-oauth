from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import TYPE_CHECKING, Any, Literal, overload

from pydantic import BaseModel

from .._request_payload import build_request_payload
from ..tooling import require_pydantic_model
from ..types import Response, ResponseStreamEvent

if TYPE_CHECKING:
    from .._client import AsyncClient, Client


def _to_response(data: dict[str, Any], parse_as: type[BaseModel] | None = None) -> Response:
    fields = {name: data[name] for name in Response.model_fields if data.get(name) is not None}
    response = Response(**fields, raw_response=data)
    if parse_as is not None:
        setattr(response, "parsed", parse_as.model_validate_json(response.output_text))
    return response


class Responses:
    """The backend's native API.

    ``params`` are sent to the backend, after the translations described in
    ``build_request_payload``.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

    @overload
    def create(self, *, model: str, stream: Literal[False] = False, **params: Any) -> Response: ...

    @overload
    def create(
        self, *, model: str, stream: Literal[True], **params: Any
    ) -> Iterator[ResponseStreamEvent]: ...

    def create(
        self, *, model: str, stream: bool = False, **params: Any
    ) -> Response | Iterator[ResponseStreamEvent]:
        if stream:
            return self.stream(model=model, **params)
        payload = build_request_payload({"model": model, **params})
        return _to_response(self._client._create_response(payload))

    def stream(self, *, model: str, **params: Any) -> Iterator[ResponseStreamEvent]:
        """Yield the backend's events as they arrive."""
        payload = build_request_payload({"model": model, **params})
        return self._client._stream_response(payload)

    def parse(self, *, model: str, response_format: type[BaseModel], **params: Any) -> Response:
        """Create a response whose ``parsed`` is an instance of ``response_format``."""
        require_pydantic_model(response_format)
        payload = build_request_payload(
            {"model": model, "response_format": response_format, **params}
        )
        return _to_response(self._client._create_response(payload), response_format)


class AsyncResponses:
    """Async counterpart of :class:`Responses`."""

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    @overload
    async def create(
        self, *, model: str, stream: Literal[False] = False, **params: Any
    ) -> Response: ...

    @overload
    async def create(
        self, *, model: str, stream: Literal[True], **params: Any
    ) -> AsyncIterator[ResponseStreamEvent]: ...

    async def create(
        self, *, model: str, stream: bool = False, **params: Any
    ) -> Response | AsyncIterator[ResponseStreamEvent]:
        if stream:
            return await self.stream(model=model, **params)
        payload = build_request_payload({"model": model, **params})
        return _to_response(await self._client._create_response(payload))

    async def stream(self, *, model: str, **params: Any) -> AsyncIterator[ResponseStreamEvent]:
        """Return an iterator over the backend's events as they arrive."""
        payload = build_request_payload({"model": model, **params})
        return self._client._stream_response(payload)

    async def aparse(
        self, *, model: str, response_format: type[BaseModel], **params: Any
    ) -> Response:
        """Create a response whose ``parsed`` is an instance of ``response_format``."""
        require_pydantic_model(response_format)
        payload = build_request_payload(
            {"model": model, "response_format": response_format, **params}
        )
        return _to_response(await self._client._create_response(payload), response_format)
