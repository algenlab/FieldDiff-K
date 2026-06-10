# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| confidence_remask | 144 | 0.041667 | 0.041667 |
| execution_remask | 144 | 0.069444 | 0.069444 |
| full_regen | 144 | 0.277778 | 0.277778 |
| json_repair | 144 | 0.000000 | 0.000000 |
| oracle_remask | 144 | 0.090278 | 0.090278 |
| parser_remask | 144 | 0.069444 | 0.069444 |
| random_remask | 144 | 0.000000 | 0.000000 |
| vanilla | 144 | 0.000000 | 0.000000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 546 |
| json_syntax | 60 |
| missing_required_arg | 62 |
| none | 79 |
| schema_error | 129 |
| semantic_mismatch | 276 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| confidence_remask | 144 | 1.000000 | 0.854167 | 0.229167 | 0.171462 | 0.041667 | 0.041667 | 1.958333 | 0.930517 | 0.160301 | 0.298958 | 0.913542 | 0.390379 | 0.041667 |
| execution_remask | 144 | 1.000000 | 0.819444 | 0.500000 | 0.237318 | 0.069444 | 0.069444 | 1.937500 | 0.816907 | 0.086806 | 0.298958 | 0.987269 | 0.520207 | 0.069444 |
| full_regen | 144 | 0.916667 | 0.750000 | 0.736111 | 0.460400 | 0.277778 | 0.277778 | 1.756944 | 10.907766 | 0.071759 | 0.298958 | 0.983218 | 0.324593 | 0.277778 |
| json_repair | 144 | 0.833333 | 0.652778 | 0.430556 | 0.231041 | 0.000000 | 0.000000 | 0.000000 | 0.000065 | 0.000000 | 0.298958 | 1.000000 | 0.010666 | 0.000000 |
| oracle_remask | 144 | 1.000000 | 0.805556 | 0.472222 | 0.248771 | 0.090278 | 0.090278 | 1.909722 | 0.991188 | 0.118056 | 0.298958 | 0.989583 | 0.406022 | 0.090278 |
| parser_remask | 144 | 1.000000 | 0.819444 | 0.500000 | 0.237318 | 0.069444 | 0.069444 | 1.937500 | 0.817187 | 0.086806 | 0.298958 | 0.987269 | 0.520207 | 0.069444 |
| random_remask | 144 | 1.000000 | 0.902778 | 0.000000 | 0.154778 | 0.000000 | 0.000000 | 2.000000 | 0.308303 | 0.151620 | 0.298958 | 0.857060 | 0.409896 | 0.000000 |
| vanilla | 144 | 0.833333 | 0.652778 | 0.430556 | 0.231041 | 0.000000 | 0.000000 | 0.000000 | 0.000024 | 0.000000 | 0.298958 | 1.000000 | 0.000000 | 0.000000 |
