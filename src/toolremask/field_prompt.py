from __future__ import annotations

import json
from typing import Any

from .field_state import FieldState, build_field_specs, masked_field_paths


def build_function_prompt(user_prompt: str, schema: dict[str, Any], state: FieldState, top_k: int = 3) -> str:
    specs = build_field_specs(schema)
    lines = [
        "User request:",
        user_prompt,
        "",
        "Available tools:",
    ]
    for index, function in enumerate(specs.functions, start=1):
        arg_summary = ", ".join(f"{spec.name}: {spec.json_type}" for spec in function.arguments.values())
        lines.append(f"{index}. {function.name}({arg_summary})")
    if state.initial_arguments:
        lines.extend(["", "Previous argument context:", json.dumps(state.initial_arguments, ensure_ascii=False, sort_keys=True)])
    if state.feedback:
        lines.extend(["", "Validator feedback:", state.feedback])
    lines.extend(
        [
            "",
            f"Select the top {top_k} tool names only.",
            "Output exactly one ranked list:",
        ]
    )
    for index in range(1, top_k + 1):
        lines.append(f"{index}. function = ...")
    return "\n".join(lines)


def build_argument_prompt(user_prompt: str, schema: dict[str, Any], state: FieldState) -> str:
    specs = state.specs.arguments_for(state.function_name)
    signature = ", ".join(f"{spec.name}: {spec.json_type}" for spec in specs.values())
    lines = [
        "User request:",
        user_prompt,
        "",
        "Selected tool:",
        f"{state.function_name}({signature})",
        "",
        "Current field state:",
    ]
    for path, spec in specs.items():
        field_value = state.fields.get(path)
        value = "[MASK]" if field_value is None or field_value.status == "masked" else json.dumps(field_value.value, ensure_ascii=False)
        lines.append(f"{path} = {value}")
    if state.feedback:
        lines.extend(["", "Validator feedback:", state.feedback])
    lines.extend(
        [
            "",
            "Fill only [MASK] fields.",
            "Use JSON literals for non-string values.",
            "Output exactly one field table:",
        ]
    )
    for path in masked_field_paths(state):
        lines.append(f"{path} = ...")
    return "\n".join(lines)
