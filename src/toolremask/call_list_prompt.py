from __future__ import annotations

import json
import re

from .call_list_state import CallListState, frozen_call_list_field_paths, masked_call_list_field_paths, serialize_call_list_state


def build_call_list_generation_prompt(
    user_prompt: str,
    schema: dict,
    *,
    feedback: str | None = None,
    previous: str | None = None,
) -> str:
    lines = [
        "Return exactly one JSON object for the tool calls.",
        'The object must have this form: {"calls":[{"name":"...","arguments":{...}}]}.',
        "Use one item in `calls` for each requested tool call. Do not include prose, markdown, or code fences.",
        "",
        "Tool schema:",
        json.dumps(schema, ensure_ascii=False, sort_keys=True),
        "",
        "User request:",
        user_prompt,
    ]
    if _uses_positional_aliases(schema):
        lines.extend(
            [
                "",
                "Positional argument constraint:",
                "- If a function schema contains fields named `arg0`, `arg1`, `arg2`, use those `argN` keys exactly in `arguments`.",
                "- Do not use the original parameter name for a value when an `argN` positional alias exists for it.",
            ]
        )
    if _supports_ref_call(schema):
        lines.extend(
            [
                "",
                'For nested tool dependencies, represent an argument that uses an earlier call result as {"ref_call": <zero-based call index>}.',
                'Example: if calls[1] consumes calls[0], use {"ref_call": 0} as that argument value.',
                'Do not write nested references as strings such as "ref_call:0".',
            ]
        )
    if previous is not None:
        lines.extend(["", "Previous invalid call-list output:", previous])
    if feedback is not None:
        lines.extend(["", "Validator feedback:", feedback])
    return "\n".join(lines)


def build_call_list_argument_prompt(user_prompt: str, schema: dict, state: CallListState) -> str:
    lines = [
        "Repair the masked fields in this multi-call tool-call state.",
        "Return only field assignments, one per line, using paths such as `calls[0].arguments.x = value`.",
        "",
        "User request:",
        user_prompt,
        "",
        "Available tools:",
        json.dumps(schema.get("functions", schema.get("tools", [])), ensure_ascii=False, sort_keys=True),
        "",
        "Current call-list JSON:",
        serialize_call_list_state(state),
    ]
    if _uses_positional_aliases(schema):
        lines.extend(
            [
                "",
                "Positional argument constraint:",
                "- If a function schema contains fields named `arg0`, `arg1`, `arg2`, use those `argN` keys exactly in field assignments.",
                "- Do not use the original parameter name for a value when an `argN` positional alias exists for it.",
            ]
        )
    if _supports_ref_call(schema):
        lines.extend(
            [
                "",
                'Nested dependency values must be JSON objects such as {"ref_call": 0}.',
                'Do not write nested references as strings such as "ref_call:0".',
            ]
        )
    lines.extend(["", "Frozen fields:"])
    for path in frozen_call_list_field_paths(state):
        lines.append(f"{path} = {state.fields[path].value}")
    lines.append("")
    lines.append("Masked fields:")
    for path in masked_call_list_field_paths(state):
        lines.append(f"{path} = [MASK]")
    return "\n".join(lines)


def _supports_ref_call(schema: dict) -> bool:
    metadata = schema.get("metadata", {})
    return isinstance(metadata, dict) and bool(metadata.get("supports_ref_call"))


def _uses_positional_aliases(schema: dict) -> bool:
    functions = schema.get("functions", schema.get("tools", []))
    for function in functions:
        if isinstance(function, dict) and isinstance(function.get("function"), dict):
            function = function["function"]
        if not isinstance(function, dict):
            continue
        parameters = function.get("parameters", {})
        if not isinstance(parameters, dict):
            continue
        properties = parameters.get("properties", {})
        if isinstance(properties, dict) and any(re.fullmatch(r"arg\d+", str(key)) for key in properties):
            return True
    return False
