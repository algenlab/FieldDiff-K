# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| execution_remask | 3 | 1.000000 | 1.000000 |
| full_regen | 3 | 1.000000 | 1.000000 |
| parser_remask | 3 | 1.000000 | 1.000000 |
| random_remask | 3 | 0.000000 | 0.000000 |
| vanilla | 3 | 0.000000 | 0.000000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 2 |
| missing_required_arg | 2 |
| none | 9 |
| semantic_mismatch | 2 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| execution_remask | 3 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0.002000 | 0.000000 |
| full_regen | 3 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0.002000 | 0.000000 |
| parser_remask | 3 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0.002000 | 0.000000 |
| random_remask | 3 | 1.000000 | 0.666667 | 0.666667 | 0.388889 | 0.000000 | 0.000000 | 2.000000 | 0.003000 | 0.333333 |
| vanilla | 3 | 1.000000 | 0.666667 | 0.666667 | 0.388889 | 0.000000 | 0.000000 | 0.000000 | 0.001000 | 0.000000 |
