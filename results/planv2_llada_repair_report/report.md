# ToolRemask Experiment Report

## Method Summary

| method | cases | executable_accuracy | repair_success_rate |
| --- | ---: | ---: | ---: |
| confidence_remask | 121 | 0.000000 | 0.000000 |
| execution_remask | 121 | 0.107438 | 0.107438 |
| full_regen | 121 | 0.214876 | 0.214876 |
| json_repair | 121 | 0.000000 | 0.000000 |
| oracle_remask | 121 | 0.074380 | 0.074380 |
| parser_remask | 121 | 0.107438 | 0.107438 |
| random_remask | 121 | 0.000000 | 0.000000 |
| vanilla | 121 | 0.000000 | 0.000000 |

## Error Breakdown

| error_type | count |
| --- | ---: |
| function_selection_error | 448 |
| json_syntax | 3 |
| missing_required_arg | 17 |
| none | 61 |
| schema_error | 158 |
| semantic_mismatch | 281 |

## Full Metrics

| method | cases | json_validity | schema_validity | function_selection_accuracy | argument_f1 | executable_accuracy | repair_success_rate | average_rounds | average_latency_s | destructive_edit_rate | partial_correct_field_rate | field_preservation_rate | edit_locality | repair_success_failed_only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| confidence_remask | 121 | 1.000000 | 0.834711 | 0.173554 | 0.147166 | 0.000000 | 0.000000 | 2.000000 | 1.305457 | 0.148760 | 0.290083 | 0.801653 | 0.261095 | 0.000000 |
| execution_remask | 121 | 1.000000 | 0.785124 | 0.512397 | 0.260035 | 0.107438 | 0.107438 | 1.950413 | 1.213729 | 0.126722 | 0.290083 | 0.977273 | 0.421263 | 0.107438 |
| full_regen | 121 | 0.991736 | 0.834711 | 0.636364 | 0.382271 | 0.214876 | 0.214876 | 1.826446 | 11.386542 | 0.037190 | 0.290083 | 0.964187 | 0.125960 | 0.214876 |
| json_repair | 121 | 0.991736 | 0.801653 | 0.429752 | 0.212574 | 0.000000 | 0.000000 | 0.000000 | 0.000077 | 0.008264 | 0.290083 | 0.991736 | 0.004707 | 0.000000 |
| oracle_remask | 121 | 1.000000 | 0.917355 | 0.487603 | 0.237958 | 0.074380 | 0.074380 | 1.950413 | 1.174963 | 0.148760 | 0.290083 | 0.991736 | 0.446474 | 0.074380 |
| parser_remask | 121 | 1.000000 | 0.785124 | 0.512397 | 0.260035 | 0.107438 | 0.107438 | 1.950413 | 1.213981 | 0.126722 | 0.290083 | 0.977273 | 0.421263 | 0.107438 |
| random_remask | 121 | 1.000000 | 0.768595 | 0.008264 | 0.125344 | 0.000000 | 0.000000 | 2.000000 | 0.313864 | 0.165289 | 0.290083 | 0.837190 | 0.188734 | 0.000000 |
| vanilla | 121 | 0.991736 | 0.801653 | 0.429752 | 0.212574 | 0.000000 | 0.000000 | 0.000000 | 0.000028 | 0.008264 | 0.290083 | 0.991736 | 0.000000 | 0.000000 |
