from toolremask.model_adapters import GenerationResult, ModelAdapter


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


def test_call_list_fielddiff_validator_repairs_missing_argument():
    from toolremask.call_list_fielddiff import run_call_list_fielddiff_repair

    adapter = ScriptedCompleteAdapter(["calls[0].arguments.date = tomorrow"])
    result = run_call_list_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo tomorrow and book a flight from SFO to JFK",
        schema=SCHEMA,
        gold={
            "calls": [
                {"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}},
                {"name": "book_flight", "arguments": {"origin": "SFO", "destination": "JFK"}},
            ]
        },
        method="call_list_fielddiff_validator",
        max_rounds=2,
        initial_text=(
            '{"calls":['
            '{"name":"get_weather","arguments":{"location":"Tokyo"}},'
            '{"name":"book_flight","arguments":{"origin":"SFO","destination":"JFK"}}'
            "]}"
        ),
    )

    assert result.final_report.success is True
    assert "calls[0].arguments.date = [MASK]" in adapter.prompts[0]
    assert result.history[1]["parsed_fields"] == ["calls[0].arguments.date"]


def test_call_list_fielddiff_lite_repairs_ungrounded_argument_without_gold_feedback():
    from toolremask.call_list_fielddiff import run_call_list_fielddiff_repair

    adapter = ScriptedCompleteAdapter(["calls[0].arguments.location = Tokyo"])
    result = run_call_list_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo tomorrow",
        schema=SCHEMA,
        gold={"calls": [{"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}}]},
        method="call_list_fielddiff_lite",
        max_rounds=1,
        initial_text='{"calls":[{"name":"get_weather","arguments":{"location":"Paris","date":"tomorrow"}}]}',
        use_gold_feedback=False,
    )

    assert result.final_report.success is True
    assert "calls[0].arguments.location = [MASK]" in adapter.prompts[0]
    assert result.history[1]["risk_selected_fields"] == ["calls[0].arguments.location"]


def test_call_list_full_regen_uses_call_list_generation_prompt():
    from toolremask.call_list_fielddiff import run_call_list_fielddiff_repair

    adapter = ScriptedCompleteAdapter(
        [
            '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}]}',
            '{"calls":[{"name":"get_weather","arguments":{"location":"Tokyo","date":"tomorrow"}}]}',
        ]
    )
    result = run_call_list_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo tomorrow",
        schema=SCHEMA,
        gold={"calls": [{"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}}]},
        method="call_list_full_regen",
        max_rounds=1,
    )

    assert result.final_report.success is True
    assert '"calls"' in adapter.prompts[0]
    assert '"calls"' in adapter.prompts[1]
    assert '{"name": "...", "arguments": {...}}' not in adapter.prompts[0]


def test_call_list_fielddiff_creates_argument_fields_after_repairing_name():
    from toolremask.call_list_fielddiff import run_call_list_fielddiff_repair

    adapter = ScriptedCompleteAdapter(
        [
            "calls[0].name = get_weather",
            "calls[0].arguments.location = Tokyo\ncalls[0].arguments.date = tomorrow",
        ]
    )
    result = run_call_list_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo tomorrow",
        schema=SCHEMA,
        gold={"calls": [{"name": "get_weather", "arguments": {"location": "Tokyo", "date": "tomorrow"}}]},
        method="call_list_fielddiff_validator",
        max_rounds=2,
        initial_text='{"calls":[{"name":"","arguments":{}}]}',
    )

    assert result.final_report.success is True
    assert result.history[1]["parsed_fields"] == ["calls[0].name"]
    assert result.history[2]["parsed_fields"] == ["calls[0].arguments.date", "calls[0].arguments.location"]
