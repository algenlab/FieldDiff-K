from toolremask.field_state import (
    FieldPhase,
    build_field_specs,
    initialize_field_state,
    serialize_field_state,
    state_dedup_key,
)


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {
                    "location": {"type": "string", "description": "city"},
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


def test_build_field_specs_extracts_function_and_argument_specs():
    specs = build_field_specs(SCHEMA)

    assert [spec.name for spec in specs.functions] == ["get_weather", "book_flight"]
    assert specs.arguments_for("get_weather")["arguments.location"].required is True
    assert specs.arguments_for("get_weather")["arguments.units"].required is False


def test_initialize_wrong_function_enters_function_selection_phase():
    state = initialize_field_state(
        schema=SCHEMA,
        initial_text='{"name":"bad_weather","arguments":{"location":"Tokyo"}}',
        feedback="Predicted function `bad_weather` does not match gold `get_weather`",
    )

    assert state.phase == FieldPhase.FUNCTION_SELECTION
    assert state.function_name is None
    assert state.initial_arguments == {"location": "Tokyo"}


def test_initialize_known_function_enters_argument_repair_phase():
    state = initialize_field_state(
        schema=SCHEMA,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
        feedback="Missing required arguments: date",
    )

    assert state.phase == FieldPhase.ARGUMENT_REPAIR
    assert state.function_name == "get_weather"
    assert "arguments.date" in state.fields


def test_serialize_field_state_uses_programmatic_json_shape():
    state = initialize_field_state(
        schema=SCHEMA,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
        feedback="Missing required arguments: date",
    )
    state.fields["arguments.date"].value = "2026-06-10"
    state.fields["arguments.date"].status = "proposed"

    assert serialize_field_state(state) == '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}'


def test_state_dedup_key_normalizes_equivalent_states():
    first = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}', "ok")
    second = initialize_field_state(SCHEMA, '{"arguments":{"date":"2026-06-10","location":"Tokyo"},"name":"get_weather"}', "ok")

    assert state_dedup_key(first) == state_dedup_key(second)
