from toolremask.field_localizer import FieldRiskWeights, localize_field_risks, select_top_risky_fields
from toolremask.field_state import initialize_field_state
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
                    "days": {"type": "integer", "description": "number of forecast days"},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "book_flight",
            "description": "Book a flight between airports.",
            "parameters": {
                "type": "object",
                "required": ["origin", "destination"],
                "properties": {
                    "origin": {"type": "string", "description": "departure airport origin"},
                    "destination": {"type": "string", "description": "arrival airport destination"},
                },
            },
        },
    ]
}


def _risk_by_path(risks):
    return {risk.path: risk for risk in risks}


def test_default_weights_are_fixed_and_interpretable():
    weights = FieldRiskWeights()

    assert weights.schema == 1.0
    assert weights.grounding == 1.0
    assert weights.function == 0.8
    assert weights.instability == 0.5
    assert weights.proxy == 0.5


def test_missing_required_field_has_schema_risk():
    text = '{"name":"get_weather","arguments":{"location":"Tokyo"}}'
    state = initialize_field_state(SCHEMA, text, "missing")
    report = validate_tool_call(text, SCHEMA)

    risks = _risk_by_path(localize_field_risks("weather in Tokyo on 2026-06-10", SCHEMA, state, report))

    assert risks["arguments.date"].schema == 1.0
    assert "missing_required" in risks["arguments.date"].reasons


def test_invalid_type_field_has_schema_risk():
    text = '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10","days":"three"}}'
    state = initialize_field_state(SCHEMA, text, "schema")
    report = validate_tool_call(text, SCHEMA)

    risks = _risk_by_path(localize_field_risks("weather in Tokyo for 3 days", SCHEMA, state, report))

    assert risks["arguments.days"].schema == 1.0
    assert "schema_invalid" in risks["arguments.days"].reasons


def test_ungrounded_value_is_selected_but_grounded_value_is_not():
    text = '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, text, "ok")
    report = validate_tool_call(text, SCHEMA)

    risks = localize_field_risks("weather in Tokyo on 2026-06-10", SCHEMA, state, report)
    selected = select_top_risky_fields(risks, max_fields=2)

    assert selected == ["arguments.location"]
    assert _risk_by_path(risks)["arguments.location"].grounding > 0.0
    assert _risk_by_path(risks).get("arguments.date") is None


def test_function_risk_triggers_only_with_margin_and_grounded_top_function():
    text = '{"name":"get_weather","arguments":{"location":"SFO","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, text, "ok")
    report = validate_tool_call(text, SCHEMA)

    risks = _risk_by_path(
        localize_field_risks(
            "Book flight origin SFO destination JFK.",
            SCHEMA,
            state,
            report,
            function_margin=0.2,
        )
    )

    assert risks["name"].function == 1.0
    assert "function_relocalize" in risks["name"].reasons


def test_function_risk_does_not_trigger_when_margin_is_too_small():
    text = '{"name":"get_weather","arguments":{"location":"SFO","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, text, "ok")
    report = validate_tool_call(text, SCHEMA)

    risks = _risk_by_path(
        localize_field_risks(
            "Book flight origin SFO destination JFK.",
            SCHEMA,
            state,
            report,
            function_margin=100.0,
        )
    )

    assert "name" not in risks


def test_function_risk_can_be_disabled_by_weight():
    text = '{"name":"get_weather","arguments":{"location":"SFO","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, text, "ok")
    report = validate_tool_call(text, SCHEMA)

    risks = _risk_by_path(
        localize_field_risks(
            "Book flight origin SFO destination JFK.",
            SCHEMA,
            state,
            report,
            function_margin=0.2,
            weights=FieldRiskWeights(function=0.0),
        )
    )

    assert "name" not in risks


def test_no_risk_returns_empty_selection():
    text = '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, text, "ok")
    report = validate_tool_call(text, SCHEMA)

    risks = localize_field_risks("weather in Tokyo on 2026-06-10", SCHEMA, state, report)

    assert select_top_risky_fields(risks, max_fields=2) == []
