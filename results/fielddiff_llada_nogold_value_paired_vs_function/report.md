# Paired Analysis

Left method: `fielddiff_validator_remask`
Right method: `fielddiff_validator_remask`
Left predictions: `paper/DLM/results/fielddiff_llada_nogold_function_light/predictions.jsonl`
Right predictions: `paper/DLM/results/fielddiff_llada_nogold_value_light/predictions.jsonl`

## Overall

| metric | value |
| --- | ---: |
| cases | 50 |
| left_success | 5/50 (0.100000) |
| right_success | 4/50 (0.080000) |
| paired_diff_right_minus_left | -0.020000 |
| paired_bootstrap_95ci_low | -0.060000 |
| paired_bootstrap_95ci_high | 0.000000 |
| exact_mcnemar_pvalue | 1 |

## Paired Contingency

| outcome | count |
| --- | ---: |
| both_success | 4 |
| right_only | 0 |
| left_only | 1 |
| neither | 45 |

## Initial Error Breakdown

| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 5 | 3/5 (0.600000) | 3/5 (0.600000) | 0 | 0 | 3 | 2 |
| json_syntax | 1 | 0/1 (0.000000) | 0/1 (0.000000) | 0 | 0 | 0 | 1 |
| none | 37 | 1/37 (0.027027) | 0/37 (0.000000) | 0 | 1 | 0 | 36 |
| schema_error | 7 | 1/7 (0.142857) | 1/7 (0.142857) | 0 | 0 | 1 | 6 |

## Right Method Process Metrics

| metric | mean |
| --- | ---: |
| argument_f1 | 0.365762 |
| avg_frozen_fields_per_round | 0.540000 |
| avg_masked_fields_per_round | 0.800000 |
| duplicate_state_rate | 0.000000 |
| field_parse_success_rate | 0.265500 |
| latency_s | 6.901930 |
| successful_round_index | 0.451613 |

Case-level table: `paper/DLM/results/fielddiff_llada_nogold_value_paired_vs_function/case_pairs.csv`
