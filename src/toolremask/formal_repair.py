from __future__ import annotations

import json
import re


def repair_json_tool_call(text: str) -> str:
    candidate = _extract_balanced_json_object(_strip_tool_call_tags(text))
    if candidate is None:
        return text.strip()
    repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
    try:
        payload = json.loads(repaired)
    except json.JSONDecodeError:
        return text.strip()
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _strip_tool_call_tags(text: str) -> str:
    match = re.search(r"<tool_call>\s*(.*?)\s*</tool_call>", text, flags=re.DOTALL)
    return match.group(1) if match else text


def _extract_balanced_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None
