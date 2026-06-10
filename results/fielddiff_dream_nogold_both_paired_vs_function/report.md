# Paired Analysis

Left method: `fielddiff_validator_remask`
Right method: `fielddiff_validator_remask`
Left predictions: `paper/DLM/results/fielddiff_dream_nogold_function_light/predictions.jsonl`
Right predictions: `paper/DLM/results/fielddiff_dream_nogold_grounded_light/predictions.jsonl`

## Overall

| metric | value |
| --- | ---: |
| cases | 50 |
| left_success | 8/50 (0.160000) |
| right_success | 20/50 (0.400000) |
| paired_diff_right_minus_left | 0.240000 |
| paired_bootstrap_95ci_low | 0.120000 |
| paired_bootstrap_95ci_high | 0.360000 |
| exact_mcnemar_pvalue | 0.000488281 |

## Paired Contingency

| outcome | count |
| --- | ---: |
| both_success | 8 |
| right_only | 12 |
| left_only | 0 |
| neither | 30 |

## Initial Error Breakdown

| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 6 | 3/6 (0.500000) | 3/6 (0.500000) | 0 | 0 | 3 | 3 |
| json_syntax | 3 | 1/3 (0.333333) | 1/3 (0.333333) | 0 | 0 | 1 | 2 |
| missing_required_arg | 2 | 1/2 (0.500000) | 1/2 (0.500000) | 0 | 0 | 1 | 1 |
| none | 32 | 0/32 (0.000000) | 12/32 (0.375000) | 12 | 0 | 0 | 20 |
| schema_error | 7 | 3/7 (0.428571) | 3/7 (0.428571) | 0 | 0 | 3 | 4 |

## Right Method Process Metrics

| metric | mean |
| --- | ---: |
| argument_f1 | 0.702476 |
| avg_frozen_fields_per_round | 0.826667 |
| avg_masked_fields_per_round | 0.920000 |
| duplicate_state_rate | 0.000000 |
| field_parse_success_rate | 0.720000 |
| latency_s | 6.584805 |
| successful_round_index | 0.842105 |

Case-level table: `paper/DLM/results/fielddiff_dream_nogold_both_paired_vs_function/case_pairs.csv`
