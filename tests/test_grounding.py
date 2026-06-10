from toolremask.field_state import initialize_field_state
from toolremask.grounding import rank_function_candidates, select_grounding_repair_fields
from toolremask.validation import validate_tool_call


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "description": "Get weather forecasts for a city.",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {
                    "location": {"type": "string", "description": "city name"},
                    "date": {"type": "string", "description": "forecast date"},
                },
            },
        },
        {
            "name": "book_flight",
            "description": "Book a flight between airports.",
            "parameters": {
                "type": "object",
                "required": ["origin", "destination"],
                "properties": {
                    "origin": {"type": "string", "description": "departure airport"},
                    "destination": {"type": "string", "description": "arrival airport"},
                },
            },
        },
    ]
}


def test_rank_function_candidates_prefers_schema_grounded_candidate():
    ranked = rank_function_candidates(
        user_prompt="Book a flight from SFO to JFK.",
        schema=SCHEMA,
        candidates=["get_weather", "book_flight"],
        top_k=2,
    )

    assert ranked[0] == "book_flight"


def test_select_grounding_repair_fields_masks_ungrounded_argument_value():
    state = initialize_field_state(
        SCHEMA,
        '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}',
        feedback="ok",
    )
    report = validate_tool_call('{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}', SCHEMA)

    fields = select_grounding_repair_fields("Weather in Tokyo on 2026-06-10.", state, report, max_fields=2)

    assert fields == ["arguments.location"]
