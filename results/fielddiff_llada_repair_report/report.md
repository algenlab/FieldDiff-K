# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 121 | 0.347107 | 0.347107 |
| fielddiff_no_remask | 121 | 0.090909 | 0.090909 |
| fielddiff_validator_remask | 121 | 0.347107 | 0.347107 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 46 |
| missing_required_arg | 60 |
| none | 95 |
| schema_error | 12 |
| semantic_mismatch | 150 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 121 | 1.000000 | 0.818182 | 0.983471 | 0.511295 | 0.347107 | 0.347107 | 2.719008 | 12.620231 | 0.000000 | 0.290083 | 1.000000 | 0.319130 | 0.347107 |
| fielddiff_no_remask | 121 | 1.000000 | 0.768595 | 0.628099 | 0.258717 | 0.090909 | 0.090909 | 1.000000 | 4.688005 | 0.008264 | 0.290083 | 0.991736 | 0.254124 | 0.090909 |
| fielddiff_validator_remask | 121 | 1.000000 | 0.818182 | 0.983471 | 0.511295 | 0.347107 | 0.347107 | 2.719008 | 12.620631 | 0.000000 | 0.290083 | 1.000000 | 0.319130 | 0.347107 |
