from __future__ import annotations

import json
import re
from typing import Any

from .field_state import FieldState, build_field_specs, masked_field_paths
from .text_repair import extract_last_json_object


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
    parsed, errors, _ = parse_argument_table_with_metadata(text, state)
    return parsed, errors


def parse_argument_table_with_metadata(text: str, state: FieldState) -> tuple[dict[str, Any], dict[str, str], dict[str, Any]]:
    requested = set(masked_field_paths(state))
    specs = state.specs.arguments_for(state.function_name)
    requested_by_name = {path.removeprefix("arguments."): path for path in requested}
    parsed: dict[str, Any] = {}
    errors: dict[str, str] = {}
    matched_requested_line = False
    for line in text.splitlines():
        match = re.match(r"\s*((?:arguments\.)?[A-Za-z0-9_.$-]+)\s*=\s*(.*?)\s*$", line)
        if not match:
            continue
        raw_path, raw_value = match.group(1), match.group(2)
        path = raw_path if raw_path.startswith("arguments.") else requested_by_name.get(raw_path, raw_path)
        if path not in requested:
            continue
        matched_requested_line = True
        spec = specs.get(path)
        if spec is None:
            continue
        try:
            parsed[path] = coerce_field_value(raw_value, spec.json_type, spec.name)
        except ValueError as exc:
            errors[path] = str(exc)
    if parsed or errors or matched_requested_line:
        return parsed, errors, {"parse_mode": "field_table"}

    fenced = _extract_fenced_json(text)
    if fenced is not None:
        parsed, errors = _parse_json_tool_call_fields(fenced, state, requested)
        if parsed or errors:
            return parsed, errors, {"parse_mode": "fenced_json"}

    json_object = extract_last_json_object(text)
    if json_object is not None:
        parsed, errors = _parse_json_tool_call_fields(json_object, state, requested)
        if parsed or errors:
            return parsed, errors, {"parse_mode": "full_json_fallback"}

    return {}, {}, {"parse_mode": "failed"}


JsonType = str | list[str]


def coerce_field_value(raw_value: str, json_type: JsonType, field_name: str = "") -> Any:
    if isinstance(json_type, list):
        return _coerce_union_field_value(raw_value, json_type, field_name)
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
    return coerce_decoded_field_value(decoded, json_type, field_name)


def coerce_decoded_field_value(decoded: Any, json_type: JsonType, field_name: str = "") -> Any:
    if isinstance(json_type, list):
        errors = []
        for candidate_type in _ordered_union_types(decoded, json_type):
            try:
                return coerce_decoded_field_value(decoded, candidate_type, field_name)
            except ValueError as exc:
                errors.append(str(exc))
        raise ValueError(f"expected one of {json_type}, got {type(decoded).__name__}: {'; '.join(errors)}")
    if json_type == "string":
        return _normalize_string_value(decoded if isinstance(decoded, str) else str(decoded), field_name)
    if json_type == "integer" and isinstance(decoded, str):
        normalized = decoded.strip()
        if re.fullmatch(r"-?\d+", normalized):
            decoded = int(normalized)
    if json_type == "number" and isinstance(decoded, str):
        normalized = decoded.strip()
        try:
            decoded = float(normalized) if any(char in normalized for char in ".eE") else int(normalized)
        except ValueError:
            pass
    if json_type == "boolean" and isinstance(decoded, str):
        normalized = decoded.strip().lower()
        if normalized == "true":
            decoded = True
        elif normalized == "false":
            decoded = False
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


def _coerce_union_field_value(raw_value: str, json_type: list[str], field_name: str) -> Any:
    value = raw_value.strip()
    if not _looks_json_literal(value) and "string" in json_type:
        return _normalize_string_value(value, field_name)
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError as exc:
        if "string" in json_type:
            return _normalize_string_value(value, field_name)
        raise ValueError(f"invalid {json_type} literal: {value}") from exc
    return coerce_decoded_field_value(decoded, json_type, field_name)


def _ordered_union_types(decoded: Any, json_type: list[str]) -> list[str]:
    preferred = []
    if isinstance(decoded, dict):
        preferred.append("object")
    elif isinstance(decoded, list):
        preferred.append("array")
    elif isinstance(decoded, bool):
        preferred.append("boolean")
    elif isinstance(decoded, int):
        preferred.extend(["integer", "number"])
    elif isinstance(decoded, float):
        preferred.append("number")
    elif isinstance(decoded, str):
        preferred.append("string")
    ordered = [item for item in preferred if item in json_type]
    ordered.extend(item for item in json_type if item not in ordered)
    return ordered


def _extract_fenced_json(text: str) -> str | None:
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if not match:
        return None
    return match.group(1)


def _parse_json_tool_call_fields(text: str, state: FieldState, requested: set[str]) -> tuple[dict[str, Any], dict[str, str]]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return {}, {"__json__": f"invalid JSON fallback: {exc.msg}"}
    if not isinstance(payload, dict):
        return {}, {"__json__": "fallback payload is not an object"}
    arguments = payload.get("arguments")
    if not isinstance(arguments, dict):
        return {}, {"arguments": "fallback payload has no arguments object"}
    specs = state.specs.arguments_for(state.function_name)
    parsed: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for path in sorted(requested):
        spec = specs.get(path)
        if spec is None or spec.name not in arguments:
            continue
        try:
            parsed[path] = coerce_decoded_field_value(arguments[spec.name], spec.json_type, spec.name)
        except ValueError as exc:
            errors[path] = str(exc)
    return parsed, errors


def _looks_json_literal(value: str) -> bool:
    return value.startswith(('"', "{", "[")) or value in {"true", "false", "null"} or bool(re.match(r"^-?\d", value))


def _normalize_string_value(value: str, field_name: str) -> str:
    normalized = value.strip().rstrip(";").strip()
    if len(normalized) >= 2 and normalized[0] == normalized[-1] == '"':
        normalized = normalized[1:-1]
    if field_name == "function":
        normalized = normalized.replace("^", "**")
    return normalized
