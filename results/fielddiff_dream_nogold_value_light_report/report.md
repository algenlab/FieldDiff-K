# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 0.400000 | 0.400000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 1 |
| missing_required_arg | 1 |
| none | 20 |
| semantic_mismatch | 28 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 1.000000 | 0.980000 | 0.980000 | 0.717143 | 0.400000 | 0.400000 | 1.320000 | 6.610434 | 0.000000 | 0.587000 | 1.000000 | 0.130691 | 0.400000 |
