# FieldDiff 实验结果总结

生成时间：2026-06-09

## 结果边界

本文档只记录 FieldDiff 新实验，不覆盖也不混入 `results/planv3_experiment_summary.md`。

命名区分：

- `fielddiff_*`: 本轮 FieldDiff 实验结果。
- `planv3_*`: 旧 ToolRemask / local JSON remask 结果，只作为 baseline 对照。
- `*_smoke`: 10-case 小样本 smoke，用于验证方法趋势和工程稳定性。
- `*_repair_pool`: full failure-pool 结果，可作为主实验表。
- `fielddiff_only_*`: 只跑 FieldDiff 方法，baseline 数字引用已完成的 planv3 结果，避免重复大模型推理。

当前完成状态：

- LLaDA FieldDiff full repair pool 已完成：`results/fielddiff_llada_repair_pool`
- LLaDA FieldDiff report 已完成：`results/fielddiff_llada_repair_report/report.md`
- LLaDA FieldDiff paired analysis 已完成：`results/fielddiff_llada_paired_fullregen_vs_validator/report.md`
- LLaDA no-gold lightweight 已完成：`results/fielddiff_llada_nogold_light`
- LLaDA grounded no-gold lightweight 已完成：`results/fielddiff_llada_nogold_grounded_light`
- LLaDA no-gold full_regen 同子集 baseline 已完成：`results/nogold_llada_fullregen_light`
- LLaDA grounded no-gold full failure pool 已完成：`results/fielddiff_llada_nogold_grounded_full`
- LLaDA grounded proxy ablation 已完成：`results/fielddiff_llada_nogold_function_light`, `results/fielddiff_llada_nogold_value_light`
- LLaDA parse failure diagnosis 已完成：`results/fielddiff_llada_parse_failure_diagnosis/report.md`
- Dream FieldDiff 10-case smoke 已完成：`results/fielddiff_dream_smoke`
- Dream FieldDiff full repair pool 已完成：`results/fielddiff_dream_repair_pool`
- Dream FieldDiff report 已完成：`results/fielddiff_dream_repair_report/report.md`
- Dream FieldDiff paired analysis 已完成：`results/fielddiff_dream_paired_fullregen_vs_validator/report.md`
- Dream no-gold lightweight 已完成：`results/fielddiff_dream_nogold_light`
- Dream grounded no-gold lightweight 已完成：`results/fielddiff_dream_nogold_grounded_light`
- Dream no-gold full_regen 同子集 baseline 已完成：`results/nogold_dream_fullregen_light`
- Dream grounded no-gold full failure pool 已完成：`results/fielddiff_dream_nogold_grounded_full`
- Dream grounded proxy ablation 已完成：`results/fielddiff_dream_nogold_function_light`, `results/fielddiff_dream_nogold_value_light`

## LLaDA Full Repair Pool

数据：`data/llada_planv2_failure_pool.jsonl`，121 个 vanilla failure cases。

FieldDiff 输出：

- predictions: `results/fielddiff_llada_repair_pool/predictions.jsonl`
- metrics: `results/fielddiff_llada_repair_pool/metrics.json`
- report: `results/fielddiff_llada_repair_report/report.md`

### 主结果

| method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | destructive_edit_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 121 | 0.090909 | 11/121 | 0.258717 | 1.000000 | 0.768595 | 0.365014 | 0.008264 | 4.688005 |
| FieldDiff-validator | 121 | 0.347107 | 42/121 | 0.511295 | 1.000000 | 0.818182 | 0.637367 | 0.000000 | 12.620631 |
| FieldDiff-K | 121 | 0.347107 | 42/121 | 0.511295 | 1.000000 | 0.818182 | 0.637367 | 0.000000 | 12.620231 |

### 和 Planv3 Baseline 对照

这些 baseline 来自 `results/planv3_llada_repair_pool/metrics.json`，不是本轮重复运行。

| method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | destructive_edit_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| planv3 full_regen | 121 | 0.214876 | 26/121 | 0.382271 | 0.991736 | 0.834711 | 0.037190 | 11.363671 |
| planv3 hybrid_remask_v2 | 121 | 0.198347 | 24/121 | 0.318930 | 0.809917 | 0.702479 | 0.132231 | 4.662947 |
| planv3 parser_remask_v2 | 121 | 0.066116 | 8/121 | 0.202676 | 0.752066 | 0.586777 | 0.157025 | 0.937086 |
| planv3 vanilla | 121 | 0.000000 | 0/121 | 0.212574 | 0.991736 | 0.801653 | 0.008264 | 0.000031 |

