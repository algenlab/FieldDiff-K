from __future__ import annotations

import json
from json import JSONDecodeError
from typing import Any

from .call_list_metrics import align_call_lists
from .call_list_types import CallListValidationReport
from .types import ErrorType


def validate_call_list(
    text: str,
    schema: dict[str, Any],
    gold: dict[str, Any] | list[dict[str, Any]] | None = None,
) -> CallListValidationReport:
    try:
        payload = json.loads(text)
    except JSONDecodeError as exc:
        return CallListValidationReport(
            success=False,
            error_type=ErrorType.JSON_SYNTAX,
            feedback=f"JSON syntax error at char {exc.pos}: {exc.msg}",
            parse_success=False,
        )
    parsed_calls = normalize_call_list_payload(payload)
    if parsed_calls is None:
        return CallListValidationReport(
            success=False,
            error_type=ErrorType.JSON_SYNTAX,
            feedback="Call-list output must be a JSON object with `calls` or a single tool-call object.",
            parse_success=False,
        )

    schema_report = _validate_schema(parsed_calls, schema)
    if schema_report is not None:
        schema_report.parsed_calls = parsed_calls
        return schema_report

    gold_calls = normalize_gold_calls(gold)
    if gold_calls is None:
        return CallListValidationReport(True, ErrorType.NONE, "ok", parsed_calls=parsed_calls)

    alignment = align_call_lists(parsed_calls, gold_calls)
    if len(parsed_calls) != len(gold_calls):
        return CallListValidationReport(
            success=False,
            error_type=ErrorType.SEMANTIC_MISMATCH,
            feedback=f"Predicted call count {len(parsed_calls)} does not match gold call count {len(gold_calls)}",
            parsed_calls=parsed_calls,
            call_count_correct=False,
            alignment=alignment,
        )

    mismatched = _mismatched_paths(parsed_calls, gold_calls, alignment)
    if mismatched:
        return CallListValidationReport(
            success=False,
            error_type=ErrorType.SEMANTIC_MISMATCH,
            feedback=f"Call-list arguments do not match gold: {', '.join(mismatched)}",
            parsed_calls=parsed_calls,
            alignment=alignment,
            mismatched_paths=mismatched,
        )

    return CallListValidationReport(
        success=True,
        error_type=ErrorType.NONE,
        feedback="ok",
        parsed_calls=parsed_calls,
        alignment=alignment,
    )


def normalize_call_list_payload(payload: Any) -> list[dict[str, Any]] | None:
    if not isinstance(payload, dict):
        return None
    raw_calls = payload.get("calls")
    if raw_calls is None and "name" in payload and "arguments" in payload:
        raw_calls = [payload]
    if not isinstance(raw_calls, list):
        return None
    calls: list[dict[str, Any]] = []
    for raw_call in raw_calls:
        if not isinstance(raw_call, dict):
            return None
        name = raw_call.get("name")
        arguments = raw_call.get("arguments")
        if not isinstance(name, str) or not isinstance(arguments, dict):
            return None
        calls.append({"name": name, "arguments": arguments})
    return calls


def normalize_gold_calls(gold: dict[str, Any] | list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
    if gold is None:
        return None
    if isinstance(gold, list):
        return gold
    if isinstance(gold, dict) and isinstance(gold.get("calls"), list):
        return gold["calls"]
    if isinstance(gold, dict) and "name" in gold and "arguments" in gold:
        return [{"name": gold["name"], "arguments": gold.get("arguments") or {}}]
    return None


def serialize_call_list(calls: list[dict[str, Any]]) -> str:
    return json.dumps({"calls": calls}, ensure_ascii=False, separators=(",", ":"))


def _validate_schema(calls: list[dict[str, Any]], schema: dict[str, Any]) -> CallListValidationReport | None:
    functions = _functions_by_name(schema)
    for call_index, call in enumerate(calls):
        name = call["name"]
        function = functions.get(name)
        if function is None:
            return CallListValidationReport(
                success=False,
                error_type=ErrorType.FUNCTION_SELECTION,
                feedback=f"Unknown function `{name}` at calls[{call_index}]",
            )
        arguments = call["arguments"]
        parameters = function.get("parameters", {}) if isinstance(function.get("parameters"), dict) else {}
        required = parameters.get("required", []) or []
        missing = [key for key in required if key not in arguments]
        if missing:
            return CallListValidationReport(
                success=False,
                error_type=ErrorType.MISSING_REQUIRED_ARG,
                feedback=f"Missing required arguments at calls[{call_index}]: {', '.join(missing)}",
                missing_paths=[f"calls[{call_index}].arguments.{key}" for key in missing],
            )
        invalid = _invalid_arguments(arguments, parameters)
        if invalid:
            return CallListValidationReport(
                success=False,
                error_type=ErrorType.SCHEMA,
                feedback=f"Arguments failed schema validation at calls[{call_index}]: {', '.join(invalid)}",
                invalid_paths=[f"calls[{call_index}].arguments.{key}" for key in invalid],
            )
    return None


def _mismatched_paths(
    predicted: list[dict[str, Any]],
    gold: list[dict[str, Any]],
    alignment: dict[int, int],
) -> list[str]:
    paths: list[str] = []
    for gold_index, gold_call in enumerate(gold):
        pred_index = alignment.get(gold_index)
        if pred_index is None:
            paths.append(f"calls[{gold_index}]")
            continue
        pred_call = predicted[pred_index]
        if pred_call.get("name") != gold_call.get("name"):
            paths.append(f"calls[{pred_index}].name")
        pred_args = pred_call.get("arguments", {}) if isinstance(pred_call.get("arguments"), dict) else {}
        gold_args = gold_call.get("arguments", {}) if isinstance(gold_call.get("arguments"), dict) else {}
        for key, value in gold_args.items():
            if pred_args.get(key) != value:
                paths.append(f"calls[{pred_index}].arguments.{key}")
        for key in pred_args:
            if key not in gold_args:
                paths.append(f"calls[{pred_index}].arguments.{key}")
    return sorted(dict.fromkeys(paths))


def _functions_by_name(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    functions = schema.get("functions", schema.get("tools", []))
    normalized: dict[str, dict[str, Any]] = {}
    for function in functions:
        if isinstance(function, dict) and isinstance(function.get("function"), dict):
            function = function["function"]
        if not isinstance(function, dict):
            continue
        name = function.get("name")
        if isinstance(name, str):
            normalized[name] = function
    return normalized


def _invalid_arguments(arguments: dict[str, Any], parameters: dict[str, Any]) -> list[str]:
    properties = parameters.get("properties", {}) if isinstance(parameters.get("properties"), dict) else {}
    invalid: list[str] = []
    if parameters.get("additionalProperties") is False:
        invalid.extend([key for key in arguments if key not in properties])
    for key, value in arguments.items():
        spec = properties.get(key)
        if not isinstance(spec, dict):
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
    py_type = type_map.get(str(expected))
    if py_type is None:
        return True
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, py_type)
