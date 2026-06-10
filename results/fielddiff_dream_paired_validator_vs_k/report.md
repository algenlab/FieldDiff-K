# Paired Analysis

Left method: `fielddiff_validator_remask`
Right method: `fielddiff_k`
Left predictions: `paper/DLM/results/fielddiff_dream_repair_pool/predictions.jsonl`
Right predictions: `paper/DLM/results/fielddiff_dream_repair_pool/predictions.jsonl`

## Overall

| metric | value |
| --- | ---: |
| cases | 144 |
| left_success | 102/144 (0.708333) |
| right_success | 102/144 (0.708333) |
| paired_diff_right_minus_left | 0.000000 |
| paired_bootstrap_95ci_low | 0.000000 |
| paired_bootstrap_95ci_high | 0.000000 |
| exact_mcnemar_pvalue | 1 |

## Paired Contingency

| outcome | count |
| --- | ---: |
| both_success | 102 |
| right_only | 0 |
| left_only | 0 |
| neither | 42 |

## Initial Error Breakdown

| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 50 | 35/50 (0.700000) | 35/50 (0.700000) | 0 | 0 | 35 | 15 |
| json_syntax | 24 | 17/24 (0.708333) | 17/24 (0.708333) | 0 | 0 | 17 | 7 |
| missing_required_arg | 11 | 6/11 (0.545455) | 6/11 (0.545455) | 0 | 0 | 6 | 5 |
| schema_error | 15 | 10/15 (0.666667) | 10/15 (0.666667) | 0 | 0 | 10 | 5 |
| semantic_mismatch | 44 | 34/44 (0.772727) | 34/44 (0.772727) | 0 | 0 | 34 | 10 |

## Right Method Process Metrics

| metric | mean |
| --- | ---: |
| argument_f1 | 0.770023 |
| avg_frozen_fields_per_round | 0.814815 |
| avg_masked_fields_per_round | 1.317130 |
| duplicate_state_rate | 0.000000 |
| field_parse_success_rate | 0.900116 |
| latency_s | 10.548459 |
| successful_round_index | 1.843137 |

Case-level table: `paper/DLM/results/fielddiff_dream_paired_validator_vs_k/case_pairs.csv`