LLaDA 结论：

- FieldDiff-validator / FieldDiff-K 达到 42/121，超过 planv3 full_regen 的 26/121。
- FieldDiff 的 JSON validity 为 1.0，解决了旧 local remask 的 JSON 破坏问题。
- destructive edit rate 为 0.0，低于 planv3 full_regen 和 hybrid。
- FieldDiff-K 当前与 validator 结果相同，说明当前 K 分支还没有产生额外收益；后续需要增强 candidate 分叉。

### Paired Analysis

输出：

- `results/fielddiff_llada_paired_fullregen_vs_validator/report.md`
- `results/fielddiff_llada_paired_fullregen_vs_validator/case_pairs.csv`
- `results/fielddiff_llada_paired_validator_vs_k/report.md`

`fielddiff_validator_remask` vs `planv3 full_regen`：

| comparison | count |
| --- | ---: |
| both_success | 13 |
| FieldDiff-only wins | 29 |
| full_regen-only wins | 13 |
| neither | 66 |

paired diff 为 +0.132231，bootstrap 95% CI 为 [0.024793, 0.231405]，exact McNemar p-value 为 0.0195205。

按 vanilla 初始错误类型拆分：

| initial_error_type | cases | full_regen_success | FieldDiff_success | FieldDiff-only | full_regen-only |
| --- | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 51 | 18/51 | 26/51 | 14 | 6 |
| json_syntax | 1 | 0/1 | 0/1 | 0 | 0 |
| missing_required_arg | 3 | 1/3 | 1/3 | 1 | 1 |
| schema_error | 20 | 1/20 | 4/20 | 4 | 1 |
| semantic_mismatch | 46 | 6/46 | 11/46 | 10 | 5 |

`fielddiff_k` vs `fielddiff_validator_remask` 的 paired analysis 完全相同：right-only 0、left-only 0、McNemar p-value 1.0。因此当前 K-state search 不能作为主贡献。

## Dream Full Repair Pool

数据：`data/dream_planv2_failure_pool.jsonl`，144 个 vanilla failure cases。

FieldDiff 输出：

- predictions: `results/fielddiff_dream_repair_pool/predictions.jsonl`
- metrics: `results/fielddiff_dream_repair_pool/metrics.json`
- report: `results/fielddiff_dream_repair_report/report.md`

### 主结果

| method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | destructive_edit_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 144 | 0.284722 | 41/144 | 0.394792 | 1.000000 | 0.576389 | 0.784722 | 0.000000 | 4.885479 |
| FieldDiff-validator | 144 | 0.708333 | 102/144 | 0.770023 | 1.000000 | 0.930556 | 0.900116 | 0.000000 | 10.548346 |
| FieldDiff-K | 144 | 0.708333 | 102/144 | 0.770023 | 1.000000 | 0.930556 | 0.900116 | 0.000000 | 10.548459 |

### 和 Planv3 Baseline 对照

这些 baseline 来自 `results/planv3_dream_repair_pool/metrics.json`，不是本轮重复运行。

| method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | destructive_edit_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| planv3 full_regen | 144 | 0.277778 | 40/144 | 0.460400 | 0.916667 | 0.750000 | 0.071759 | 10.908806 |
| planv3 hybrid_remask_v2 | 144 | 0.173611 | 25/144 | 0.340118 | 0.659722 | 0.500000 | 0.079861 | 3.388154 |
| planv3 parser_remask_v2 | 144 | 0.097222 | 14/144 | 0.249344 | 0.597222 | 0.402778 | 0.100694 | 0.604943 |
| planv3 vanilla | 144 | 0.000000 | 0/144 | 0.231041 | 0.833333 | 0.652778 | 0.000000 | 0.000028 |

Dream 结论：

