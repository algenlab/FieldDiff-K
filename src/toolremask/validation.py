from __future__ import annotations

import json
import re
from json import JSONDecodeError
from typing import Any

from .types import ErrorType, RepairSpan, ToolCall, ValidationReport


def validate_tool_call(
    text: str,
    schema: dict[str, Any],
    gold: dict[str, Any] | None = None,
    execution_error: str | None = None,
) -> ValidationReport:
    try:
        payload = json.loads(text)
    except JSONDecodeError as exc:
        pos = min(max(exc.pos, 0), len(text))
        return ValidationReport(
            success=False,
            error_type=ErrorType.JSON_SYNTAX,
            feedback=f"JSON syntax error at char {pos}: {exc.msg}",
            spans=[RepairSpan(pos, pos, "json_syntax")],
        )

    if not isinstance(payload, dict):
        return ValidationReport(False, ErrorType.JSON_SYNTAX, "Tool call must be a JSON object")

    name = payload.get("name")
    arguments = payload.get("arguments")
    if not isinstance(name, str):
        span = _find_key_span(text, "name") or RepairSpan(0, len(text), "function_name")
        return ValidationReport(False, ErrorType.FUNCTION_SELECTION, "Tool call name must be a string", spans=[span])
    if not isinstance(arguments, dict):
        span = _find_key_span(text, "arguments") or RepairSpan(0, len(text), "arguments")
        return ValidationReport(False, ErrorType.SCHEMA, "Tool call arguments must be an object", spans=[span])

    parsed = ToolCall(name=name, arguments=arguments)
    functions = _functions_by_name(schema)
    function = functions.get(name)
    if function is None:
        span = _find_string_value_span(text, "name") or RepairSpan(0, len(text), "function_name")
        return ValidationReport(
            success=False,
            error_type=ErrorType.FUNCTION_SELECTION,
            feedback=f"Unknown function `{name}`. Available functions: {sorted(functions)}",
            parsed_call=parsed,
            spans=[RepairSpan(span.start, span.end, "function_name")],
        )

    parameters = function.get("parameters", {})
    required = list(parameters.get("required", []))
    missing = [arg for arg in required if arg not in arguments]
    if missing:
        return ValidationReport(
            success=False,
            error_type=ErrorType.MISSING_REQUIRED_ARG,
            feedback=f"Missing required arguments: {', '.join(missing)}",
            parsed_call=parsed,
            missing_args=missing,
        )

    invalid = _invalid_arguments(arguments, parameters)
    if invalid:
        return ValidationReport(
            success=False,
            error_type=ErrorType.SCHEMA,
            feedback=f"Arguments failed schema validation: {', '.join(invalid)}",
            parsed_call=parsed,
            invalid_args=invalid,
        )

    if execution_error:
        return ValidationReport(
            success=False,
            error_type=ErrorType.EXECUTION,
            feedback=f"Execution error: {execution_error}",
            parsed_call=parsed,
        )

    if gold is not None:
        gold_name = gold.get("name")
        gold_args = gold.get("arguments", {})
        allowed_args = gold.get("_allowed_arguments", {})
        if name != gold_name:
            span = _find_string_value_span(text, "name") or RepairSpan(0, len(text), "function_name")
            return ValidationReport(
                success=False,
                error_type=ErrorType.FUNCTION_SELECTION,
                feedback=f"Predicted function `{name}` does not match gold `{gold_name}`",
                parsed_call=parsed,
                spans=[RepairSpan(span.start, span.end, "function_name")],
            )
        mismatched = [
            key
            for key, value in gold_args.items()
            if key not in arguments or not _gold_value_matches(arguments.get(key), value, allowed_args.get(key))
        ]
        extra = [
            key
            for key, value in arguments.items()
            if key not in gold_args and not _allowed_optional_value(value, allowed_args.get(key))
        ]
        all_mismatches = mismatched + extra
        if all_mismatches:
            return ValidationReport(
                success=False,
                error_type=ErrorType.SEMANTIC_MISMATCH,
                feedback=f"Arguments do not match gold call: {', '.join(all_mismatches)}",
                parsed_call=parsed,
                mismatched_args=all_mismatches,
                extra_args=extra,
            )

    return ValidationReport(True, ErrorType.NONE, "ok", parsed_call=parsed)


def _gold_value_matches(predicted: Any, gold_value: Any, allowed_values: Any) -> bool:
    if allowed_values is not None:
        return _allowed_optional_value(predicted, allowed_values)
    return predicted == gold_value


def _allowed_optional_value(predicted: Any, allowed_values: Any) -> bool:
    if allowed_values is None:
        return False
    if not isinstance(allowed_values, list):
        allowed_values = [allowed_values]
    return any(predicted == value for value in allowed_values if not _empty_allowed_value(value))


def _empty_allowed_value(value: Any) -> bool:
    return value is None or value == ""


def _functions_by_name(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    functions = schema.get("functions", schema.get("tools", []))
    normalized: dict[str, dict[str, Any]] = {}
    for function in functions:
        if "function" in function and isinstance(function["function"], dict):
            function = function["function"]
        name = function.get("name")
        if isinstance(name, str):
            normalized[name] = function
    return normalized


def _invalid_arguments(arguments: dict[str, Any], parameters: dict[str, Any]) -> list[str]:
    properties = parameters.get("properties", {})
    invalid: list[str] = []
    if parameters.get("additionalProperties") is False:
        invalid.extend([key for key in arguments if key not in properties])
    for key, value in arguments.items():
        spec = properties.get(key)
        if spec is None:
            continue
        expected = spec.get("type")
        if expected and not _matches_type(value, expected):
            invalid.append(key)
    return sorted(dict.fromkeys(invalid))


def _matches_type(value: Any, expected: str | list[str]) -> bool:
    if isinstance(expected, list):
        return any(_matches_type(value, item) for item in expected)
    type_map = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
        "object": dict,
        "array": list,
    }
    py_type = type_map.get(expected)
    if py_type is None:
        return True
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, py_type)


def _find_key_span(text: str, key: str) -> RepairSpan | None:
    match = re.search(rf'"{re.escape(key)}"\s*:', text)
    if not match:
        return None
    return RepairSpan(match.start(), match.end(), key)


def _find_string_value_span(text: str, key: str) -> RepairSpan | None:
    match = re.search(rf'"{re.escape(key)}"\s*:\s*"(?P<value>(?:\\.|[^"])*)"', text)
    if not match:
        return None
    return RepairSpan(match.start("value"), match.end("value"), key)
