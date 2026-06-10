from __future__ import annotations

import json
import re
from typing import Any

from .field_state import FieldState, build_field_specs, masked_field_paths


def parse_function_candidates(text: str, schema: dict[str, Any], top_k: int = 3) -> list[str]:
    known = build_field_specs(schema).function_names()
    selected = []
    for line in text.splitlines():
        for name in known:
            if name in line and name not in selected:
                selected.append(name)
                break
        if len(selected) >= top_k:
            break
    return selected


def parse_argument_table(text: str, state: FieldState) -> tuple[dict[str, Any], dict[str, str]]:
    requested = set(masked_field_paths(state))
    specs = state.specs.arguments_for(state.function_name)
    requested_by_name = {path.removeprefix("arguments."): path for path in requested}
    parsed: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"\s*((?:arguments\.)?[A-Za-z0-9_.$-]+)\s*=\s*(.*?)\s*$", line)
        if not match:
            continue
        raw_path, raw_value = match.group(1), match.group(2)
        path = raw_path if raw_path.startswith("arguments.") else requested_by_name.get(raw_path, raw_path)
        if path not in requested:
            continue
        spec = specs.get(path)
        if spec is None:
            continue
        try:
            parsed[path] = coerce_field_value(raw_value, spec.json_type, spec.name)
        except ValueError as exc:
            errors[path] = str(exc)
    return parsed, errors


def coerce_field_value(raw_value: str, json_type: str, field_name: str = "") -> Any:
    value = raw_value.strip()
    if json_type == "string":
        if _looks_json_literal(value):
            try:
                decoded = json.loads(value)
            except json.JSONDecodeError:
                return _normalize_string_value(value, field_name)
            return _normalize_string_value(decoded if isinstance(decoded, str) else str(decoded), field_name)
        return _normalize_string_value(value, field_name)
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid {json_type} literal: {value}") from exc
    if json_type == "integer" and (not isinstance(decoded, int) or isinstance(decoded, bool)):
        raise ValueError(f"expected integer, got {type(decoded).__name__}")
    if json_type == "number" and (not isinstance(decoded, (int, float)) or isinstance(decoded, bool)):
        raise ValueError(f"expected number, got {type(decoded).__name__}")
    if json_type == "boolean" and not isinstance(decoded, bool):
        raise ValueError(f"expected boolean, got {type(decoded).__name__}")
    if json_type == "array" and not isinstance(decoded, list):
        raise ValueError(f"expected array, got {type(decoded).__name__}")
    if json_type == "object" and not isinstance(decoded, dict):
        raise ValueError(f"expected object, got {type(decoded).__name__}")
    return decoded


def _looks_json_literal(value: str) -> bool:
    return value.startswith(('"', "{", "[")) or value in {"true", "false", "null"} or bool(re.match(r"^-?\d", value))


def _normalize_string_value(value: str, field_name: str) -> str:
    normalized = value.strip().rstrip(";").strip()
    if len(normalized) >= 2 and normalized[0] == normalized[-1] == '"':
        normalized = normalized[1:-1]
    if field_name == "function":
        normalized = normalized.replace("^", "**")
    return normalized
