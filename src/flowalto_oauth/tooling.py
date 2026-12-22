"""JSON schemas for structured output and for functions used as tools."""

from __future__ import annotations

import copy
import inspect
import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, TypeAdapter, validate_call


def is_pydantic_model(value: Any) -> bool:
    return isinstance(value, type) and issubclass(value, BaseModel)


def require_pydantic_model(response_format: Any) -> None:
    if not is_pydantic_model(response_format):
        raise TypeError("response_format must be a Pydantic model type")


def _resolve_ref(root: dict[str, Any], ref: str) -> dict[str, Any]:
    target: Any = root
    for part in ref.removeprefix("#/").split("/"):
        target = target[part.replace("~1", "/").replace("~0", "~")]
    return copy.deepcopy(target)


def _make_strict(schema: dict[str, Any], root: dict[str, Any]) -> dict[str, Any]:
    """Rewrite a schema in place to the subset that strict mode accepts.

    Every property must be required, objects must be closed, and a ``$ref``
    cannot have sibling keys.
    """
    for key in ("$defs", "properties"):
        for name, child in schema.get(key, {}).items():
            schema[key][name] = _make_strict(child, root)
    if "properties" in schema:
        schema["required"] = list(schema["properties"])
    if schema.get("type") == "object":
        schema.setdefault("additionalProperties", False)
    if isinstance(schema.get("items"), dict):
        schema["items"] = _make_strict(schema["items"], root)
    for key in ("anyOf", "allOf"):
        if key in schema:
            schema[key] = [_make_strict(child, root) for child in schema[key]]
    if len(schema.get("allOf", ())) == 1:
        schema.update(schema.pop("allOf")[0])
    if schema.get("default", ...) is None:
        del schema["default"]
    if "$ref" in schema and len(schema) > 1:
        resolved = _resolve_ref(root, schema.pop("$ref"))
        return _make_strict({**resolved, **schema}, root)
    return schema


def strict_response_format(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema = _make_strict(schema, schema)
    if schema.get("type") != "object":
        raise ValueError("The structured output model must be a JSON object")
    return {
        "type": "json_schema",
        "name": model.__name__,
        "schema": schema,
        "strict": True,
    }


def to_responses_tool(tool: Any) -> dict[str, Any]:
    """Describe a function, or complete a function tool dict, for the backend."""
    if callable(tool):
        doc = inspect.getdoc(tool)
        tool = {
            "type": "function",
            "name": tool.__name__,
            "parameters": TypeAdapter(tool).json_schema(),
            **({"description": doc.splitlines()[0]} if doc else {}),
        }
    if not isinstance(tool, dict):
        raise TypeError("A tool must be a function or a dict")
    if tool.get("type", "function") != "function":
        return tool  # built-in tools such as {"type": "web_search"}
    if "name" not in tool:
        raise ValueError("A function tool needs a name")
    return {
        "type": "function",
        "description": f"Tool `{tool['name']}`",
        "parameters": {"type": "object", "properties": {}},
        **tool,
    }


def call_tool(functions: dict[str, Callable[..., Any]], name: str, arguments: str) -> Any:
    """Call a tool with the model's arguments, converted to the annotated types."""
    function = functions.get(name)
    if function is None:
        raise ValueError(f"No callable tool provided for '{name}'")
    parsed = json.loads(arguments)
    if not isinstance(parsed, dict):
        raise ValueError(f"Arguments for tool '{name}' are not a JSON object: {arguments}")
    return validate_call(function)(**parsed)
