# Paired Analysis

Left method: `full_regen`
Right method: `fielddiff_validator_remask`
Left predictions: `paper/DLM/results/planv3_dream_repair_pool/predictions.jsonl`
Right predictions: `paper/DLM/results/fielddiff_dream_repair_pool/predictions.jsonl`

## Overall

| metric | value |
| --- | ---: |
| cases | 144 |
| left_success | 40/144 (0.277778) |
| right_success | 102/144 (0.708333) |
| paired_diff_right_minus_left | 0.430556 |
| paired_bootstrap_95ci_low | 0.340278 |
| paired_bootstrap_95ci_high | 0.520833 |
| exact_mcnemar_pvalue | 6.38773e-15 |

## Paired Contingency

| outcome | count |
| --- | ---: |
| both_success | 35 |
| right_only | 67 |
| left_only | 5 |
| neither | 37 |

## Initial Error Breakdown

| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 50 | 16/50 (0.320000) | 35/50 (0.700000) | 20 | 1 | 15 | 14 |
| json_syntax | 24 | 4/24 (0.166667) | 17/24 (0.708333) | 14 | 1 | 3 | 6 |
| missing_required_arg | 11 | 3/11 (0.272727) | 6/11 (0.545455) | 4 | 1 | 2 | 4 |
| schema_error | 15 | 3/15 (0.200000) | 10/15 (0.666667) | 7 | 0 | 3 | 5 |
| semantic_mismatch | 44 | 14/44 (0.318182) | 34/44 (0.772727) | 22 | 2 | 12 | 8 |

## Right Method Process Metrics

| metric | mean |
| --- | ---: |
| argument_f1 | 0.770023 |
| avg_frozen_fields_per_round | 0.814815 |
| avg_masked_fields_per_round | 1.317130 |
| duplicate_state_rate | 0.000000 |
| field_parse_success_rate | 0.900116 |
| latency_s | 10.548346 |
| successful_round_index | 1.843137 |

Case-level table: `paper/DLM/results/fielddiff_dream_paired_fullregen_vs_validator/case_pairs.csv`
