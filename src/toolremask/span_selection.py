from __future__ import annotations

import json
import random
import re
from json import JSONDecodeError

from .types import ErrorType, RepairSpan, ValidationReport


def select_spans_to_remask(
    output: str,
    report: ValidationReport,
    policy: str,
    random_seed: int | None = None,
    random_span_count: int = 1,
    random_span_width: int = 8,
    trace: dict | None = None,
) -> list[RepairSpan]:
    if policy == "random":
        return _random_spans(output, random_seed, random_span_count, random_span_width)

    if policy == "confidence":
        return _trace_low_confidence_spans(trace) or _confidence_value_spans(output, random_span_count + 1)

    if report.error_type == ErrorType.JSON_SYNTAX:
        return report.spans or [RepairSpan(0, len(output), "json_syntax")]

    if report.error_type == ErrorType.FUNCTION_SELECTION:
        spans = report.spans or [_find_string_value_span(output, "name") or RepairSpan(0, 0, "function_name")]
        args_span = _find_arguments_object_span(output)
        if args_span is not None:
            spans = list(spans) + [args_span]
        return _dedupe(spans)

    if report.error_type == ErrorType.MISSING_REQUIRED_ARG:
        insertion = _find_arguments_insertion_point(output)
        return [RepairSpan(insertion, insertion, f"insert_arg:{arg}") for arg in report.missing_args]

    if report.error_type == ErrorType.SCHEMA:
        return _argument_value_spans(output, report.invalid_args) or report.spans

    if report.error_type == ErrorType.EXECUTION and policy == "execution":
        span = _find_value_mentioned_in_feedback(output, report.feedback)
        if span is not None:
            return [span]
        if report.parsed_call:
            return _argument_value_spans(output, list(report.parsed_call.arguments))
        return report.spans

    if report.error_type == ErrorType.SEMANTIC_MISMATCH:
        return _argument_value_spans(output, report.mismatched_args) or report.spans

    return report.spans


def select_spans_to_remask_v2(
    output: str,
    report: ValidationReport,
    policy: str,
    random_seed: int | None = None,
    random_span_count: int = 1,
    random_span_width: int = 8,
    trace: dict | None = None,
    schema: dict | None = None,
) -> list[RepairSpan]:
    if policy in {"random", "confidence"}:
        return select_spans_to_remask(output, report, policy, random_seed, random_span_count, random_span_width, trace)

    if report.error_type == ErrorType.JSON_SYNTAX:
        return report.spans or [RepairSpan(0, len(output), "json_syntax")]

    if report.error_type == ErrorType.FUNCTION_SELECTION:
        return report.spans or [_find_string_value_span(output, "name") or RepairSpan(0, 0, "function_name")]

    if report.error_type == ErrorType.MISSING_REQUIRED_ARG:
        insertion = _find_arguments_insertion_point(output)
        function_name = report.parsed_call.name if report.parsed_call else _parsed_name(output)
        return [
            RepairSpan(insertion, insertion, f"insert_arg:{arg}:{_argument_type(schema, function_name, arg)}")
            for arg in report.missing_args
        ]

    if report.error_type == ErrorType.SCHEMA:
        parsed_name = report.parsed_call.name if report.parsed_call else _parsed_name(output)
        spans = []
        for arg in report.invalid_args:
            if schema is not None and parsed_name is not None and not _schema_has_argument(schema, parsed_name, arg):
                pair_span = _find_json_pair_span(output, arg)
                if pair_span is not None:
                    spans.append(RepairSpan(pair_span.start, pair_span.end, f"delete_arg:{arg}"))
                    continue
            value_span = _find_json_value_span(output, arg)
            if value_span is not None:
                spans.append(value_span)
        return _dedupe(spans) or report.spans

    if report.error_type == ErrorType.EXECUTION and policy == "execution":
        span = _find_value_mentioned_in_feedback(output, report.feedback)
        if span is not None:
            return [span]

    if report.error_type == ErrorType.SEMANTIC_MISMATCH:
        spans = []
        for arg in report.extra_args:
            pair_span = _find_json_pair_span(output, arg)
            if pair_span is not None:
                spans.append(RepairSpan(pair_span.start, pair_span.end, f"delete_arg:{arg}"))
        for arg in report.mismatched_args:
            if arg in set(report.extra_args):
                continue
            value_span = _find_json_value_span(output, arg)
            if value_span is not None:
                spans.append(value_span)
        return _dedupe(spans) or report.spans

    return report.spans


