from toolremask.metrics import (
    ExperimentMetrics,
    argument_f1,
    destructive_edit_rate,
    edit_locality,
    field_localization_metrics,
    field_preservation_rate,
    partial_correct_field_rate,
    wrong_field_paths,
)
from toolremask.model_adapters import GenerationResult, ModelAdapter
from toolremask.repair_loop import run_repair
from toolremask.types import ErrorType, ValidationReport
from toolremask.validation import validate_tool_call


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
                },
                "additionalProperties": False,
            },
        }
    ]
}


def test_argument_f1_counts_key_value_matches():
    pred = {"location": "Boston", "date": "2026-06-07"}
    gold = {"location": "Boston", "date": "2026-06-08"}

    assert argument_f1(pred, gold) == 0.5


def test_destructive_edit_rate_counts_previously_correct_fields_broken():
    initial = {"name": "get_weather", "arguments": {"location": "Boston", "date": "wrong"}}
    repaired = {"name": "get_weather", "arguments": {"location": "Paris", "date": "2026-06-08"}}
    gold = {"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}}

    assert destructive_edit_rate(initial, repaired, gold) == 1.0


def test_planv2_partial_correct_and_field_preservation_metrics():
    initial = {"name": "get_weather", "arguments": {"location": "Boston", "date": "wrong"}}
    repaired = {"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}}
    gold = {"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}}

    assert partial_correct_field_rate(initial, gold) == 2 / 3
    assert field_preservation_rate(initial, repaired, gold) == 1.0


def test_edit_locality_counts_changed_tokens_over_total_tokens():
    assert edit_locality(
        '{"name":"get_weather","arguments":{"date":"wrong"}}',
        '{"name":"get_weather","arguments":{"date":"2026-06-08"}}',
    ) > 0


def test_metrics_summary_aggregates_core_rates():
    metrics = ExperimentMetrics()
    metrics.add_case(
        method="vanilla",
        rounds=0,
        latency_s=0.2,
        validation=ValidationReport(success=True, error_type=ErrorType.NONE, feedback="ok"),
        predicted={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        initial=None,
        initial_text='{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        final_text='{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        initial_validation=ValidationReport(success=True, error_type=ErrorType.NONE, feedback="ok"),
    )
    metrics.add_case(
        method="vanilla",
        rounds=1,
        latency_s=0.4,
        validation=ValidationReport(success=False, error_type=ErrorType.SCHEMA, feedback="bad"),
        predicted={"name": "get_weather", "arguments": {"location": "Boston", "date": 1}},
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        initial=None,
        initial_text='{"name":"get_weather","arguments":{"location":"Boston","date":1}}',
        final_text='{"name":"get_weather","arguments":{"location":"Boston","date":1}}',
        initial_validation=ValidationReport(success=False, error_type=ErrorType.SCHEMA, feedback="bad"),
    )

    summary = metrics.summary_by_method()["vanilla"]

    assert summary["cases"] == 2
    assert summary["executable_accuracy"] == 0.5
    assert summary["repair_success_rate"] == 0.5
    assert summary["repair_success_failed_only"] == 0.0
    assert summary["average_rounds"] == 0.5
    assert summary["average_latency_s"] == 0.3
    assert "partial_correct_field_rate" in summary
    assert "field_preservation_rate" in summary
    assert "edit_locality" in summary


def test_metrics_do_not_penalize_allowed_optional_extra_argument():
    metrics = ExperimentMetrics()
    metrics.add_case(
        method="vanilla",
        rounds=0,
        latency_s=0.1,
        validation=ValidationReport(success=True, error_type=ErrorType.NONE, feedback="ok"),
        predicted={
            "name": "calculate_triangle_area",
            "arguments": {"base": 10, "height": 5, "unit": "units"},
        },
        gold={
            "name": "calculate_triangle_area",
            "arguments": {"base": 10, "height": 5},
            "_allowed_arguments": {"base": [10], "height": [5], "unit": ["units", ""]},
        },
        initial=None,
    )

    summary = metrics.summary_by_method()["vanilla"]

    assert summary["argument_f1"] == 1.0
    assert summary["executable_accuracy"] == 1.0


def test_metrics_summary_includes_fielddiff_process_metrics():
    metrics = ExperimentMetrics()
    metrics.rows = [
        {
            "method": "fielddiff_validator_remask",
            "rounds": 1,
            "latency_s": 0.1,
            "json_valid": True,
            "schema_valid": True,
            "function_correct": True,
            "argument_f1": 1.0,
            "executable": True,
            "repair_success": True,
            "destructive_edit_rate": 0.0,
            "partial_correct_field_rate": 0.5,
            "field_preservation_rate": 1.0,
            "edit_locality": 0.1,
            "initial_executable": False,
            "error_type": "none",
            "field_parse_success_rate": 1.0,
            "avg_masked_fields_per_round": 1.0,
            "avg_frozen_fields_per_round": 1.0,
            "duplicate_state_rate": 0.0,
            "successful_round_index": 1,
        }
    ]

    summary = metrics.summary_by_method()["fielddiff_validator_remask"]

    assert summary["field_parse_success_rate"] == 1.0
    assert summary["successful_round_index"] == 1.0


def test_wrong_field_paths_include_function_and_argument_mismatches():
    call = {"name": "bad_weather", "arguments": {"location": "Paris", "units": "metric"}}
    gold = {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}}

    assert wrong_field_paths(call, gold) == ["name", "arguments.date", "arguments.location", "arguments.units"]


def test_field_localization_metrics_score_selected_wrong_fields():
    call = {"name": "get_weather", "arguments": {"location": "Paris", "date": "2026-06-10"}}
    gold = {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}}

    metrics = field_localization_metrics(["arguments.location", "arguments.date"], call, gold)

    assert metrics["field_localization_precision"] == 0.5
    assert metrics["field_localization_recall"] == 1.0
    assert metrics["field_localization_top1_hit_rate"] == 1.0


def test_metrics_summary_includes_field_localization_metrics():
    metrics = ExperimentMetrics()
    metrics.rows = [
        {
            "method": "fielddiff_lite",
            "rounds": 1,
            "latency_s": 0.1,
            "json_valid": True,
            "schema_valid": True,
            "function_correct": True,
            "argument_f1": 1.0,
            "executable": True,
            "repair_success": True,
            "destructive_edit_rate": 0.0,
            "partial_correct_field_rate": 0.5,
            "field_preservation_rate": 1.0,
            "edit_locality": 0.1,
            "initial_executable": False,
            "error_type": "none",
            "field_localization_precision": 0.5,
            "field_localization_recall": 1.0,
            "field_localization_top1_hit_rate": 1.0,
        }
    ]

    summary = metrics.summary_by_method()["fielddiff_lite"]

    assert summary["field_localization_precision"] == 0.5
    assert summary["field_localization_recall"] == 1.0
    assert summary["field_localization_top1_hit_rate"] == 1.0


class FakeRepairAdapter(ModelAdapter):
    def __init__(self):
        self.calls = []

    def generate(self, prompt, schema):
        self.calls.append(("generate", prompt))
        return GenerationResult(
            text='{"name":"get_weather","arguments":{"location":"Boston"}}',
            latency_s=0.01,
        )

    def full_regenerate(self, prompt, schema, feedback, previous):
        self.calls.append(("full_regenerate", feedback))
        return GenerationResult(
            text='{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
            latency_s=0.02,
        )

    def infill(self, prompt, schema, previous, spans, feedback):
        self.calls.append(("infill", tuple(span.label for span in spans)))
        return GenerationResult(
            text='{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
            latency_s=0.02,
        )


def test_repair_loop_repairs_missing_argument_with_local_infill():
    adapter = FakeRepairAdapter()

    result = run_repair(
        adapter=adapter,
        prompt="Weather in Boston on 2026-06-08",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="parser_remask",
        max_rounds=2,
    )

    assert result.final_report.success is True
    assert result.rounds == 1
    assert result.final_text.endswith('}}')
    assert adapter.calls[1][0] == "infill"
    assert "insert_arg:date" in adapter.calls[1][1]


def test_repair_loop_can_reuse_cached_failure_output():
    adapter = FakeRepairAdapter()

    result = run_repair(
        adapter=adapter,
        prompt="Weather in Boston on 2026-06-08",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="parser_remask",
        max_rounds=2,
        initial_text='{"name":"get_weather","arguments":{"location":"Boston"}}',
    )

    assert result.final_report.success is True
    assert result.initial_text == '{"name":"get_weather","arguments":{"location":"Boston"}}'
    assert adapter.calls[0][0] == "infill"


def test_repair_loop_json_repair_baseline_repairs_syntax_only():
    class JsonRepairAdapter(FakeRepairAdapter):
        def generate(self, prompt, schema):
            self.calls.append(("generate", prompt))
            return GenerationResult(
                text='{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08",}}',
                latency_s=0.01,
            )

    result = run_repair(
        adapter=JsonRepairAdapter(),
        prompt="Weather in Boston on 2026-06-08",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="json_repair",
        max_rounds=2,
    )

    assert result.final_report.success is True
    assert result.rounds == 0
    assert result.final_text.endswith('"}}')


def test_repair_loop_oracle_remask_uses_gold_spans():
    class OracleAdapter(FakeRepairAdapter):
        def generate(self, prompt, schema):
            self.calls.append(("generate", prompt))
            return GenerationResult(
                text='{"name":"bad_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
                latency_s=0.01,
            )

    adapter = OracleAdapter()
    result = run_repair(
        adapter=adapter,
        prompt="Weather in Boston on 2026-06-08",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="oracle_remask",
        max_rounds=1,
    )

    assert result.final_report.success is True
    assert adapter.calls[1][0] == "infill"
    assert "function_name" in adapter.calls[1][1]


def test_repair_loop_hybrid_v2_uses_full_regen_for_wrong_function():
    class WrongFunctionAdapter(FakeRepairAdapter):
        def generate(self, prompt, schema):
            self.calls.append(("generate", prompt))
            return GenerationResult(
                text='{"name":"bad_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
                latency_s=0.01,
            )

    adapter = WrongFunctionAdapter()
    result = run_repair(
        adapter=adapter,
        prompt="Weather in Boston on 2026-06-08",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="hybrid_remask_v2",
        max_rounds=1,
    )

    assert result.final_report.success is True
    assert adapter.calls[1][0] == "full_regenerate"


def test_repair_loop_v2_restores_tool_shape_from_previous_call():
    class ArgsOnlyAdapter(FakeRepairAdapter):
        def generate(self, prompt, schema):
            self.calls.append(("generate", prompt))
            return GenerationResult(
                text='{"name":"get_weather","arguments":{"location":"Boston"}}',
                latency_s=0.01,
            )

        def infill(self, prompt, schema, previous, spans, feedback):
            self.calls.append(("infill", tuple(span.label for span in spans)))
            return GenerationResult(
                text='{"location":"Boston","date":"2026-06-08"}',
                latency_s=0.02,
            )

    result = run_repair(
        adapter=ArgsOnlyAdapter(),
        prompt="Weather in Boston on 2026-06-08",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="parser_remask_v2",
        max_rounds=1,
    )

    assert result.final_report.success is True
    assert result.final_text == '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-08"}}'


def test_repair_loop_no_gold_full_regen_does_not_use_gold_feedback():
    two_function_schema = {
        "functions": [
            SCHEMA["functions"][0],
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

    class WrongFunctionAdapter(FakeRepairAdapter):
        def generate(self, prompt, schema):
            self.calls.append(("generate", prompt))
            return GenerationResult(
                text='{"name":"book_flight","arguments":{"origin":"Boston","destination":"Paris"}}',
                latency_s=0.01,
            )

    adapter = WrongFunctionAdapter()
    result = run_repair(
        adapter=adapter,
        prompt="Weather in Boston on 2026-06-08",
        schema=two_function_schema,
        gold={"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
        method="full_regen",
        max_rounds=1,
        use_gold_feedback=False,
    )

    assert result.rounds == 0
    assert result.final_report.success is True
    assert [call[0] for call in adapter.calls] == ["generate"]
