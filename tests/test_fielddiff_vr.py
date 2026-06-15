from toolremask.field_state import initialize_field_state, serialize_field_state
from toolremask.fielddiff_vr import (
    generate_structured_mask_sets,
    parse_ar_verifier_score,
    rerank_vr_candidates,
    reverse_consistency_risks,
)
from toolremask.model_adapters import GenerationResult
from toolremask.validation import validate_tool_call


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {
                    "location": {"type": "string", "description": "city"},
                    "date": {"type": "string", "description": "forecast date"},
                    "units": {"type": "string", "description": "temperature unit"},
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
                    "origin": {"type": "string", "description": "departure airport"},
                    "destination": {"type": "string", "description": "arrival airport"},
                },
            },
        },
    ]
}


class ScriptedVerifier:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return GenerationResult(text=self.outputs.pop(0), latency_s=0.01)


def test_structured_mask_sets_include_single_and_required_groups():
    text = '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10","units":"metric"}}'
    state = initialize_field_state(SCHEMA, text)
    report = validate_tool_call(text, SCHEMA)

    mask_sets = generate_structured_mask_sets(
        "weather in Tokyo on 2026-06-10",
        SCHEMA,
        state,
        report,
        max_sets=4,
    )

    assert ["arguments.location"] in mask_sets
    assert ["arguments.date", "arguments.location"] in mask_sets
    assert all("arguments.units" not in mask_set for mask_set in mask_sets[:2])


def test_reranker_prefers_grounded_candidate_and_preserves_frozen_fields():
    initial_text = '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10","units":"metric"}}'
    state = initialize_field_state(SCHEMA, initial_text)
    report = validate_tool_call(initial_text, SCHEMA)
    candidates = []
    for value in ["Paris", "Tokyo"]:
        candidate = initialize_field_state(
            SCHEMA,
            f'{{"name":"get_weather","arguments":{{"location":"{value}","date":"2026-06-10","units":"metric"}}}}',
        )
        candidates.append(candidate)

    selected, scored = rerank_vr_candidates(
        "weather in Tokyo on 2026-06-10",
        SCHEMA,
        state,
        report,
        candidates,
    )

    assert '"location":"Tokyo"' in serialize_field_state(selected)
    assert scored[0]["score"] > scored[1]["score"]
    assert scored[0]["components"]["grounding"] > scored[1]["components"]["grounding"]


def test_reverse_consistency_marks_values_not_implied_by_prompt():
    text = '{"name":"get_weather","arguments":{"location":"Osaka","date":"tomorrow"}}'
    state = initialize_field_state(SCHEMA, text)

    risks = reverse_consistency_risks("weather in Tokyo tomorrow", SCHEMA, state)

    assert risks["arguments.location"] > risks["arguments.date"]


def test_parse_ar_verifier_score_accepts_json_and_numeric_outputs():
    assert parse_ar_verifier_score('{"score": 0.73, "reason": "grounded"}') == 0.73
    assert parse_ar_verifier_score("score: 8/10") == 0.8
    assert parse_ar_verifier_score("unsupported") == 0.0


def test_reranker_can_use_ar_verifier_score_to_select_candidate():
    initial_text = '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, initial_text)
    report = validate_tool_call(initial_text, SCHEMA)
    candidates = [
        initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}'),
        initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'),
    ]
    verifier = ScriptedVerifier(['{"score": 0.0}', '{"score": 1.0}'])

    selected, scored = rerank_vr_candidates(
        "weather in Tokyo on 2026-06-10",
        SCHEMA,
        state,
        report,
        candidates,
        ar_verifier=verifier,
        ar_weight=10.0,
        ar_max_candidates=2,
    )

    assert '"location":"Paris"' in serialize_field_state(selected)
    assert len(verifier.prompts) == 2
    assert scored[0]["components"]["ar_verifier"] == 1.0


def test_reranker_can_use_candidate_set_consensus():
    initial_text = '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'
    state = initialize_field_state(SCHEMA, initial_text)
    report = validate_tool_call(initial_text, SCHEMA)
    candidates = [
        initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'),
        initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}'),
        initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}'),
    ]

    selected, scored = rerank_vr_candidates(
        "weather in Tokyo on 2026-06-10",
        SCHEMA,
        state,
        report,
        candidates,
        candidate_set_weight=10.0,
    )

    assert '"location":"Paris"' in serialize_field_state(selected)
    assert scored[0]["components"]["candidate_set_consensus"] == 0.666667
