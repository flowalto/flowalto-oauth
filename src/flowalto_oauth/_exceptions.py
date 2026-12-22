from __future__ import annotations

from typing import Any

import httpx


class OAuthCodexError(Exception):
    """Base class for the API and authentication errors this package raises."""


CodexError = OAuthCodexError


class APIError(OAuthCodexError):
    """A request failed, or its response reported a failure.

    Attributes:
        message: Human-readable error message.
        request: Originating `httpx.Request` when available.
        body: Raw parsed error body when available.
        code: Provider error code when present in `body`.
        param: Provider parameter name when present in `body`.
        type: Provider error type when present in `body`.
    """

    def __init__(
        self, message: str, request: httpx.Request | None = None, *, body: Any = None
    ) -> None:
        super().__init__(message)
        self.message = message
        self.request = request
        self.body = body
        details = body if isinstance(body, dict) else {}
        if isinstance(details.get("error"), dict):
            details = details["error"]
        self.code: str | None = details.get("code")
        self.param: str | None = details.get("param")
        self.type: str | None = details.get("type")


class APIStatusError(APIError):
    """The API answered with an HTTP error status.

    Attributes:
        response: Full `httpx.Response`.
        status_code: HTTP status code from the response.
        request_id: Request identifier from the `x-request-id` header when present.
    """

    def __init__(self, message: str, *, response: httpx.Response, body: Any = None) -> None:
        super().__init__(message, response.request, body=body)
        self.response = response
        self.status_code = response.status_code
        self.request_id = response.headers.get("x-request-id")


class APIConnectionError(APIError):
    """Network-level connection failure while talking to the API."""

    def __init__(
        self, *, message: str = "Connection error.", request: httpx.Request | None = None
    ) -> None:
        super().__init__(message, request)


class APITimeoutError(APIConnectionError):
    """Request timeout while waiting for the API response."""

    def __init__(self, request: httpx.Request | None = None) -> None:
        super().__init__(message="Request timed out.", request=request)


class BadRequestError(APIStatusError):
    """HTTP 400 response from the API."""


class AuthenticationError(APIStatusError):
    """HTTP 401 response from the API."""


class PermissionDeniedError(APIStatusError):
    """HTTP 403 response from the API."""


class NotFoundError(APIStatusError):
    """HTTP 404 response from the API."""


class ConflictError(APIStatusError):
    """HTTP 409 response from the API."""


class UnprocessableEntityError(APIStatusError):
    """HTTP 422 response from the API."""


class RateLimitError(APIStatusError):
    """HTTP 429 response from the API."""


class InternalServerError(APIStatusError):
    """HTTP 5xx server error returned by the API."""


_STATUS_ERRORS: dict[int, type[APIStatusError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: UnprocessableEntityError,
    429: RateLimitError,
}


def status_error(response: httpx.Response) -> APIStatusError:
    """Build the exception for an HTTP error response."""
    try:
        body = response.json()
    except ValueError:
        body = response.text

    message = body
    if isinstance(body, dict):
        error = body.get("error")
        message = error.get("message") if isinstance(error, dict) else None
        # The Codex backend reports most rejections as {"detail": "..."}.
        message = message or body.get("message") or body.get("detail")
    if not isinstance(message, str) or not message:
        message = f"Request failed with status code {response.status_code}"

    fallback = InternalServerError if response.status_code >= 500 else APIStatusError
    error_type = _STATUS_ERRORS.get(response.status_code, fallback)
    return error_type(message, response=response, body=body)


class AuthRequiredError(OAuthCodexError):
    """Authenticated call was attempted without valid credentials."""


class OAuthCallbackParseError(OAuthCodexError):
    """OAuth browser callback could not be parsed."""


class OAuthStateMismatchError(OAuthCodexError):
    """OAuth callback state does not match the initiated login request."""


class TokenExchangeError(OAuthCodexError):
    """OAuth authorization code exchange for tokens failed."""


class TokenRefreshError(OAuthCodexError):
    """Refreshing an existing OAuth token failed."""
