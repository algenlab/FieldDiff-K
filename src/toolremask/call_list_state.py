from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any

from .call_list_validation import normalize_call_list_payload, serialize_call_list
from .field_state import FieldValue, SchemaFieldSpecs, build_field_specs


@dataclass
class CallListState:
    schema: dict[str, Any]
    specs: SchemaFieldSpecs
    call_names: list[str | None]
    fields: dict[str, FieldValue]
    round_index: int = 0
    feedback: str = ""
    history: list[dict[str, Any]] = field(default_factory=list)


def initialize_call_list_state(
    schema: dict[str, Any],
    initial_text: str | None,
    *,
    target_call_count: int | None = None,
    feedback: str = "",
) -> CallListState:
    specs = build_field_specs(schema)
    calls = _parse_initial_calls(initial_text)
    call_count = target_call_count if target_call_count is not None else max(len(calls), 1)
    call_count = max(call_count, len(calls), 1)
    call_names: list[str | None] = []
    fields: dict[str, FieldValue] = {}
    for index in range(call_count):
        call = calls[index] if index < len(calls) else {"name": None, "arguments": {}}
        name = call.get("name") if isinstance(call.get("name"), str) else None
        arguments = call.get("arguments", {}) if isinstance(call.get("arguments"), dict) else {}
        call_names.append(name)
        name_path = f"calls[{index}].name"
        fields[name_path] = FieldValue(
            path=name_path,
            value=name,
            status="frozen" if name else "masked",
            score=1.0 if name else 0.0,
            source="initial" if name else "controller",
        )
        for arg_path, spec in specs.arguments_for(name).items():
            path = f"calls[{index}].{arg_path}"
            has_value = spec.name in arguments
            fields[path] = FieldValue(
                path=path,
                value=arguments.get(spec.name),
                status="frozen" if has_value else "masked",
                score=1.0 if has_value else 0.0,
                source="initial" if has_value else "controller",
            )
    return CallListState(
        schema=schema,
        specs=specs,
        call_names=call_names,
        fields=fields,
        feedback=feedback,
    )


def serialize_call_list_state(state: CallListState) -> str:
    calls = []
    for index, name in enumerate(state.call_names):
        name_value = state.fields.get(f"calls[{index}].name")
        call_name = name_value.value if name_value is not None and isinstance(name_value.value, str) else name
        arguments: dict[str, Any] = {}
        for arg_path, spec in state.specs.arguments_for(call_name).items():
            path = f"calls[{index}].{arg_path}"
            value = state.fields.get(path)
            if value is not None and value.value is not None:
                arguments[spec.name] = value.value
        calls.append({"name": call_name or "", "arguments": arguments})
    return serialize_call_list(calls)


def masked_call_list_field_paths(state: CallListState) -> list[str]:
    return [path for path, value in state.fields.items() if value.status == "masked"]


def frozen_call_list_field_paths(state: CallListState) -> list[str]:
    return [path for path, value in state.fields.items() if value.status == "frozen"]


def state_call_list_dedup_key(state: CallListState) -> str:
    return json.dumps(json.loads(serialize_call_list_state(state)), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def argument_spec_for_path(state: CallListState, path: str):
    prefix, arg_name = _split_argument_path(path)
    if prefix is None:
        return None
    try:
        call_index = int(prefix)
    except ValueError:
        return None
    if call_index >= len(state.call_names):
        return None
    call_name = state.call_names[call_index]
    return state.specs.arguments_for(call_name).get(f"arguments.{arg_name}")


def _parse_initial_calls(initial_text: str | None) -> list[dict[str, Any]]:
    if not initial_text:
        return []
    try:
        payload = json.loads(initial_text)
    except json.JSONDecodeError:
        return []
    calls = normalize_call_list_payload(payload)
    return calls or []


def _split_argument_path(path: str) -> tuple[str | None, str | None]:
    marker = "].arguments."
    if not path.startswith("calls[") or marker not in path:
        return None, None
    call_index = path[len("calls[") : path.index("]")]
    return call_index, path.split(marker, 1)[1]

