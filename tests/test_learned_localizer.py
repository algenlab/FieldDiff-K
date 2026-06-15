from toolremask.learned_localizer import (
    LearnedFieldLocalizer,
    build_training_examples_from_case,
    train_localizer,
)
from toolremask.field_state import initialize_field_state
from toolremask.validation import validate_tool_call


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {
                    "location": {"type": "string", "description": "city name"},
                    "date": {"type": "string", "description": "forecast date"},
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


def test_build_training_examples_labels_wrong_argument():
    examples = build_training_examples_from_case(
        case_id="case-1",
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        initial_text='{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}',
    )

    labels = {example.path: example.label for example in examples}

    assert labels["name"] == 0
    assert labels["arguments.location"] == 1
    assert labels["arguments.date"] == 0
    assert examples[0].features


def test_train_localizer_scores_positive_field_higher_and_roundtrips(tmp_path):
    examples = []
    examples.extend(
        build_training_examples_from_case(
            case_id="case-1",
            prompt="weather in Tokyo on 2026-06-10",
            schema=SCHEMA,
            gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
            initial_text='{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}',
        )
    )
    examples.extend(
        build_training_examples_from_case(
            case_id="case-2",
            prompt="weather in Berlin on 2026-07-01",
            schema=SCHEMA,
            gold={"name": "get_weather", "arguments": {"location": "Berlin", "date": "2026-07-01"}},
            initial_text='{"name":"get_weather","arguments":{"location":"Rome","date":"2026-07-01"}}',
        )
    )

    model = train_localizer(examples, epochs=80, learning_rate=0.2)
    path = tmp_path / "model.json"
    model.save(path)
    loaded = LearnedFieldLocalizer.load(path)

    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}')
    report = validate_tool_call('{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}', SCHEMA)
    scores = {score.path: score.score for score in loaded.score_state("weather in Tokyo on 2026-06-10", SCHEMA, state, report)}

    assert scores["arguments.location"] > scores["arguments.date"]


def test_manual_model_selects_grounding_mismatch():
    model = LearnedFieldLocalizer(
        feature_names=["lite_grounding", "is_name"],
        weights={"lite_grounding": 5.0, "is_name": -4.0},
        bias=-2.0,
        threshold=0.5,
    )
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}')
    report = validate_tool_call('{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}', SCHEMA)

    selected = [score.path for score in model.score_state("weather in Tokyo on 2026-06-10", SCHEMA, state, report) if score.score >= model.threshold]

    assert selected == ["arguments.location"]
