# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 50 | 0.400000 | 0.400000 |
| fielddiff_no_remask | 50 | 0.360000 | 0.360000 |
| fielddiff_validator_remask | 50 | 0.400000 | 0.400000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 6 |
| missing_required_arg | 5 |
| none | 58 |
| schema_error | 1 |
| semantic_mismatch | 80 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 50 | 1.000000 | 0.980000 | 0.980000 | 0.702476 | 0.400000 | 0.400000 | 1.360000 | 6.584803 | 0.020000 | 0.587000 | 0.980000 | 0.134691 | 0.400000 |
| fielddiff_no_remask | 50 | 1.000000 | 0.920000 | 0.920000 | 0.629333 | 0.360000 | 0.360000 | 1.140000 | 5.671058 | 0.000000 | 0.587000 | 1.000000 | 0.090960 | 0.360000 |
| fielddiff_validator_remask | 50 | 1.000000 | 0.980000 | 0.980000 | 0.702476 | 0.400000 | 0.400000 | 1.360000 | 6.584805 | 0.020000 | 0.587000 | 0.980000 | 0.134691 | 0.400000 |
