# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| execution_remask | 10 | 0.900000 | 0.900000 |
| full_regen | 10 | 1.000000 | 1.000000 |
| parser_remask | 10 | 0.900000 | 0.900000 |
| random_remask | 10 | 0.900000 | 0.900000 |
| vanilla | 10 | 0.900000 | 0.900000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 4 |
| none | 46 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| execution_remask | 10 | 1.000000 | 1.000000 | 0.900000 | 0.900000 | 0.900000 | 0.900000 | 0.200000 | 5.935992 | 0.100000 |
| full_regen | 10 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0.100000 | 6.438165 | 0.000000 |
| parser_remask | 10 | 1.000000 | 1.000000 | 0.900000 | 0.900000 | 0.900000 | 0.900000 | 0.200000 | 5.935366 | 0.100000 |
| random_remask | 10 | 1.000000 | 1.000000 | 0.900000 | 1.000000 | 0.900000 | 0.900000 | 0.200000 | 5.797692 | 0.000000 |
| vanilla | 10 | 1.000000 | 1.000000 | 0.900000 | 1.000000 | 0.900000 | 0.900000 | 0.000000 | 6.449957 | 0.000000 |
