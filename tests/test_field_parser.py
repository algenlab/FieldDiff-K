from toolremask.field_parser import parse_argument_table, parse_argument_table_with_metadata, parse_function_candidates
from toolremask.field_prompt import build_argument_prompt, build_function_prompt
from toolremask.field_state import initialize_field_state


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date", "days"],
                "properties": {
                    "location": {"type": "string"},
                    "date": {"type": "string"},
                    "days": {"type": "integer"},
                    "alerts": {"type": "boolean"},
                    "coords": {"type": "array"},
                },
            },
        },
        {"name": "book_flight", "parameters": {"type": "object", "properties": {}}},
    ]
}


def test_parse_function_candidates_keeps_schema_names_only():
    names = parse_function_candidates("1. function = bad\n2. function = get_weather\n3. book_flight", SCHEMA, top_k=3)

    assert names == ["get_weather", "book_flight"]


def test_parse_argument_table_coerces_typed_values():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    parsed, errors = parse_argument_table(
        "arguments.date = 2026-06-10\narguments.days = 3\narguments.alerts = true\narguments.coords = [35.6, 139.7]",
        state,
    )

    assert parsed["arguments.date"] == "2026-06-10"
    assert parsed["arguments.days"] == 3
    assert parsed["arguments.alerts"] is True
    assert parsed["arguments.coords"] == [35.6, 139.7]
    assert errors == {}


def test_parse_argument_table_ignores_unrequested_fields():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    parsed, errors = parse_argument_table("arguments.location = Paris\narguments.date = 2026-06-10", state)

    assert parsed == {"arguments.date": "2026-06-10"}
    assert errors == {}


def test_parse_argument_table_accepts_bare_argument_names_for_requested_fields():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    parsed, errors = parse_argument_table("date = 2026-06-10\ndays = 3", state)

    assert parsed["arguments.date"] == "2026-06-10"
    assert parsed["arguments.days"] == 3
    assert errors == {}


def test_parse_argument_table_normalizes_python_math_function_strings():
    function_schema = {
        "functions": [
            {
                "name": "calculate_area_under_curve",
                "parameters": {
                    "type": "object",
                    "required": ["function"],
                    "properties": {"function": {"type": "string"}},
                },
            }
        ]
    }
    state = initialize_field_state(function_schema, '{"name":"calculate_area_under_curve","arguments":{}}', "missing")
    parsed, errors = parse_argument_table('function = "x^2";', state)

    assert parsed == {"arguments.function": "x**2"}
    assert errors == {}


def test_parse_argument_table_reports_field_table_parse_mode():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")

    parsed, errors, metadata = parse_argument_table_with_metadata("arguments.date = 2026-06-10", state)

    assert parsed == {"arguments.date": "2026-06-10"}
    assert errors == {}
    assert metadata["parse_mode"] == "field_table"


def test_parse_argument_table_falls_back_to_fenced_json_for_requested_fields_only():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    text = '```json\n{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10","days":3}}\n```'

    parsed, errors, metadata = parse_argument_table_with_metadata(text, state)

    assert parsed == {"arguments.date": "2026-06-10", "arguments.days": 3}
    assert errors == {}
    assert metadata["parse_mode"] == "fenced_json"


def test_parse_argument_table_falls_back_to_full_json_without_overwriting_frozen_fields():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    text = '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'

    parsed, errors, metadata = parse_argument_table_with_metadata(text, state)

    assert parsed == {"arguments.date": "2026-06-10"}
    assert errors == {}
    assert metadata["parse_mode"] == "full_json_fallback"


def test_parse_argument_table_coerces_quoted_numeric_primitives():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")

    parsed, errors, metadata = parse_argument_table_with_metadata('arguments.days = "3"\narguments.alerts = "true"', state)

    assert parsed == {"arguments.days": 3, "arguments.alerts": True}
    assert errors == {}
    assert metadata["parse_mode"] == "field_table"


def test_parse_argument_table_preserves_object_for_union_type():
    schema = {
        "functions": [
            {
                "name": "summarize_votes",
                "parameters": {
                    "type": "object",
                    "required": ["votes"],
                    "properties": {"votes": {"type": ["array", "object"]}},
                },
            }
        ]
    }
    state = initialize_field_state(schema, '{"name":"summarize_votes","arguments":{}}', "missing")

    parsed, errors, metadata = parse_argument_table_with_metadata('arguments.votes = {"ref_call":0}', state)

    assert parsed == {"arguments.votes": {"ref_call": 0}}
    assert errors == {}
    assert metadata["parse_mode"] == "field_table"


def test_prompt_builders_separate_function_and_argument_phases():
    function_state = initialize_field_state(SCHEMA, '{"name":"bad","arguments":{"location":"Tokyo"}}', "wrong function")
    function_prompt = build_function_prompt("weather in Tokyo", SCHEMA, function_state, top_k=3)

    assert "Select the top 3 tool names only" in function_prompt
    assert "arguments.location =" not in function_prompt

    argument_state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing date")
    argument_prompt = build_argument_prompt("weather in Tokyo", SCHEMA, argument_state)

    assert "Selected tool:" in argument_prompt
    assert "arguments.date = ..." in argument_prompt
