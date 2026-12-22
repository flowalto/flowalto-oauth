from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..types import Model, ModelList

if TYPE_CHECKING:
    from .._client import AsyncClient, Client

# The backend leaves out models that need a newer Codex client than this. Ask as
# a client newer than any release, to be told about every model.
_PARAMS = {"client_version": "999999.0.0"}


def _model_list(data: dict[str, Any]) -> ModelList:
    return ModelList(data=[Model(id=model["slug"], **model) for model in data["models"]])


class Models:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self) -> ModelList:
        """List the models this account can use."""
        return _model_list(self._client.request("GET", "/models", params=_PARAMS).json())


class AsyncModels:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def list(self) -> ModelList:
        """List the models this account can use."""
        response = await self._client.request("GET", "/models", params=_PARAMS)
        return _model_list(response.json())
