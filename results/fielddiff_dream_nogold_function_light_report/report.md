# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 0.160000 | 0.160000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 1 |
| missing_required_arg | 1 |
| none | 8 |
| semantic_mismatch | 40 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 1.000000 | 0.980000 | 0.980000 | 0.601143 | 0.160000 | 0.160000 | 0.600000 | 3.118899 | 0.020000 | 0.587000 | 0.980000 | 0.092736 | 0.160000 |