- FieldDiff-validator / FieldDiff-K 达到 102/144，远高于 planv3 full_regen 的 40/144。
- FieldDiff 的 JSON validity 为 1.0，destructive edit rate 为 0.0。
- FieldDiff-validator 相比 FieldDiff-no-remask 从 41/144 提升到 102/144，说明 validator-guided iterative field remasking 是主要收益来源。
- FieldDiff-K 当前仍与 validator 结果完全相同，不能作为主贡献。

### Paired Analysis

输出：

- `results/fielddiff_dream_paired_fullregen_vs_validator/report.md`
- `results/fielddiff_dream_paired_fullregen_vs_validator/case_pairs.csv`
- `results/fielddiff_dream_paired_validator_vs_k/report.md`

`fielddiff_validator_remask` vs `planv3 full_regen`：

| comparison | count |
| --- | ---: |
| both_success | 35 |
| FieldDiff-only wins | 67 |
| full_regen-only wins | 5 |
| neither | 37 |

paired diff 为 +0.430556，bootstrap 95% CI 为 [0.340278, 0.520833]，exact McNemar p-value 为 6.38773e-15。

按 vanilla 初始错误类型拆分：

| initial_error_type | cases | full_regen_success | FieldDiff_success | FieldDiff-only | full_regen-only |
| --- | ---: | ---: | ---: | ---: | ---: |
| function_selection_error | 50 | 16/50 | 35/50 | 20 | 1 |
| json_syntax | 24 | 4/24 | 17/24 | 14 | 1 |
| missing_required_arg | 11 | 3/11 | 6/11 | 4 | 1 |
| schema_error | 15 | 3/15 | 10/15 | 7 | 0 |
| semantic_mismatch | 44 | 14/44 | 34/44 | 22 | 2 |

`fielddiff_k` vs `fielddiff_validator_remask` 的 paired analysis 完全相同：right-only 0、left-only 0、McNemar p-value 1.0。

## No-Gold Experiments

这个小节只记录 no-gold repair setting，不和 gold-feedback 主结果混表。repair 阶段不使用 gold feedback；最终指标仍用 gold 评估。实现上已修正 no-gold 内部 candidate scoring，确保 no-gold repair 期间 validation 和 state ranking 都不使用 gold。

### 设置区分

- `*_nogold_light`: plain no-gold，内部只用 schema / JSON validation 判断是否继续修复。
- `*_nogold_grounded_light`: grounded no-gold，加入 prompt-grounding proxy；50-case 子集用于 lightweight 对照和 ablation。
- `*_nogold_grounded_full`: grounded no-gold 扩展到完整 failure pool；LLaDA 为 121 条，Dream 为 144 条。
- `nogold_*_fullregen_light`: 同一个 50-case 子集上的普通 no-gold full_regen baseline，用于回答 grounded no-gold 是否强于普通 no-gold retry。

### Same-Subset No-Gold Full Regen Baseline

输出：

- LLaDA: `results/nogold_llada_fullregen_light`
- Dream: `results/nogold_dream_fullregen_light`
- paired vs grounded: `results/fielddiff_llada_nogold_grounded_paired_vs_fullregen`, `results/fielddiff_dream_nogold_grounded_paired_vs_fullregen`

| model | method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | destructive_edit_rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | no-gold full_regen | 50 | 0.080000 | 4/50 | 0.361095 | 0.980000 | 0.840000 | 0.000000 |
| LLaDA | grounded FieldDiff-validator | 50 | 0.100000 | 5/50 | 0.385762 | 1.000000 | 0.900000 | 0.000000 |
| Dream | no-gold full_regen | 50 | 0.100000 | 5/50 | 0.541333 | 0.960000 | 0.900000 | 0.050000 |
| Dream | grounded FieldDiff-validator | 50 | 0.400000 | 20/50 | 0.702476 | 1.000000 | 0.980000 | 0.020000 |

配对结果：

| model | comparison | both_success | grounded_only | full_regen_only | neither | exact_mcnemar_p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | grounded vs full_regen | 3 | 2 | 1 | 44 | 1.000000 |
| Dream | grounded vs full_regen | 5 | 15 | 0 | 30 | 0.000061 |

结论：Dream grounded no-gold 明显强于同子集 no-gold full_regen；LLaDA 只有 1 个净增，证据不足。

### Full Failure-Pool Grounded No-Gold

输出：

