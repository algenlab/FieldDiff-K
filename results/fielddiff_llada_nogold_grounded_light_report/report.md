# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 50 | 0.100000 | 0.100000 |
| fielddiff_no_remask | 50 | 0.000000 | 0.000000 |
| fielddiff_validator_remask | 50 | 0.100000 | 0.100000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 14 |
| missing_required_arg | 15 |
| none | 10 |
| schema_error | 3 |
| semantic_mismatch | 108 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 50 | 1.000000 | 0.900000 | 0.940000 | 0.385762 | 0.100000 | 0.100000 | 1.480000 | 6.994523 | 0.000000 | 0.431667 | 1.000000 | 0.188183 | 0.100000 |
| fielddiff_no_remask | 50 | 1.000000 | 0.840000 | 0.840000 | 0.289095 | 0.000000 | 0.000000 | 0.980000 | 4.824025 | 0.000000 | 0.431667 | 1.000000 | 0.157881 | 0.000000 |
| fielddiff_validator_remask | 50 | 1.000000 | 0.900000 | 0.940000 | 0.385762 | 0.100000 | 0.100000 | 1.480000 | 6.995941 | 0.000000 | 0.431667 | 1.000000 | 0.188183 | 0.100000 |
