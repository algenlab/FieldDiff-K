from __future__ import annotations

import json

from .types import RepairSpan


def extract_first_json_object(text: str) -> str | None:
    objects = _extract_json_objects(text)
    return objects[0] if objects else None


def extract_last_json_object(text: str) -> str | None:
    objects = _extract_json_objects(text)
    return objects[-1] if objects else None


def extract_partial_tool_call(text: str) -> str | None:
    marker = "Partial tool call:"
    if marker not in text:
        return extract_last_json_object(text)
    partial_region = text.rsplit(marker, 1)[1]
    return extract_first_json_object(partial_region) or partial_region.strip()


def _extract_json_objects(text: str) -> list[str]:
    decoder = json.JSONDecoder()
    spans: list[tuple[int, int]] = []
    for index, char in enumerate(text):
        if char != "{":
            continue
        if any(start < index < end for start, end in spans):
            continue
        try:
            _, end = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        spans.append((index, index + end))
    return [text[start:end] for start, end in spans]


def apply_text_remask(
    output: str,
    spans: list[RepairSpan],
    mask_token: str,
    default_insert_masks: int = 8,
) -> str:
    if not spans:
        return output
    parts = []
    cursor = 0
    for span in sorted(spans, key=lambda item: (item.start, item.end)):
        if span.start < cursor:
            continue
        parts.append(output[cursor : span.start])
        if span.label.startswith("delete_arg:"):
            cursor = span.end
            if cursor < len(output) and output[cursor] == ",":
                cursor += 1
            continue
        if span.start == span.end and span.label.startswith("insert_arg:"):
            _, arg, *type_hint = span.label.split(":")
            prefix = "" if _previous_non_space(output, span.start) in {"{", ","} else ","
            parts.append(prefix + _masked_argument(arg, type_hint[0] if type_hint else "string", mask_token, default_insert_masks))
        else:
            original = output[span.start : span.end]
            mask_count = max(2, min(16, len(original) or 1))
            parts.append(mask_token * mask_count)
        cursor = span.end
    parts.append(output[cursor:])
    return "".join(parts)


def _previous_non_space(text: str, index: int) -> str:
    cursor = index - 1
    while cursor >= 0 and text[cursor].isspace():
        cursor -= 1
    return text[cursor] if cursor >= 0 else ""


def _masked_argument(arg: str, type_hint: str, mask_token: str, mask_count: int) -> str:
    masks = mask_token * mask_count
    if type_hint in {"integer", "number", "boolean"}:
        return f'"{arg}":{masks}'
    if type_hint == "array":
        return f'"{arg}":[{masks}]'
    if type_hint == "object":
        return f'"{arg}":{{{masks}}}'
    return f'"{arg}":"{masks}"'
