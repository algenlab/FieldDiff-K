from toolremask.text_repair import (
    apply_text_remask,
    extract_first_json_object,
    extract_last_json_object,
    extract_partial_tool_call,
)
from toolremask.formal_repair import repair_json_tool_call
from toolremask.types import RepairSpan


def test_extract_first_json_object_ignores_surrounding_text():
    text = 'Sure.\n{"name":"get_weather","arguments":{"location":"Boston"}}\nDone.'

    assert extract_first_json_object(text) == '{"name":"get_weather","arguments":{"location":"Boston"}}'


def test_extract_last_json_object_skips_schema_json():
    text = 'schema: {"functions":[]}\nanswer: {"name":"get_weather","arguments":{}}'

    assert extract_last_json_object(text) == '{"name":"get_weather","arguments":{}}'


def test_apply_text_remask_replaces_value_span_with_mask_tokens():
    output = '{"name":"get_weather","arguments":{"location":"Boston","date":"2026-06-07"}}'
    start = output.index("2026-06-07")
    end = start + len("2026-06-07")

    masked = apply_text_remask(output, [RepairSpan(start, end, "arg:date")], mask_token="<|mdm_mask|>")

    assert "2026-06-07" not in masked
    assert '"date":"' in masked
    assert "<|mdm_mask|>" in masked


def test_apply_text_remask_inserts_missing_argument_template():
    output = '{"name":"get_weather","arguments":{"location":"Boston"}}'
    insertion = output.rindex("}")

    masked = apply_text_remask(output, [RepairSpan(insertion, insertion, "insert_arg:date")], mask_token="<|mdm_mask|>")

    assert '"date":"' in masked
    assert masked.count("<|mdm_mask|>") >= 4


def test_apply_text_remask_inserts_typed_numeric_argument_without_quotes():
    output = '{"name":"math.lcm","arguments":{"num2":12}}'
    insertion = output.rindex("}")

    masked = apply_text_remask(
        output,
        [RepairSpan(insertion, insertion, "insert_arg:num1:integer")],
        mask_token="<|mdm_mask|>",
    )

    assert '"num1":<|mdm_mask|>' in masked
    assert '"num1":"<|mdm_mask|>' not in masked


def test_apply_text_remask_deletes_full_argument_pair():
    output = '{"name":"math.lcm","arguments":{"num":18,"num2":12}}'
    start = output.index('"num":')
    end = output.index(',"num2"')

    masked = apply_text_remask(output, [RepairSpan(start, end, "delete_arg:num")], mask_token="<|mdm_mask|>")

    assert masked == '{"name":"math.lcm","arguments":{"num2":12}}'


def test_extract_partial_tool_call_prefers_partial_over_schema_json():
    text = (
        'Tool schema:\n{"functions":[{"name":"bad_schema"}]}\n'
        'Partial tool call:\n{"name":"get_weather","arguments":{"location":"Boston"}}\n'
    )

    assert extract_partial_tool_call(text) == '{"name":"get_weather","arguments":{"location":"Boston"}}'


def test_repair_json_tool_call_extracts_tool_call_payload():
    text = '<tool_call>\n{"name":"get_weather","arguments":{"location":"Boston"}}\n</tool_call>'

    repaired = repair_json_tool_call(text)

    assert repaired == '{"name":"get_weather","arguments":{"location":"Boston"}}'


def test_repair_json_tool_call_removes_trailing_comma():
    text = '{"name":"get_weather","arguments":{"location":"Boston",}}'

    repaired = repair_json_tool_call(text)

    assert repaired == '{"name":"get_weather","arguments":{"location":"Boston"}}'
