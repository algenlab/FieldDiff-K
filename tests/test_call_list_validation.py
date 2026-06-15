from toolremask.call_list_metrics import call_list_argument_f1, call_list_name_f1
from toolremask.call_list_validation import validate_call_list
from toolremask.types import ErrorType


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


def test_call_list_validation_matches_parallel_calls_order_insensitively():
    report = validate_call_list(
        '{"calls":['
        '{"name":"book_flight","arguments":{"origin":"SFO","destination":"JFK"}},'
        '{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}'
        "]}",
        SCHEMA,
        gold={
            "calls": [
                {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}},
                {"name": "book_flight", "arguments": {"origin": "SFO", "destination": "JFK"}},
            ]
        },
    )

    assert report.success is True
    assert report.error_type == ErrorType.NONE
    assert report.alignment == {0: 1, 1: 0}
    assert report.call_count_correct is True


def test_call_list_validation_handles_duplicate_function_alignment():
    report = validate_call_list(
        '{"calls":['
        '{"name":"get_weather","arguments":{"location":"Osaka","date":"today"}},'
        '{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}'
        "]}",
        SCHEMA,
        gold={
            "calls": [
                {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}},
                {"name": "get_weather", "arguments": {"location": "Osaka", "date": "today"}},
            ]
        },
    )

    assert report.success is True
    assert report.alignment == {0: 1, 1: 0}


def test_call_list_validation_reports_missing_call_count_error():
    report = validate_call_list(
        '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}]}',
        SCHEMA,
        gold={
            "calls": [
                {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}},
                {"name": "book_flight", "arguments": {"origin": "SFO", "destination": "JFK"}},
            ]
        },
    )

    assert report.success is False
    assert report.error_type == ErrorType.SEMANTIC_MISMATCH
    assert report.call_count_correct is False
    assert "call count" in report.feedback


def test_call_list_validation_reports_wrong_argument_after_alignment():
    report = validate_call_list(
        '{"calls":['
        '{"name":"get_weather","arguments":{"location":"Kyoto","date":"tomorrow"}},'
        '{"name":"book_flight","arguments":{"origin":"SFO","destination":"JFK"}}'
        "]}",
        SCHEMA,
        gold={
            "calls": [
                {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}},
                {"name": "book_flight", "arguments": {"origin": "SFO", "destination": "JFK"}},
            ]
        },
    )

    assert report.success is False
    assert report.error_type == ErrorType.SEMANTIC_MISMATCH
    assert report.mismatched_paths == ["calls[0].arguments.location"]


def test_call_list_validation_accepts_single_tool_call_as_one_call_list():
    report = validate_call_list(
        '{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}',
        SCHEMA,
        gold={"calls": [{"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}}]},
    )

    assert report.success is True
    assert len(report.parsed_calls) == 1


def test_call_list_validation_rejects_malformed_json():
    report = validate_call_list('{"calls":[', SCHEMA)

    assert report.success is False
    assert report.error_type == ErrorType.JSON_SYNTAX
    assert report.parse_success is False


def test_call_list_metrics_use_aligned_calls():
    predicted = [
        {"name": "book_flight", "arguments": {"origin": "SFO", "destination": "JFK"}},
        {"name": "get_weather", "arguments": {"location": "Kyoto", "date": "tomorrow"}},
    ]
    gold = [
        {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}},
        {"name": "book_flight", "arguments": {"origin": "SFO", "destination": "JFK"}},
    ]

    assert call_list_name_f1(predicted, gold) == 1.0
    assert call_list_argument_f1(predicted, gold) == 0.75
