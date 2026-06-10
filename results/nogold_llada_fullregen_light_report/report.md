# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| full_regen | 50 | 0.080000 | 0.080000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 5 |
| json_syntax | 1 |
| none | 4 |
| schema_error | 7 |
| semantic_mismatch | 33 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full_regen | 50 | 0.980000 | 0.840000 | 0.760000 | 0.361095 | 0.080000 | 0.080000 | 0.620000 | 4.074946 | 0.000000 | 0.431667 | 1.000000 | 0.039750 | 0.080000 |
