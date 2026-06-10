from toolremask.span_selection import select_oracle_spans, select_oracle_spans_v2, select_spans_to_remask, select_spans_to_remask_v2
from toolremask.types import ErrorType, RepairSpan, ValidationReport


OUTPUT = '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-07"}}'


def report(error_type, **kwargs):
    feedback = kwargs.pop("feedback", "feedback")
    return ValidationReport(
        success=False,
        error_type=error_type,
        feedback=feedback,
        spans=kwargs.pop("spans", []),
        **kwargs,
    )


def test_function_selection_masks_function_name_and_arguments():
    spans = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.FUNCTION_SELECTION, spans=[RepairSpan(9, 20, "function_name")]),
        policy="parser",
    )

    assert [span.label for span in spans] == ["function_name", "arguments"]


def test_missing_required_arg_inserts_argument_slot_span():
    spans = select_spans_to_remask(
        '{"name":"get_weather","arguments":{"location":"Boston"}}',
        report(ErrorType.MISSING_REQUIRED_ARG, missing_args=["date"]),
        policy="parser",
    )

    assert spans[0].label == "insert_arg:date"
    assert spans[0].start == spans[0].end


def test_schema_error_masks_invalid_argument_value():
    spans = select_spans_to_remask(
        '{"name":"get_weather","arguments":{"location":"Boston","date":20260608}}',
        report(ErrorType.SCHEMA, invalid_args=["date"]),
        policy="parser",
    )

    assert len(spans) == 1
    assert spans[0].label == "arg:date"
    assert OUTPUT[0:0] == ""


def test_execution_error_masks_value_mentioned_in_feedback():
    spans = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.EXECUTION, feedback="invalid date 2026-06-07"),
        policy="execution",
    )

    assert len(spans) == 1
    assert spans[0].label == "execution_value"
    assert OUTPUT[spans[0].start : spans[0].end] == "2026-06-07"


def test_semantic_error_masks_mismatched_arguments():
    spans = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.SEMANTIC_MISMATCH, mismatched_args=["date"]),
        policy="parser",
    )

    assert len(spans) == 1
    assert spans[0].label == "arg:date"
    assert OUTPUT[spans[0].start : spans[0].end] == "2026-06-07"


def test_random_policy_is_deterministic_for_seed():
    first = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.SEMANTIC_MISMATCH, mismatched_args=["date"]),
        policy="random",
        random_seed=7,
        random_span_count=2,
        random_span_width=5,
    )
    second = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.SEMANTIC_MISMATCH, mismatched_args=["date"]),
        policy="random",
        random_seed=7,
        random_span_count=2,
        random_span_width=5,
    )

    assert first == second
    assert len(first) == 2


def test_confidence_policy_uses_trace_low_confidence_spans_without_feedback():
    spans = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.SEMANTIC_MISMATCH, mismatched_args=["date"]),
        policy="confidence",
        trace={"low_confidence_spans": [{"start": 9, "end": 20, "label": "low_confidence"}]},
    )

    assert spans == [RepairSpan(9, 20, "low_confidence")]


def test_confidence_policy_falls_back_to_json_value_spans():
    spans = select_spans_to_remask(
        OUTPUT,
        report(ErrorType.SEMANTIC_MISMATCH, mismatched_args=["date"]),
        policy="confidence",
    )

    assert spans
    assert all(span.label.startswith("confidence") for span in spans)


def test_oracle_spans_mask_wrong_function_and_arguments():
    spans = select_oracle_spans(
        '{"name":"bad_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        {"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
    )

    assert [span.label for span in spans] == ["function_name", "arguments"]


def test_oracle_v2_masks_wrong_function_name_only():
    spans = select_oracle_spans_v2(
        '{"name":"bad_weather","arguments":{"location":"Boston","date":"2026-06-08"}}',
        {"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
    )

    assert [span.label for span in spans] == ["function_name"]


def test_oracle_spans_mask_mismatched_argument_value():
    spans = select_oracle_spans(
        OUTPUT,
        {"name": "get_weather", "arguments": {"location": "Boston", "date": "2026-06-08"}},
    )

    assert len(spans) == 1
    assert spans[0].label == "oracle_arg:date"
    assert OUTPUT[spans[0].start : spans[0].end] == "2026-06-07"


def test_oracle_v2_deletes_extra_argument_pair():
    output = '{"name":"math.lcm","arguments":{"num":18,"num2":12}}'

    spans = select_oracle_spans_v2(
        output,
        {"name": "math.lcm", "arguments": {"num2": 12}},
    )

    assert len(spans) == 1
    assert spans[0].label == "delete_arg:num"
    assert output[spans[0].start : spans[0].end] == '"num":18,'


def test_v2_missing_required_arg_uses_schema_type_in_label():
    schema = {
        "functions": [
            {
                "name": "math.lcm",
                "parameters": {
                    "properties": {"num1": {"type": "integer"}, "num2": {"type": "integer"}},
                    "required": ["num1", "num2"],
                    "type": "object",
                },
            }
        ]
    }
    spans = select_spans_to_remask_v2(
        '{"name":"math.lcm","arguments":{"num2":12}}',
        report(ErrorType.MISSING_REQUIRED_ARG, missing_args=["num1"]),
        policy="parser",
        schema=schema,
    )

    assert spans[0].label == "insert_arg:num1:integer"
