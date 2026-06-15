from toolremask.call_list_parser import parse_call_list_field_table
from toolremask.call_list_state import (
    frozen_call_list_field_paths,
    initialize_call_list_state,
    masked_call_list_field_paths,
    serialize_call_list_state,
)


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


def test_call_list_state_initializes_frozen_and_masked_fields():
    state = initialize_call_list_state(
        SCHEMA,
        '{"calls":['
        '{"name":"get_weather","arguments":{"location":"Tokyo"}},'
        '{"name":"book_flight","arguments":{"origin":"SFO","destination":"JFK"}}'
        "]}",
        target_call_count=2,
    )

    assert state.call_names == ["get_weather", "book_flight"]
    assert "calls[0].arguments.date" in masked_call_list_field_paths(state)
    assert "calls[0].arguments.location" in frozen_call_list_field_paths(state)
    assert "calls[1].arguments.destination" in frozen_call_list_field_paths(state)


def test_call_list_state_serializes_to_calls_object():
    state = initialize_call_list_state(
        SCHEMA,
        '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}]}',
        target_call_count=1,
    )

    assert serialize_call_list_state(state) == (
        '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}]}'
    )


def test_parse_call_list_field_table_reads_requested_paths():
    state = initialize_call_list_state(
        SCHEMA,
        '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo"}}]}',
        target_call_count=1,
    )
    state.fields["calls[0].arguments.date"].status = "masked"

    parsed, errors, metadata = parse_call_list_field_table("calls[0].arguments.date = tomorrow", state)

    assert parsed == {"calls[0].arguments.date": "tomorrow"}
    assert errors == {}
    assert metadata["parse_mode"] == "field_table"


def test_parse_call_list_field_table_accepts_full_json_fallback():
    state = initialize_call_list_state(
        SCHEMA,
        '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo"}}]}',
        target_call_count=1,
    )
    state.fields["calls[0].arguments.date"].status = "masked"

    parsed, errors, metadata = parse_call_list_field_table(
        '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}]}',
        state,
    )

    assert parsed == {"calls[0].arguments.date": "tomorrow"}
    assert errors == {}
    assert metadata["parse_mode"] == "full_json_fallback"
