# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 50 | 0.160000 | 0.160000 |
| fielddiff_no_remask | 50 | 0.120000 | 0.120000 |
| fielddiff_validator_remask | 50 | 0.160000 | 0.160000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 7 |
| missing_required_arg | 5 |
| none | 22 |
| schema_error | 1 |
| semantic_mismatch | 115 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 50 | 1.000000 | 0.980000 | 0.980000 | 0.614476 | 0.160000 | 0.160000 | 0.540000 | 2.605119 | 0.000000 | 0.587000 | 1.000000 | 0.083402 | 0.160000 |
| fielddiff_no_remask | 50 | 1.000000 | 0.920000 | 0.900000 | 0.528000 | 0.120000 | 0.120000 | 0.360000 | 1.877431 | 0.000000 | 0.587000 | 1.000000 | 0.048560 | 0.120000 |
| fielddiff_validator_remask | 50 | 1.000000 | 0.980000 | 0.980000 | 0.614476 | 0.160000 | 0.160000 | 0.540000 | 2.605221 | 0.000000 | 0.587000 | 1.000000 | 0.083402 | 0.160000 |