- LLaDA predictions: `results/fielddiff_llada_nogold_grounded_full/predictions.jsonl`
- LLaDA report: `results/fielddiff_llada_nogold_grounded_full_report/report.md`
- Dream predictions: `results/fielddiff_dream_nogold_grounded_full/predictions.jsonl`
- Dream report: `results/fielddiff_dream_nogold_grounded_full_report/report.md`

| model | method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | destructive_edit_rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | FieldDiff-no-remask | 121 | 0.016529 | 2/121 | 0.220838 | 1.000000 | 0.851240 | 0.417355 | 0.008264 |
| LLaDA | FieldDiff-validator | 121 | 0.165289 | 20/121 | 0.384750 | 1.000000 | 0.900826 | 0.393733 | 0.008264 |
| LLaDA | FieldDiff-K | 121 | 0.165289 | 20/121 | 0.384750 | 1.000000 | 0.900826 | 0.393733 | 0.008264 |
| Dream | FieldDiff-no-remask | 144 | 0.152778 | 22/144 | 0.324361 | 1.000000 | 0.791667 | 0.795139 | 0.006944 |
| Dream | FieldDiff-validator | 144 | 0.375000 | 54/144 | 0.586100 | 1.000000 | 0.951389 | 0.758796 | 0.013889 |
| Dream | FieldDiff-K | 144 | 0.375000 | 54/144 | 0.586100 | 1.000000 | 0.951389 | 0.758796 | 0.013889 |

Full no-gold 结论：

- grounded no-gold 从 lightweight 扩展到完整 failure pool 后仍有非平凡收益：LLaDA 20/121，Dream 54/144。
- 但它仍显著弱于 gold-feedback 主结果：LLaDA gold-feedback FieldDiff-validator 为 42/121，Dream 为 102/144。
- JSON validity 仍为 1.0，说明 field-state serialization 的结构稳定性不依赖 gold；语义定位和 field parsing 仍是 no-gold 的瓶颈。
- FieldDiff-K 仍与 validator 完全相同，当前 K search 不能作为主贡献。

### Grounded Proxy Ablation

输出：

- function-only: `results/fielddiff_llada_nogold_function_light`, `results/fielddiff_dream_nogold_function_light`
- value-only: `results/fielddiff_llada_nogold_value_light`, `results/fielddiff_dream_nogold_value_light`
- both: `results/fielddiff_llada_nogold_grounded_light`, `results/fielddiff_dream_nogold_grounded_light`
- paired: `results/fielddiff_llada_nogold_value_paired_vs_function`, `results/fielddiff_dream_nogold_value_paired_vs_function`, `results/fielddiff_*_nogold_both_paired_vs_*`

| model | grounding mode | cases | repair_success | successes | argument_f1 | field_parse_success_rate | destructive_edit_rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | function-only | 50 | 0.100000 | 5/50 | 0.387762 | 0.159667 | 0.000000 |
| LLaDA | value-only | 50 | 0.080000 | 4/50 | 0.365762 | 0.265500 | 0.000000 |
| LLaDA | both | 50 | 0.100000 | 5/50 | 0.385762 | 0.312167 | 0.000000 |
| Dream | function-only | 50 | 0.160000 | 8/50 | 0.601143 | 0.386667 | 0.020000 |
| Dream | value-only | 50 | 0.400000 | 20/50 | 0.717143 | 0.695000 | 0.000000 |
| Dream | both | 50 | 0.400000 | 20/50 | 0.702476 | 0.720000 | 0.020000 |

配对结果：

| model | comparison | left_success | right_success | right_only | left_only | exact_mcnemar_p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | function -> value | 5/50 | 4/50 | 0 | 1 | 1.000000 |
| LLaDA | function -> both | 5/50 | 5/50 | 0 | 0 | 1.000000 |
| LLaDA | value -> both | 4/50 | 5/50 | 1 | 0 | 1.000000 |
| Dream | function -> value | 8/50 | 20/50 | 12 | 0 | 0.000488 |
| Dream | function -> both | 8/50 | 20/50 | 12 | 0 | 0.000488 |
| Dream | value -> both | 20/50 | 20/50 | 0 | 0 | 1.000000 |

Ablation 结论：

