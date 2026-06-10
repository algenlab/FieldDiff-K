# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 0.080000 | 0.080000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 5 |
| missing_required_arg | 4 |
| none | 4 |
| schema_error | 1 |
| semantic_mismatch | 36 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_validator_remask | 50 | 1.000000 | 0.900000 | 0.900000 | 0.365762 | 0.080000 | 0.080000 | 1.420000 | 6.901930 | 0.000000 | 0.431667 | 1.000000 | 0.177254 | 0.080000 |
