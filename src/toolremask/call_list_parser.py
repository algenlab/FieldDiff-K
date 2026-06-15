from __future__ import annotations

import json
import re
from typing import Any

from .call_list_state import CallListState, argument_spec_for_path, masked_call_list_field_paths
from .call_list_validation import normalize_call_list_payload
from .field_parser import coerce_decoded_field_value, coerce_field_value
from .text_repair import extract_last_json_object


def parse_call_list_field_table(text: str, state: CallListState) -> tuple[dict[str, Any], dict[str, str], dict[str, Any]]:
    requested = set(masked_call_list_field_paths(state))
    parsed: dict[str, Any] = {}
    errors: dict[str, str] = {}
    matched_requested_line = False
    for line in text.splitlines():
        match = re.match(r"\s*(calls\[\d+\]\.(?:name|arguments\.[A-Za-z0-9_.$-]+))\s*=\s*(.*?)\s*$", line)
        if not match:
            continue
        path, raw_value = match.group(1), match.group(2)
        if path not in requested:
            continue
        matched_requested_line = True
        try:
            parsed[path] = _coerce_path_value(raw_value, path, state)
        except ValueError as exc:
            errors[path] = str(exc)
    if parsed or errors or matched_requested_line:
        return parsed, errors, {"parse_mode": "field_table"}

    fenced = _extract_fenced_json(text)
    if fenced is not None:
        parsed, errors = _parse_json_call_list_fields(fenced, state, requested)
        if parsed or errors:
            return parsed, errors, {"parse_mode": "fenced_json"}

    json_object = extract_last_json_object(text)
    if json_object is not None:
        parsed, errors = _parse_json_call_list_fields(json_object, state, requested)
        if parsed or errors:
            return parsed, errors, {"parse_mode": "full_json_fallback"}

    return {}, {}, {"parse_mode": "failed"}


def _coerce_path_value(raw_value: str, path: str, state: CallListState) -> Any:
    if path.endswith(".name"):
        return raw_value.strip().strip('"').strip()
    spec = argument_spec_for_path(state, path)
    if spec is None:
        raise ValueError(f"unknown call-list field: {path}")
    return coerce_field_value(raw_value, spec.json_type, spec.name)


def _parse_json_call_list_fields(
    text: str,
    state: CallListState,
    requested: set[str],
) -> tuple[dict[str, Any], dict[str, str]]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return {}, {"__json__": f"invalid JSON fallback: {exc.msg}"}
    calls = normalize_call_list_payload(payload)
    if calls is None:
        return {}, {"calls": "fallback payload has no calls list"}
    parsed: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for path in sorted(requested):
        match = re.match(r"calls\[(\d+)\]\.(name|arguments\.([A-Za-z0-9_.$-]+))$", path)
        if not match:
            continue
        call_index = int(match.group(1))
        if call_index >= len(calls):
            continue
        call = calls[call_index]
        if match.group(2) == "name":
            parsed[path] = call["name"]
            continue
        arg_name = match.group(3)
        arguments = call.get("arguments", {})
        if arg_name not in arguments:
            continue
        spec = argument_spec_for_path(state, path)
        if spec is None:
            continue
        try:
            parsed[path] = coerce_decoded_field_value(arguments[arg_name], spec.json_type, spec.name)
        except ValueError as exc:
            errors[path] = str(exc)
    return parsed, errors


def _extract_fenced_json(text: str) -> str | None:
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1) if match else None