- Dream 的 no-gold 收益主要来自 value-grounding；both 与 value-only 完全同胜负，function-only 只有 8/50。
- LLaDA 的 function-only 和 both 都是 5/50，value-only 为 4/50；当前没有证据说明 grounding ablation 能显著改善 LLaDA。
- 这个结果支持把 no-gold grounded 描述为“value grounding proxy 对 Dream 有效；LLaDA 需要先解决 prompt/parser alignment”。

### LLaDA Parse Failure Diagnosis

输出：

- diagnostic rerun: `results/fielddiff_llada_nogold_grounded_diag_light`
- diagnosis report: `results/fielddiff_llada_parse_failure_diagnosis/report.md`
- failure CSV: `results/fielddiff_llada_parse_failure_diagnosis/parse_failure_rounds.csv`

诊断基于新 instrumentation 写入的 `raw_completion`、`parsed_fields`、`parse_errors`。统计对象是 50-case grounded no-gold diagnostic rerun 的 `fielddiff_validator_remask`。

| metric | value |
| --- | ---: |
| cases | 50 |
| repair_success | 5/50 |
| parse_records | 74 |
| parse_failed_records | 34 |
| cases_with_parse_failure | 15 |
| requested_fields | 116 |
| parsed_fields | 60 |
| row_mean_field_parse_success_rate | 0.312167 |
| global_field_parse_success_rate | 0.517241 |

失败分类：

| category | count | interpretation |
| --- | ---: | --- |
| json_or_tool_call_output | 25 | 输出 JSON / full tool call，而不是 `arguments.x = value` field table。 |
| value_format_error | 9 | 字段名对上了，但 value 不能按 schema 类型解析，例如 fenced code 或分号导致 literal 解析失败。 |

诊断结论：

- LLaDA no-gold 低分主要是 prompt/parser alignment 问题，不是大量字段名不匹配或解释性废话。
- 有机会通过更强 field-table prompt、fenced JSON fallback parser、以及非字符串 value 的 trailing semicolon 容错来挽救一部分 LLaDA case。
- 在当前论文版本中应把 LLaDA no-gold 写成 limitation；如果继续优化，优先做 parser/prompt 修复，而不是继续调 K。

## Smoke Results

Smoke 结果只用于趋势判断，不作为主表。

### LLaDA 10-case Smoke

输出：`results/fielddiff_llada_smoke`

| method | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 0.300000 | 3/10 | 0.482143 | 1.000000 | 0.900000 | 0.600000 | 4.638358 |
| FieldDiff-validator | 0.300000 | 3/10 | 0.505000 | 1.000000 | 0.800000 | 0.570000 | 11.076965 |
| FieldDiff-K | 0.300000 | 3/10 | 0.505000 | 1.000000 | 0.800000 | 0.570000 | 11.074187 |
| smoke full_regen | 0.200000 | 2/10 | 0.500000 | 0.900000 | 0.900000 | - | 18.109680 |
| smoke hybrid_remask_v2 | 0.100000 | 1/10 | 0.275000 | 0.500000 | 0.500000 | - | 1.344085 |

### Dream 10-case Smoke

输出：`results/fielddiff_dream_smoke`

| method | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 0.700000 | 7/10 | 0.825000 | 1.000000 | 0.900000 | 0.950000 | 4.837839 |
| FieldDiff-validator | 1.000000 | 10/10 | 1.000000 | 1.000000 | 1.000000 | 0.950000 | 6.282852 |
| FieldDiff-K | 1.000000 | 10/10 | 1.000000 | 1.000000 | 1.000000 | 0.950000 | 6.283194 |
| smoke full_regen | 0.500000 | 5/10 | 0.741667 | 1.000000 | 0.900000 | - | 11.615610 |
| smoke hybrid_remask_v2 | 0.200000 | 2/10 | 0.305000 | 0.600000 | 0.400000 | - | 0.371217 |

## 下一步建议

1. 如果继续优化 no-gold，优先做 LLaDA parser/prompt 修复：支持 fenced JSON fallback、非字符串 value 的 trailing semicolon 容错，并强化 field-table 输出约束。
2. Dream no-gold 的主要收益来自 value grounding；下一步可降低 destructive edit，并加入 execution/schema proxy 让 value grounding 更稳。
3. 论文写作时把 gold-feedback 主结果、plain no-gold、same-subset no-gold full_regen、grounded no-gold full pool、ablation、diagnosis、smoke 结果分表呈现。
