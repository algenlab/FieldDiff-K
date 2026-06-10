# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| full_regen | 50 | 0.100000 | 0.100000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 3 |
| json_syntax | 2 |
| missing_required_arg | 2 |
| none | 5 |
| schema_error | 1 |
| semantic_mismatch | 37 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full_regen | 50 | 0.960000 | 0.900000 | 0.880000 | 0.541333 | 0.100000 | 0.100000 | 0.640000 | 4.232990 | 0.050000 | 0.587000 | 0.983333 | 0.073675 | 0.100000 |
