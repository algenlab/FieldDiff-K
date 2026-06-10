# FieldDiff Parse Failure Diagnosis

Predictions: `results/fielddiff_llada_nogold_grounded_diag_light/predictions.jsonl`
Method: `fielddiff_validator_remask`

## Overall

| metric | value |
| --- | ---: |
| cases | 50 |
| repair_success | 5/50 (0.100000) |
| parse_records | 74 |
| parse_failed_records | 34 |
| cases_with_parse_failure | 15 |
| requested_fields | 116 |
| parsed_fields | 60 |
| row_mean_field_parse_success_rate | 0.312167 |
| global_field_parse_success_rate | 0.517241 |

## Failure Categories

| category | count | interpretation |
| --- | ---: | --- |
| json_or_tool_call_output | 25 | 输出 JSON/full tool call，说明 prompt 对 field table 约束不够强。 |
| value_format_error | 9 | 字段名对上了，但 value 不能按 schema 类型解析。 |

## Examples

| category | case_id | round | requested | parsed | raw_completion |
| --- | --- | ---: | --- | --- | --- |
| json_or_tool_call_output | multiple_5 | 2 | arguments.coordinates; arguments.date |  | ```json { "coordinates": (46.603354, 1.8883340), "date": "2019-12-13" } ```: |
| json_or_tool_call_output | multiple_5 | 3 | arguments.coordinates; arguments.date |  | ```json { "coordinates": (46.603354, 1.8883340), "date": "2019-12-13" } ```: |
| value_format_error | multiple_7 | 2 | arguments.duration |  | ```json arguments.duration = 10; ``` |
| value_format_error | multiple_7 | 3 | arguments.duration |  | ```json arguments.duration = 10; ``` |
| json_or_tool_call_output | multiple_8 | 1 | arguments.budget |  | { "min": 300000, "max": 400000 } |
| value_format_error | multiple_23 | 2 | arguments.player_name; arguments.stats_fields | arguments.player_name | ```json arguments.player_name = "LeBron James"; arguments.stats_fields = ["points_per_game", "assists", "minutes_per_game"]; ``` |

CSV: `parse_failure_rounds.csv`
