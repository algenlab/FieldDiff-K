# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 144 | 0.708333 | 0.708333 |
| fielddiff_no_remask | 144 | 0.284722 | 0.284722 |
| fielddiff_validator_remask | 144 | 0.708333 | 0.708333 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 25 |
| missing_required_arg | 73 |
| none | 245 |
| schema_error | 8 |
| semantic_mismatch | 81 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 144 | 1.000000 | 0.930556 | 0.965278 | 0.770023 | 0.708333 | 0.708333 | 2.180556 | 10.548459 | 0.000000 | 0.298958 | 1.000000 | 0.369960 | 0.708333 |
| fielddiff_no_remask | 144 | 1.000000 | 0.576389 | 0.854167 | 0.394792 | 0.284722 | 0.284722 | 1.000000 | 4.885479 | 0.000000 | 0.298958 | 1.000000 | 0.366057 | 0.284722 |
| fielddiff_validator_remask | 144 | 1.000000 | 0.930556 | 0.965278 | 0.770023 | 0.708333 | 0.708333 | 2.180556 | 10.548346 | 0.000000 | 0.298958 | 1.000000 | 0.369960 | 0.708333 |
