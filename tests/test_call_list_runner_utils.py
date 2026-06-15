from scripts.prepare_call_list_bfcl_pool import (
    messages_to_prompt,
    normalize_bfcl_call_list_ground_truth,
    normalize_bfcl_schema,
)
from scripts.run_call_list_experiment import (
    _completed_case_method_pairs,
    _initial_text_by_case,
    _load_existing_rows,
)


def test_normalize_bfcl_call_list_ground_truth_picks_first_non_empty_value():
    ground_truth = [
        {"spotify.play": {"artist": ["Taylor Swift"], "duration": [20]}},
        {"spotify.play": {"artist": ["Maroon 5"], "duration": [15]}},
    ]

    assert normalize_bfcl_call_list_ground_truth(ground_truth) == [
        {"name": "spotify.play", "arguments": {"artist": "Taylor Swift", "duration": 20}},
        {"name": "spotify.play", "arguments": {"artist": "Maroon 5", "duration": 15}},
    ]


def test_messages_to_prompt_flattens_bfcl_nested_messages():
    assert messages_to_prompt([[{"role": "user", "content": "hello"}]]) == "user: hello"


def test_normalize_bfcl_schema_wraps_functions_key():
    schema = normalize_bfcl_schema(
        [
            {
                "name": "tool",
                "parameters": {
                    "type": "dict",
                    "properties": {"x": {"type": "float"}},
                    "required": ["x"],
                },
            }
        ]
    )

    assert schema["functions"][0]["parameters"]["type"] == "object"
    assert schema["functions"][0]["parameters"]["properties"]["x"]["type"] == "number"


def test_load_existing_rows_for_resume(tmp_path):
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(
        '{"case_id":"c1","method":"call_list_vanilla","initial_text":"init"}\n'
        '{"case_id":"c1","method":"call_list_full_regen","initial_text":"init"}\n',
        encoding="utf-8",
    )

    rows = _load_existing_rows(predictions)

    assert _completed_case_method_pairs(rows) == {
        ("c1", "call_list_vanilla"),
        ("c1", "call_list_full_regen"),
    }
    assert _initial_text_by_case(rows) == {"c1": "init"}
