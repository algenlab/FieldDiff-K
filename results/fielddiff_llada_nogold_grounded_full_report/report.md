# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 121 | 0.165289 | 0.165289 |
| fielddiff_no_remask | 121 | 0.016529 | 0.016529 |
| fielddiff_validator_remask | 121 | 0.165289 | 0.165289 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 104 |
| missing_required_arg | 30 |
| none | 42 |
| schema_error | 12 |
| semantic_mismatch | 175 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 121 | 1.000000 | 0.900826 | 0.768595 | 0.384750 | 0.165289 | 0.165289 | 1.471074 | 6.854492 | 0.008264 | 0.290083 | 0.991736 | 0.206061 | 0.165289 |
| fielddiff_no_remask | 121 | 1.000000 | 0.851240 | 0.578512 | 0.220838 | 0.016529 | 0.016529 | 0.892562 | 4.287122 | 0.008264 | 0.290083 | 0.991736 | 0.138541 | 0.016529 |
| fielddiff_validator_remask | 121 | 1.000000 | 0.900826 | 0.768595 | 0.384750 | 0.165289 | 0.165289 | 1.471074 | 6.854681 | 0.008264 | 0.290083 | 0.991736 | 0.206061 | 0.165289 |
