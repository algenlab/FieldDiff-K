import json

import pytest

from toolremask.datasets import BFCLCase, load_bfcl_category, load_jsonl_cases, write_repair_bench
from toolremask.experiment_io import ensure_within_project, parse_visible_devices, write_jsonl
from toolremask.offline_adapter import OfflineReplayAdapter


def test_load_jsonl_cases_normalizes_bfcl_like_records(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text(
        json.dumps(
            {
                "id": "case-1",
                "prompt": "weather",
                "tools": [{"function": {"name": "get_weather", "parameters": {"type": "object"}}}],
                "answer": {"name": "get_weather", "arguments": {"location": "Boston"}},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    cases = load_jsonl_cases(path)

    assert cases == [
        BFCLCase(
            case_id="case-1",
            prompt="weather",
            schema={"functions": [{"name": "get_weather", "parameters": {"type": "object"}}]},
            gold={"name": "get_weather", "arguments": {"location": "Boston"}},
        )
    ]


def test_load_jsonl_cases_preserves_allowed_arguments(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text(
        json.dumps(
            {
                "id": "case-allowed",
                "prompt": "weather",
                "functions": [{"name": "get_weather", "parameters": {"type": "object"}}],
                "answer": {
                    "name": "get_weather",
                    "arguments": {"location": "Boston"},
                    "_allowed_arguments": {"location": ["Boston"], "units": ["metric", ""]},
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )

    cases = load_jsonl_cases(path)

    assert cases[0].gold["_allowed_arguments"] == {"location": ["Boston"], "units": ["metric", ""]}


def test_load_bfcl_category_combines_question_and_possible_answer(tmp_path):
    questions = tmp_path / "questions.json"
    answers = tmp_path / "answers.json"
    questions.write_text(
        json.dumps(
            {
                "id": "simple_python_0",
                "question": [[{"role": "user", "content": "Find triangle area."}]],
                "function": [
                    {
                        "name": "calculate_triangle_area",
                        "parameters": {
                            "type": "dict",
                            "required": ["base", "height"],
                            "properties": {
                                "base": {"type": "integer"},
                                "height": {"type": "integer"},
                                "unit": {"type": "string"},
                            },
                        },
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    answers.write_text(
        json.dumps(
            {
                "id": "simple_python_0",
                "ground_truth": [
                    {"calculate_triangle_area": {"base": [10], "height": [5], "unit": ["units", ""]}}
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    cases = load_bfcl_category(questions, answers, limit=1)

    assert cases[0].prompt == "user: Find triangle area."
    assert cases[0].schema["functions"][0]["name"] == "calculate_triangle_area"
    assert cases[0].gold == {
        "name": "calculate_triangle_area",
        "arguments": {"base": 10, "height": 5},
        "_allowed_arguments": {"base": [10], "height": [5], "unit": ["units", ""]},
    }


def test_write_repair_bench_writes_failed_records(tmp_path):
    output = tmp_path / "repair.jsonl"
    case = BFCLCase(
        case_id="case-1",
        prompt="weather",
        schema={"functions": []},
        gold={"name": "get_weather", "arguments": {}},
    )

    write_repair_bench(
        output,
        [
            {
                "case": case,
                "vanilla_output": "{}",
                "error_type": "schema_error",
                "validator_feedback": "bad",
            }
        ],
    )

    record = json.loads(output.read_text(encoding="utf-8").strip())
    assert record["case_id"] == "case-1"
    assert record["error_type"] == "schema_error"


def test_visible_devices_rejects_more_than_two_cards():
    assert parse_visible_devices("0,1") == ["0", "1"]
    assert parse_visible_devices("3") == ["3"]
    with pytest.raises(ValueError, match="at most two"):
        parse_visible_devices("0,1,2")


def test_ensure_within_project_rejects_external_path(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    assert ensure_within_project(root / "results" / "x.jsonl", root) == root / "results" / "x.jsonl"
    with pytest.raises(ValueError, match="outside"):
        ensure_within_project(tmp_path / "other.jsonl", root)


def test_write_jsonl_creates_parent_inside_project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    path = root / "results" / "rows.jsonl"

    write_jsonl(path, [{"a": 1}], root)

    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8").strip()) == {"a": 1}


def test_offline_replay_adapter_uses_method_specific_outputs():
    adapter = OfflineReplayAdapter(
        {
            "vanilla": '{"name":"get_weather","arguments":{"location":"Boston"}}',
            "full_regen": '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
            "parser_remask": '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        },
        method="parser_remask",
    )

    assert adapter.generate("prompt", {"functions": []}).text.endswith('}}')
    assert adapter.infill("prompt", {"functions": []}, "{}", [], "bad").text.endswith('"2026-06-08"}}')


def test_build_failure_pool_selects_vanilla_failures(tmp_path):
    from paper.DLM.scripts.build_failure_pool import build_failure_pool_records

    cases = [
        {"id": "case-1", "prompt": "one", "functions": [], "answer": {"name": "a", "arguments": {}}},
        {"id": "case-2", "prompt": "two", "functions": [], "answer": {"name": "b", "arguments": {}}},
    ]
    predictions = [
        {"case_id": "case-1", "method": "vanilla", "success": True},
        {
            "case_id": "case-2",
            "method": "vanilla",
            "success": False,
            "error_type": "schema_error",
            "initial_text": '{"name":"b","arguments":{}}',
            "final_text": '{"name":"b","arguments":{}}',
        },
        {"case_id": "case-2", "method": "parser_remask", "success": True},
    ]

    records = build_failure_pool_records(cases, predictions)

    assert [record["id"] for record in records] == ["case-2"]
    assert records[0]["metadata"]["vanilla_error_type"] == "schema_error"
    assert records[0]["metadata"]["vanilla_output"] == '{"name":"b","arguments":{}}'
