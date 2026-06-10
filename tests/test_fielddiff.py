from toolremask.offline_adapter import OfflineReplayAdapter
from toolremask.model_adapters import GenerationResult, ModelAdapter
from toolremask.types import ErrorType


class ScriptedCompleteAdapter(ModelAdapter):
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return GenerationResult(text=self.outputs.pop(0), latency_s=0.01)

    def generate(self, prompt, schema):
        return self.complete(prompt)

    def full_regenerate(self, prompt, schema, feedback, previous):
        return self.complete(prompt)

    def infill(self, prompt, schema, previous, spans, feedback):
        return self.complete(prompt)


SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {"location": {"type": "string"}, "date": {"type": "string"}, "units": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        {
            "name": "book_flight",
            "parameters": {
                "type": "object",
                "required": ["origin", "destination"],
                "properties": {"origin": {"type": "string"}, "destination": {"type": "string"}},
                "additionalProperties": False,
            },
        },
    ]
}


def test_offline_adapter_complete_returns_method_output():
    adapter = OfflineReplayAdapter(
        {"fielddiff_validator_remask": "arguments.date = 2026-06-10"},
        method="fielddiff_validator_remask",
    )

    result = adapter.complete("field prompt")

    assert result.text == "arguments.date = 2026-06-10"


def test_fielddiff_uses_function_phase_before_argument_repair():
    from toolremask.fielddiff import run_fielddiff_repair

    adapter = ScriptedCompleteAdapter(["1. function = get_weather", "arguments.date = 2026-06-10"])
    result = run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=3,
        initial_text='{"name":"bad","arguments":{"location":"Tokyo"}}',
    )

    assert result.final_report.success is True
    assert "Select the top" in adapter.prompts[0]
    assert "Selected tool:" in adapter.prompts[1]
    assert result.history[-1]["field_metrics"]["successful_round_index"] == 2


def test_fielddiff_process_metrics_record_parse_and_masks():
    from toolremask.fielddiff import run_fielddiff_repair

    adapter = ScriptedCompleteAdapter(["arguments.date = 2026-06-10\narguments.units = metric"])
    result = run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=2,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
    )

    metrics = result.history[-1]["field_metrics"]
    assert metrics["field_parse_success_rate"] == 1.0
    assert metrics["avg_masked_fields_per_round"] >= 1.0
    assert metrics["avg_frozen_fields_per_round"] >= 1.0
    assert metrics["duplicate_state_rate"] == 0.0
    assert result.history[1]["raw_completion"] == "arguments.date = 2026-06-10\narguments.units = metric"
    assert result.history[1]["parsed_fields"] == ["arguments.date"]
    assert result.history[1]["parse_errors"] == {}


def test_repair_loop_dispatches_fielddiff_method():
    from toolremask.repair_loop import run_repair

    adapter = ScriptedCompleteAdapter(["arguments.date = 2026-06-10"])
    result = run_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=2,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
    )

    assert result.final_report.error_type == ErrorType.NONE


def test_fielddiff_no_gold_feedback_does_not_score_with_gold(monkeypatch):
    from toolremask import fielddiff

    seen_gold_values = []
    original_score_report = fielddiff._score_report

    def tracking_score_report(report, text, gold):
        seen_gold_values.append(gold)
        return original_score_report(report, text, gold)

    monkeypatch.setattr(fielddiff, "_score_report", tracking_score_report)
    adapter = ScriptedCompleteAdapter(["1. function = get_weather"])

    fielddiff.run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=1,
        initial_text='{"name":"bad","arguments":{"location":"Tokyo"}}',
        use_gold_feedback=False,
    )

    assert seen_gold_values
    assert all(value is None for value in seen_gold_values)


def test_fielddiff_no_gold_grounding_repairs_schema_valid_argument():
    from toolremask.fielddiff import run_fielddiff_repair

    adapter = ScriptedCompleteAdapter(["arguments.location = Tokyo"])
    result = run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=1,
        initial_text='{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}',
        use_gold_feedback=False,
    )

    assert result.rounds == 1
    assert "arguments.location = [MASK]" in adapter.prompts[0]
    assert '"location":"Tokyo"' in result.final_text


def test_fielddiff_no_gold_grounding_mode_off_stops_on_schema_valid_call():
    from toolremask.fielddiff import run_fielddiff_repair

    adapter = ScriptedCompleteAdapter(["arguments.location = Tokyo"])
    result = run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=1,
        initial_text='{"name":"get_weather","arguments":{"location":"Paris","date":"2026-06-10"}}',
        use_gold_feedback=False,
        nogold_grounding_mode="off",
    )

    assert result.rounds == 0
    assert adapter.prompts == []
