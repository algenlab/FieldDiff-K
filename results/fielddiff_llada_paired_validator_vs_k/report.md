# Paired Analysis

Left method: `fielddiff_validator_remask`
Right method: `fielddiff_k`
Left predictions: `paper/DLM/results/fielddiff_llada_repair_pool/predictions.jsonl`
Right predictions: `paper/DLM/results/fielddiff_llada_repair_pool/predictions.jsonl`

## Overall

| metric | value |
| --- | ---: |
| cases | 121 |
| left_success | 42/121 (0.347107) |
| right_success | 42/121 (0.347107) |
| paired_diff_right_minus_left | 0.000000 |
| paired_bootstrap_95ci_low | 0.000000 |
| paired_bootstrap_95ci_high | 0.000000 |
| exact_mcnemar_pvalue | 1 |

## Paired Contingency

| outcome | count |
| --- | ---: |
| both_success | 42 |
| right_only | 0 |
| left_only | 0 |
| neither | 79 |

## Initial Error Breakdown

| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 51 | 26/51 (0.509804) | 26/51 (0.509804) | 0 | 0 | 26 | 25 |
| json_syntax | 1 | 0/1 (0.000000) | 0/1 (0.000000) | 0 | 0 | 0 | 1 |
| missing_required_arg | 3 | 1/3 (0.333333) | 1/3 (0.333333) | 0 | 0 | 1 | 2 |
| schema_error | 20 | 4/20 (0.200000) | 4/20 (0.200000) | 0 | 0 | 4 | 16 |
| semantic_mismatch | 46 | 11/46 (0.239130) | 11/46 (0.239130) | 0 | 0 | 11 | 35 |

## Right Method Process Metrics

| metric | mean |
| --- | ---: |
| argument_f1 | 0.511295 |
| avg_frozen_fields_per_round | 0.902204 |
| avg_masked_fields_per_round | 1.369146 |
| duplicate_state_rate | 0.000000 |
| field_parse_success_rate | 0.637367 |
| latency_s | 12.620231 |
| successful_round_index | 2.190476 |

Case-level table: `paper/DLM/results/fielddiff_llada_paired_validator_vs_k/case_pairs.csv`