def select_oracle_spans(output: str, gold: dict) -> list[RepairSpan]:
    try:
        payload = json.loads(output)
    except JSONDecodeError:
        return [RepairSpan(0, len(output), "oracle_json")]
    if not isinstance(payload, dict):
        return [RepairSpan(0, len(output), "oracle_json")]
    gold_name = gold.get("name")
    gold_args = gold.get("arguments", {}) if isinstance(gold, dict) else {}
    predicted_name = payload.get("name")
    predicted_args = payload.get("arguments", {})
    if predicted_name != gold_name:
        spans = [_find_string_value_span(output, "name") or RepairSpan(0, 0, "function_name")]
        args_span = _find_arguments_object_span(output)
        if args_span is not None:
            spans.append(args_span)
        return _dedupe([RepairSpan(span.start, span.end, "function_name" if index == 0 else span.label) for index, span in enumerate(spans)])
    if not isinstance(predicted_args, dict):
        return [RepairSpan(0, len(output), "oracle_arguments")]
    spans = []
    for key, gold_value in gold_args.items():
        if key not in predicted_args:
            insertion = _find_arguments_insertion_point(output)
            spans.append(RepairSpan(insertion, insertion, f"insert_arg:{key}"))
        elif predicted_args.get(key) != gold_value:
            span = _find_json_value_span(output, key)
            if span is not None:
                spans.append(RepairSpan(span.start, span.end, f"oracle_arg:{key}"))
    for key in predicted_args:
        if key not in gold_args:
            span = _find_json_value_span(output, key)
            if span is not None:
                spans.append(RepairSpan(span.start, span.end, f"oracle_extra:{key}"))
    return _dedupe(spans)


def select_oracle_spans_v2(output: str, gold: dict) -> list[RepairSpan]:
    try:
        payload = json.loads(output)
    except JSONDecodeError:
        return [RepairSpan(0, len(output), "oracle_json")]
    if not isinstance(payload, dict):
        return [RepairSpan(0, len(output), "oracle_json")]
    gold_name = gold.get("name")
    gold_args = gold.get("arguments", {}) if isinstance(gold, dict) else {}
    predicted_name = payload.get("name")
    predicted_args = payload.get("arguments", {})
    if predicted_name != gold_name:
        return [_find_string_value_span(output, "name") or RepairSpan(0, 0, "function_name")]
    if not isinstance(predicted_args, dict):
        return [RepairSpan(0, len(output), "oracle_arguments")]

    spans = []
    for key, gold_value in gold_args.items():
        if key not in predicted_args:
            insertion = _find_arguments_insertion_point(output)
            spans.append(RepairSpan(insertion, insertion, f"insert_arg:{key}"))
        elif predicted_args.get(key) != gold_value:
            span = _find_json_value_span(output, key)
            if span is not None:
                spans.append(RepairSpan(span.start, span.end, f"oracle_arg:{key}"))
    for key in predicted_args:
        if key not in gold_args:
            span = _find_json_pair_span(output, key)
            if span is not None:
                spans.append(RepairSpan(span.start, span.end, f"delete_arg:{key}"))
    return _dedupe(spans)


def _random_spans(output: str, seed: int | None, count: int, width: int) -> list[RepairSpan]:
    if not output:
        return [RepairSpan(0, 0, "random")]
    rng = random.Random(seed)
    max_start = max(len(output) - 1, 0)
    spans = []
    for index in range(count):
        start = rng.randint(0, max_start)
        end = min(len(output), start + max(width, 1))
        spans.append(RepairSpan(start, end, f"random:{index}"))
    return spans


def _trace_low_confidence_spans(trace: dict | None) -> list[RepairSpan]:
    raw_spans = (trace or {}).get("low_confidence_spans") or []
    spans = []
    for item in raw_spans:
        try:
            spans.append(RepairSpan(int(item["start"]), int(item["end"]), str(item.get("label", "low_confidence"))))
        except (KeyError, TypeError, ValueError):
            continue
    return spans


def _confidence_value_spans(output: str, count: int) -> list[RepairSpan]:
    spans = []
    name_span = _find_string_value_span(output, "name")
    if name_span is not None:
        spans.append(RepairSpan(name_span.start, name_span.end, "confidence:name"))
    try:
        payload = json.loads(output)
    except JSONDecodeError:
        payload = {}
    arguments = payload.get("arguments", {}) if isinstance(payload, dict) else {}
    if isinstance(arguments, dict):
        for key in arguments:
            span = _find_json_value_span(output, key)
            if span is not None:
                spans.append(RepairSpan(span.start, span.end, f"confidence:{key}"))
    if spans:
        return _dedupe(spans[: max(count, 1)])
    return [RepairSpan(0, min(len(output), 8), "confidence:fallback")] if output else [RepairSpan(0, 0, "confidence:fallback")]


def _argument_value_spans(output: str, names: list[str]) -> list[RepairSpan]:
    spans = []
    for name in names:
        span = _find_json_value_span(output, name)
        if span is not None:
            spans.append(RepairSpan(span.start, span.end, f"arg:{name}"))
    return _dedupe(spans)


