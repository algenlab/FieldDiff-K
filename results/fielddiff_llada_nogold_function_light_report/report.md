# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 0.100000 | 0.100000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 3 |
| missing_required_arg | 4 |
| none | 5 |
| schema_error | 1 |
| semantic_mismatch | 37 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 1.000000 | 0.900000 | 0.940000 | 0.387762 | 0.100000 | 0.100000 | 0.780000 | 3.819895 | 0.000000 | 0.431667 | 1.000000 | 0.134645 | 0.100000 |
