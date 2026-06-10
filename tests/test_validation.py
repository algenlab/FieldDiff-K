import pytest

from toolremask.types import ErrorType
from toolremask.validation import validate_tool_call


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {
                    "location": {"type": "string"},
                    "date": {"type": "string"},
                    "units": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "book_flight",
            "parameters": {
                "type": "object",
                "required": ["origin", "destination"],
                "properties": {
                    "origin": {"type": "string"},
                    "destination": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    ]
}


def test_valid_tool_call_matches_gold():
    report = validate_tool_call(
        '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
    )

    assert report.success is True
    assert report.error_type == ErrorType.NONE
    assert report.parsed_call.name == "get_weather"


def test_malformed_json_is_syntax_error():
    report = validate_tool_call('{"name":"get_weather","arguments":', SCHEMA)

    assert report.success is False
    assert report.error_type == ErrorType.JSON_SYNTAX
    assert report.spans
    assert "JSON" in report.feedback


def test_wrong_function_is_function_selection_error():
    report = validate_tool_call(
        '{"name":"unknown_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        SCHEMA,
    )

    assert report.success is False
    assert report.error_type == ErrorType.FUNCTION_SELECTION
    assert report.spans[0].label == "function_name"


def test_missing_required_argument_is_missing_arg_error():
    report = validate_tool_call(
        '{"name":"get_weather","arguments":{"location":"Boston"}}',
        SCHEMA,
    )

    assert report.success is False
    assert report.error_type == ErrorType.MISSING_REQUIRED_ARG
    assert report.missing_args == ["date"]


def test_invalid_argument_type_is_schema_error():
    report = validate_tool_call(
        '{"name":"get_weather","arguments":{"location":"Boston","date":20260608}}',
        SCHEMA,
    )

    assert report.success is False
    assert report.error_type == ErrorType.SCHEMA
    assert "date" in report.invalid_args


def test_gold_mismatch_is_semantic_error():
    report = validate_tool_call(
        '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-07"}}',
        SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
    )

    assert report.success is False
    assert report.error_type == ErrorType.SEMANTIC_MISMATCH
    assert report.mismatched_args == ["date"]


def test_execution_feedback_classifies_execution_error():
    report = validate_tool_call(
        '{"name":"get_weather","arguments":{"location":"Boston","date":"1888-01-01"}}',
        SCHEMA,
        execution_error="invalid date outside supported range: 1888-01-01",
    )

    assert report.success is False
    assert report.error_type == ErrorType.EXECUTION
    assert "1888-01-01" in report.feedback


def test_optional_allowed_argument_does_not_create_semantic_mismatch():
    report = validate_tool_call(
        '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08","units":"metric"}}',
        SCHEMA,
        gold={
            "name": "get_weather",
            "arguments": {"location": "Boston", "date": "2026-06-08"},
            "_allowed_arguments": {"location": ["Boston"], "date": ["2026-06-08"], "units": ["metric", ""]},
        },
    )

    assert report.success is True
    assert report.error_type == ErrorType.NONE
