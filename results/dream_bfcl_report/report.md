# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| execution_remask | 15 | 0.666667 | 0.666667 |
| full_regen | 15 | 0.733333 | 0.733333 |
| parser_remask | 15 | 0.666667 | 0.666667 |
| random_remask | 15 | 0.600000 | 0.600000 |
| vanilla | 15 | 0.600000 | 0.600000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 17 |
| json_syntax | 3 |
| missing_required_arg | 1 |
| none | 49 |
| schema_error | 3 |
| semantic_mismatch | 2 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| execution_remask | 15 | 1.000000 | 0.933333 | 0.733333 | 0.666667 | 0.666667 | 0.666667 | 0.733333 | 5.744212 | 0.133333 |
| full_regen | 15 | 0.933333 | 0.866667 | 0.866667 | 0.777778 | 0.733333 | 0.733333 | 0.666667 | 9.254181 | 0.033333 |
| parser_remask | 15 | 1.000000 | 0.933333 | 0.733333 | 0.666667 | 0.666667 | 0.666667 | 0.733333 | 5.744269 | 0.133333 |
| random_remask | 15 | 1.000000 | 1.000000 | 0.600000 | 0.711111 | 0.600000 | 0.600000 | 0.800000 | 5.647572 | 0.066667 |
| vanilla | 15 | 0.866667 | 0.800000 | 0.733333 | 0.764444 | 0.600000 | 0.600000 | 0.000000 | 6.035875 | 0.000000 |
