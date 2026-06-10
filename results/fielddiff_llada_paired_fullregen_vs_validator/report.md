# Paired Analysis

Left method: `full_regen`
Right method: `fielddiff_validator_remask`
Left predictions: `paper/DLM/results/planv3_llada_repair_pool/predictions.jsonl`
Right predictions: `paper/DLM/results/fielddiff_llada_repair_pool/predictions.jsonl`

## Overall

| metric | value |
| --- | ---: |
| cases | 121 |
| left_success | 26/121 (0.214876) |
| right_success | 42/121 (0.347107) |
| paired_diff_right_minus_left | 0.132231 |
| paired_bootstrap_95ci_low | 0.024793 |
| paired_bootstrap_95ci_high | 0.231405 |
| exact_mcnemar_pvalue | 0.0195205 |

## Paired Contingency

| outcome | count |
| --- | ---: |
| both_success | 13 |
| right_only | 29 |
| left_only | 13 |
| neither | 66 |

## Initial Error Breakdown

| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 51 | 18/51 (0.352941) | 26/51 (0.509804) | 14 | 6 | 12 | 19 |
| json_syntax | 1 | 0/1 (0.000000) | 0/1 (0.000000) | 0 | 0 | 0 | 1 |
| missing_required_arg | 3 | 1/3 (0.333333) | 1/3 (0.333333) | 1 | 1 | 0 | 1 |
| schema_error | 20 | 1/20 (0.050000) | 4/20 (0.200000) | 4 | 1 | 0 | 15 |
| semantic_mismatch | 46 | 6/46 (0.130435) | 11/46 (0.239130) | 10 | 5 | 1 | 30 |

## Right Method Process Metrics

| metric | mean |
| --- | ---: |
| argument_f1 | 0.511295 |
| avg_frozen_fields_per_round | 0.902204 |
| avg_masked_fields_per_round | 1.369146 |
| duplicate_state_rate | 0.000000 |
| field_parse_success_rate | 0.637367 |
| latency_s | 12.620631 |
| successful_round_index | 2.190476 |

Case-level table: `paper/DLM/results/fielddiff_llada_paired_fullregen_vs_validator/case_pairs.csv`
