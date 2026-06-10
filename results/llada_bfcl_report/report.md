# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| execution_remask | 15 | 0.733333 | 0.733333 |
| full_regen | 15 | 0.666667 | 0.666667 |
| parser_remask | 15 | 0.733333 | 0.733333 |
| random_remask | 15 | 0.666667 | 0.666667 |
| vanilla | 15 | 0.666667 | 0.666667 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 11 |
| none | 52 |
| semantic_mismatch | 12 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| execution_remask | 15 | 1.000000 | 1.000000 | 0.866667 | 0.820000 | 0.733333 | 0.733333 | 0.600000 | 5.515332 | 0.000000 |
| full_regen | 15 | 1.000000 | 1.000000 | 0.933333 | 0.744444 | 0.666667 | 0.666667 | 0.666667 | 8.815088 | 0.033333 |
| parser_remask | 15 | 1.000000 | 1.000000 | 0.866667 | 0.820000 | 0.733333 | 0.733333 | 0.600000 | 5.515962 | 0.000000 |
| random_remask | 15 | 1.000000 | 1.000000 | 0.666667 | 0.764444 | 0.666667 | 0.666667 | 0.666667 | 5.441735 | 0.000000 |
| vanilla | 15 | 1.000000 | 1.000000 | 0.933333 | 0.764444 | 0.666667 | 0.666667 | 0.000000 | 5.885526 | 0.000000 |
