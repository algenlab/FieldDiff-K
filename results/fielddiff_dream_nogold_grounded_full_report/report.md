# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 144 | 0.375000 | 0.375000 |
| fielddiff_no_remask | 144 | 0.152778 | 0.152778 |
| fielddiff_validator_remask | 144 | 0.375000 | 0.375000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 83 |
| missing_required_arg | 37 |
| none | 130 |
| schema_error | 7 |
| semantic_mismatch | 175 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 144 | 1.000000 | 0.951389 | 0.875000 | 0.586100 | 0.375000 | 0.375000 | 1.701389 | 8.268328 | 0.013889 | 0.298958 | 0.982639 | 0.345761 | 0.375000 |
| fielddiff_no_remask | 144 | 1.000000 | 0.791667 | 0.645833 | 0.324361 | 0.152778 | 0.152778 | 1.041667 | 5.132757 | 0.006944 | 0.298958 | 0.996528 | 0.201550 | 0.152778 |
| fielddiff_validator_remask | 144 | 1.000000 | 0.951389 | 0.875000 | 0.586100 | 0.375000 | 0.375000 | 1.701389 | 8.268203 | 0.013889 | 0.298958 | 0.982639 | 0.345761 | 0.375000 |
