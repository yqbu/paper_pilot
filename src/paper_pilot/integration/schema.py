from __future__ import annotations

import json
from importlib.resources import files
from typing import Any, Literal

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

SchemaName = Literal["manifest", "daily", "weekly"]


def load_schema(name: SchemaName) -> dict[str, Any]:
    resource = files("paper_pilot.integration").joinpath("schemas", "v1", f"{name}.schema.json")
    return json.loads(resource.read_text(encoding="utf-8"))


def validate_payload(name: SchemaName, payload: dict[str, Any]) -> None:
    schema = load_schema(name)
    daily_schema = load_schema("daily")
    registry = Registry().with_resource(
        daily_schema["$id"],
        Resource.from_contents(daily_schema),
    )
    Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
        registry=registry,
    ).validate(payload)
