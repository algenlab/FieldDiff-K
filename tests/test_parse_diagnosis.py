from toolremask.parse_diagnosis import categorize_parse_record


def test_categorize_parse_record_failure_modes():
    assert (
        categorize_parse_record(
            {
                "raw_completion": "",
                "requested_fields": ["arguments.location"],
                "parsed_fields": [],
                "parse_errors": {},
            }
        )
        == "empty_output"
    )
    assert (
        categorize_parse_record(
            {
                "raw_completion": "The location should be Tokyo.",
                "requested_fields": ["arguments.location"],
                "parsed_fields": [],
                "parse_errors": {},
            }
        )
        == "explanatory_text"
    )
    assert (
        categorize_parse_record(
            {
                "raw_completion": "arguments.city = Tokyo",
                "requested_fields": ["arguments.location"],
                "parsed_fields": [],
                "parse_errors": {},
            }
        )
        == "field_name_mismatch"
    )
    assert (
        categorize_parse_record(
            {
                "raw_completion": "arguments.count = many",
                "requested_fields": ["arguments.count"],
                "parsed_fields": [],
                "parse_errors": {"arguments.count": "invalid integer literal: many"},
            }
        )
        == "value_format_error"
    )
    assert (
        categorize_parse_record(
            {
                "raw_completion": '{"name":"get_weather","arguments":{"location":"Tokyo"}}',
                "requested_fields": ["arguments.location"],
                "parsed_fields": [],
                "parse_errors": {},
            }
        )
        == "json_or_tool_call_output"
    )
    assert (
        categorize_parse_record(
            {
                "raw_completion": '```json\n{"location":"Tokyo"}\n```',
                "requested_fields": ["arguments.location"],
                "parsed_fields": [],
                "parse_errors": {},
            }
        )
        == "json_or_tool_call_output"
    )
