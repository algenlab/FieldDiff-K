# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| fielddiff_k | 50 | 0.080000 | 0.080000 |
| fielddiff_no_remask | 50 | 0.000000 | 0.000000 |
| fielddiff_validator_remask | 50 | 0.080000 | 0.080000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 19 |
| missing_required_arg | 15 |
| none | 8 |
| schema_error | 3 |
| semantic_mismatch | 105 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fielddiff_k | 50 | 1.000000 | 0.900000 | 0.900000 | 0.367762 | 0.080000 | 0.080000 | 0.660000 | 3.040063 | 0.000000 | 0.431667 | 1.000000 | 0.123716 | 0.080000 |
| fielddiff_no_remask | 50 | 1.000000 | 0.840000 | 0.820000 | 0.291095 | 0.000000 | 0.000000 | 0.260000 | 1.347454 | 0.000000 | 0.431667 | 1.000000 | 0.103112 | 0.000000 |
| fielddiff_validator_remask | 50 | 1.000000 | 0.900000 | 0.900000 | 0.367762 | 0.080000 | 0.080000 | 0.660000 | 3.040129 | 0.000000 | 0.431667 | 1.000000 | 0.123716 | 0.080000 |