def _find_json_value_span(output: str, key: str) -> RepairSpan | None:
    match = re.search(rf'"{re.escape(key)}"\s*:', output)
    if not match:
        return None
    decoder = json.JSONDecoder()
    start = match.end()
    while start < len(output) and output[start].isspace():
        start += 1
    try:
        _, relative_end = decoder.raw_decode(output[start:])
    except JSONDecodeError:
        end = start
        while end < len(output) and output[end] not in ",}":
            end += 1
        return RepairSpan(start, end, f"arg:{key}")

    raw_end = start + relative_end
    if output[start:raw_end].startswith('"') and output[raw_end - 1 : raw_end] == '"':
        return RepairSpan(start + 1, raw_end - 1, f"arg:{key}")
    return RepairSpan(start, raw_end, f"arg:{key}")


def _find_string_value_span(output: str, key: str) -> RepairSpan | None:
    span = _find_json_value_span(output, key)
    if span is None:
        return None
    return RepairSpan(span.start, span.end, "function_name")


def _find_arguments_object_span(output: str) -> RepairSpan | None:
    match = re.search(r'"arguments"\s*:', output)
    if not match:
        return None
    start = output.find("{", match.end())
    if start < 0:
        return None
    end = _matching_brace(output, start)
    if end is None:
        return None
    return RepairSpan(start, end + 1, "arguments")


def _find_arguments_insertion_point(output: str) -> int:
    span = _find_arguments_object_span(output)
    if span is None:
        return len(output)
    return max(span.end - 1, span.start)


def _find_json_pair_span(output: str, key: str) -> RepairSpan | None:
    key_match = re.search(rf'"{re.escape(key)}"\s*:', output)
    if not key_match:
        return None
    value_span = _find_json_value_span(output, key)
    if value_span is None:
        return None
    start = key_match.start()
    end = value_span.end
    if end < len(output) and output[end] == ",":
        end += 1
    elif start > 0:
        cursor = start - 1
        while cursor >= 0 and output[cursor].isspace():
            cursor -= 1
        if cursor >= 0 and output[cursor] == ",":
            start = cursor
    return RepairSpan(start, end, f"pair:{key}")


def _parsed_name(output: str) -> str | None:
    try:
        payload = json.loads(output)
    except JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    name = payload.get("name")
    return name if isinstance(name, str) else None


def _argument_type(schema: dict | None, function_name: str | None, arg: str) -> str:
    if schema is None or function_name is None:
        return "string"
    function = _schema_function(schema, function_name)
    properties = ((function or {}).get("parameters") or {}).get("properties", {})
    spec = properties.get(arg, {})
    expected = spec.get("type", "string") if isinstance(spec, dict) else "string"
    if isinstance(expected, list):
        expected = expected[0] if expected else "string"
    return str(expected)


def _schema_has_argument(schema: dict, function_name: str, arg: str) -> bool:
    function = _schema_function(schema, function_name)
    properties = ((function or {}).get("parameters") or {}).get("properties", {})
    return arg in properties


def _schema_function(schema: dict, function_name: str) -> dict | None:
    for function in schema.get("functions", schema.get("tools", [])):
        if "function" in function and isinstance(function["function"], dict):
            function = function["function"]
        if function.get("name") == function_name:
            return function
    return None


def _matching_brace(text: str, start: int) -> int | None:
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
                return index
    return None


def _find_value_mentioned_in_feedback(output: str, feedback: str) -> RepairSpan | None:
    try:
        payload = json.loads(output)
    except JSONDecodeError:
        payload = {}
    arguments = payload.get("arguments", {}) if isinstance(payload, dict) else {}
    if isinstance(arguments, dict):
        for key, value in arguments.items():
            if isinstance(value, str) and value and value in feedback:
                span = _find_json_value_span(output, key)
                if span is not None:
                    return RepairSpan(span.start, span.end, "execution_value")

    candidates = re.finditer(r'"(?P<value>(?:\\.|[^"])*)"', output)
    for match in candidates:
        value = match.group("value")
        if value and value in feedback:
            return RepairSpan(match.start("value"), match.end("value"), "execution_value")
    for token in sorted(set(re.findall(r"[\w./:-]{3,}", feedback)), key=len, reverse=True):
        start = output.find(token)
        if start >= 0:
            return RepairSpan(start, start + len(token), "execution_value")
    return None


def _dedupe(spans: list[RepairSpan]) -> list[RepairSpan]:
    seen = set()
    deduped = []
    for span in spans:
        key = (span.start, span.end, span.label)
        if key not in seen:
            seen.add(key)
            deduped.append(span)
    return deduped
