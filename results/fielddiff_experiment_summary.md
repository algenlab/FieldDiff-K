# FieldDiff 系列实验结果统一总结

日期：2026-06-17

## 文档维护说明

本文件合并以下 FieldDiff 系列实验总结，后续统一维护本文件，避免主结果、no-gold 结果和扩展实验分散在多个 summary 中：

- `fielddiff_experiment_summary.md`：一、FieldDiff-validator 与 grounded no-gold 主实验
- `fielddiff_lite_experiment_summary.md`：二、FieldDiff-Lite：no-gold 风险定位实验
- `fielddiff_learned_experiment_summary.md`：三、FieldDiff-Learned：学习型字段定位实验
- `fielddiff_vr_experiment_summary.md`：四、FieldDiff-VR：候选生成与 verifier reranking 实验
- `fielddiff_vr_ar_experiment_summary.md`：五、FieldDiff-VR-AR：Qwen 自回归 verifier 实验

合并原则：

- 尽量保留原文档中的实验设置、表格、结论、产物路径和 paired analysis 数值。
- 将英文标题和主要英文叙述统一改为简体中文；模型名、方法名、配置 key、路径和指标字段名保持原样，方便和代码/结果文件对齐。
- `planv2_*`、`planv3_*` 等旧 ToolRemask 结果仍只作为 baseline 或历史诊断，不并入当前 FieldDiff 主线。

## 当前关键结果总览

本节是论文写作和结果引用的入口；后续各节保留完整配置、路径、配对分析和诊断细节。

### 读法与边界

- 主方法应写成 `validator-localized field denoising repair`，不是 fully autonomous tool calling。
- `gold/localized` 表示 repair 阶段知道错误字段或 localized validator feedback；这是当前最强、最稳定的主结果。
- `no-gold` 表示 repair 阶段不使用 gold；最终评估仍用 gold。它用于 realism check 和瓶颈分析。
- 外部数据集结果已经和 BFCL / NexusRaven 分开记录；ToolBench 已停止，不纳入完整主表。

### 主结果 A：BFCL single-call failure repair

| model | cases | full_regen | FieldDiff-no-remask | FieldDiff-validator | FieldDiff-K | json_validity | destructive_edit_rate | paired vs full_regen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| LLaDA | 121 | 26/121 | 11/121 | **42/121** | 42/121 | 1.0000 | 0.0000 | p=0.0195205 |
| Dream | 144 | 40/144 | 41/144 | **102/144** | 102/144 | 1.0000 | 0.0000 | p=6.38773e-15 |

结论：主正结果非常清楚。FieldDiff-validator 明显优于 full regeneration，且保持 JSON validity 1.0、destructive edit rate 0.0。`FieldDiff-no-remask` 明显弱于 validator-remask，说明收益来自 iterative validator-guided field remasking，而不是一次性 slot filling。`FieldDiff-K` 与 validator 完全同胜负，不能作为主贡献。

### 主结果 B：BFCL no-gold / self-localized variants

| model | no-gold full_regen | grounded validator | FieldDiff-Lite | FieldDiff-Learned | FieldDiff-VR | gold validator upper |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 7/121 | **20/121** | 16/121 | 14/121 | 14/121 | 42/121 |
| Dream | 15/144 | 54/144 | 54/144 | **62/144** | 61/144 | 102/144 |

结论：no-gold 方法显著强于 no-gold full_regen，尤其 Dream；但和 gold/localized upper bound 仍有明显差距。论文里应把 no-gold 作为 realism analysis：FieldDiff 能在无 gold 下改善结构稳定性和部分语义修复，但 autonomous localization 仍是主要瓶颈。

NexusRaven single-call smoke / failure pool 也支持同方向但幅度较小：

| model | failure cases | no-gold full_regen | grounded validator | FieldDiff-Lite | FieldDiff-Learned | FieldDiff-VR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 73 | 3/73 | 5/73 | 5/73 | 4/73 | **7/73** |
| Dream | 93 | 10/93 | 17/93 | 13/93 | 19/93 | **22/93** |

结论：NexusRaven single-call 不是主表强结果，但能证明 field-level no-gold repair 的趋势不是 BFCL-only；Dream 上 VR 最强，LLaDA 提升小且不显著。

### 主结果 C：外部 single-call 泛化

| dataset | setting | model | vanilla | full_regen | FieldDiff-validator | 结论 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| OpenFunctions | gold/localized | LLaDA | 62/112 | 64/112 | **69/112** | 小规模外部正结果 |
| OpenFunctions | gold/localized | Dream | 39/112 | 45/112 | **56/112** | Dream 提升明显 |
| WildToolBench step | gold/localized | LLaDA | 116/1783 | 225/1783 | **231/1783** | 正向但幅度小 |
| WildToolBench step | gold/localized | Dream | 138/1783 | 276/1783 | **369/1783** | 强外部正结果 |
| Gorilla APIBench | gold/localized | LLaDA | 24/1743 | 26/1743 | 26/1743 | exact success 过低，stress |
| Gorilla APIBench | gold/localized | Dream | 10/1743 | 12/1743 | **14/1743** | 小幅提升，stress |

外部 no-gold 结果也已补齐：OpenFunctions Dream 上 `fielddiff_validator_remask` 为 48/112，高于 full_regen 41/112；WildToolBench no-gold 上 full_regen 更稳，LLaDA 为 137/1783 vs FieldDiff-Lite 86/1783，Dream 为 195/1783 vs FieldDiff-Lite 125/1783。整体说明：外部 gold/localized 支持主 claim；外部 no-gold 更适合作为 autonomous localization bottleneck 的证据。

### 主结果 D：BFCL parallel / multi-call CallList-FieldDiff

| model | cases | vanilla | full_regen | call_list_fielddiff_validator | call_list_fielddiff_lite | paired vs full_regen |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| LLaDA | 400 | 184/400 | 205/400 | **219/400** | 187/400 | p=0.0649086 |
| Dream | 400 | 15/400 | 26/400 | **71/400** | 22/400 | p=6.10828e-09 |

Failure-only repair 口径：LLaDA validator 为 35/216，高于 full_regen 26/216；Dream validator 为 56/385，高于 full_regen 18/385。结论：call-list state space 是当前最有价值的扩展方向，能把 FieldDiff 从 single-call repair 推到 BFCL parallel / multi-call setting；no-gold call-list lite 仍弱。

### 外部 call-list stress

NexusRaven nested/parallel fast stress 已跑完 126 条。Dream 和 LLaDA 的 vanilla、full_regen、call_list_fielddiff_validator、call_list_fielddiff_lite strict exact success 均为 0/126。这个结果不是 evaluator 错误：126/126 gold call-list 都能通过本地 validator。FieldDiff 仍把 JSON validity 提升到 1.0、schema validity 提升到约 0.93-0.94，但失败转移到 function selection / nested semantic mismatch。该结果应作为 negative stress：结构控制有效，nested exact semantics 尚未解决。

### 负结果与诊断结论

- `FieldDiff-K`：在 single-call 主实验和 no-gold 实验中与 validator 完全同胜负，不能作为主贡献。
- FieldDiff-Lite 的 lightweight instability signal：full vs no-instability 完全同胜负，应降级为 optional signal。
- FieldDiff-Learned：提升定位指标，但 repair gain 不稳定；Dream 62/144 正向，LLaDA 14/121 退化。Top-1-only 更差，说明瓶颈不是简单 over-masking。
- FieldDiff-VR：Dream 上有价值，BFCL 61/144、NexusRaven 22/93；LLaDA 不稳定。candidate oracle 显示主要瓶颈是 candidate generation miss，而不是 reranking。
- `FieldDiff-VR-AR`：Qwen verifier 路径可运行，但 Dream BFCL / NexusRaven 与纯 VR 完全打平，延迟更高，适合 appendix negative result。
- `FieldDiff-VR-CSA`：四个 full pools 与纯 VR 完全同胜负，说明 candidate-set consensus 没解决当前瓶颈。
- Correction-aware SFT：已准备 431 条训练样本，但缺少 `peft` / `trl` / `datasets`，本轮只记录数据准备，不声称训练结果。

### 当前投稿口径

最稳写法：

```text
FieldDiff studies validator-localized field denoising for failed diffusion-LM tool calls.
It converts tool calls into schema-field states, freezes validated fields, remasks erroneous fields,
and asks the DLM to refill only masked fields. Under localized feedback, FieldDiff significantly
outperforms full regeneration on BFCL-derived single-call failure pools and extends to BFCL
parallel/multi-call call-list repair. No-gold variants and external stress tests show that autonomous
field localization remains the key bottleneck.
```

不建议写法：

- 不要声称 FieldDiff 已解决 autonomous tool calling。
- 不要把 APIBench exact success 或 NexusRaven nested/parallel 0/126 写成主正结果。
- 不要把 K、VR-AR、CSA 包装成主要方法贡献。

## 快速结论

- 最强主结果仍是 gold/localized-feedback 的 `FieldDiff-validator`：BFCL single-call LLaDA `42/121`，Dream `102/144`。
- 外部 single-call gold/localized 已补齐：OpenFunctions 和 WildToolBench 支持主 claim，WildToolBench Dream 达到 `369/1783`，明显高于 full_regen `276/1783`。
- no-gold 主线分为 Lite、Learned、VR：Lite 提供自定位风险分析，Learned 提升定位质量但 repair gain 不稳定，VR 在 Dream 和 NexusRaven 上最有正向信号。
- `FieldDiff-K`、`FieldDiff-VR-AR`、`FieldDiff-VR-CSA` 都是负结果或诊断结果，不能作为主贡献。
- CallList-FieldDiff 已完成 BFCL parallel / multi-call full experiment：Dream validator `71/400` 显著高于 full_regen `26/400`；LLaDA validator `219/400` 高于 full_regen `205/400`，但 p=0.0649。
- NexusRaven call-list nested/parallel fast stress strict success 全为 0/126，但 FieldDiff 把 JSON/schema 结构指标显著拉高，应写成结构控制有效、nested semantics 未解决的 negative stress。

## 一、FieldDiff-validator 与 grounded no-gold 主实验


生成时间：2026-06-09

### 结果边界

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

### LLaDA 完整 repair pool

数据：`data/llada_planv2_failure_pool.jsonl`，121 个 vanilla failure cases。

FieldDiff 输出：

- predictions: `results/fielddiff_llada_repair_pool/predictions.jsonl`
- metrics: `results/fielddiff_llada_repair_pool/metrics.json`
- report: `results/fielddiff_llada_repair_report/report.md`

#### 主结果

| method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | destructive_edit_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 121 | 0.090909 | 11/121 | 0.258717 | 1.000000 | 0.768595 | 0.365014 | 0.008264 | 4.688005 |
| FieldDiff-validator | 121 | 0.347107 | 42/121 | 0.511295 | 1.000000 | 0.818182 | 0.637367 | 0.000000 | 12.620631 |
| FieldDiff-K | 121 | 0.347107 | 42/121 | 0.511295 | 1.000000 | 0.818182 | 0.637367 | 0.000000 | 12.620231 |

#### 和 Planv3 Baseline 对照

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

#### 配对分析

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

### Dream 完整 repair pool

数据：`data/dream_planv2_failure_pool.jsonl`，144 个 vanilla failure cases。

FieldDiff 输出：

- predictions: `results/fielddiff_dream_repair_pool/predictions.jsonl`
- metrics: `results/fielddiff_dream_repair_pool/metrics.json`
- report: `results/fielddiff_dream_repair_report/report.md`

#### 主结果

| method | cases | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | destructive_edit_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 144 | 0.284722 | 41/144 | 0.394792 | 1.000000 | 0.576389 | 0.784722 | 0.000000 | 4.885479 |
| FieldDiff-validator | 144 | 0.708333 | 102/144 | 0.770023 | 1.000000 | 0.930556 | 0.900116 | 0.000000 | 10.548346 |
| FieldDiff-K | 144 | 0.708333 | 102/144 | 0.770023 | 1.000000 | 0.930556 | 0.900116 | 0.000000 | 10.548459 |

#### 和 Planv3 Baseline 对照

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

#### 配对分析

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

### No-gold 实验

这个小节只记录 no-gold repair setting，不和 gold-feedback 主结果混表。repair 阶段不使用 gold feedback；最终指标仍用 gold 评估。实现上已修正 no-gold 内部 candidate scoring，确保 no-gold repair 期间 validation 和 state ranking 都不使用 gold。

#### 设置区分

- `*_nogold_light`: plain no-gold，内部只用 schema / JSON validation 判断是否继续修复。
- `*_nogold_grounded_light`: grounded no-gold，加入 prompt-grounding proxy；50-case 子集用于 lightweight 对照和 ablation。
- `*_nogold_grounded_full`: grounded no-gold 扩展到完整 failure pool；LLaDA 为 121 条，Dream 为 144 条。
- `nogold_*_fullregen_light`: 同一个 50-case 子集上的普通 no-gold full_regen baseline，用于回答 grounded no-gold 是否强于普通 no-gold retry。

#### 同子集 no-gold full_regen baseline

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

#### 完整 failure-pool grounded no-gold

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

#### Grounded proxy 消融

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

#### LLaDA parse failure 诊断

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

### Smoke 结果

Smoke 结果只用于趋势判断，不作为主表。

#### LLaDA 10-case Smoke

输出：`results/fielddiff_llada_smoke`

| method | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 0.300000 | 3/10 | 0.482143 | 1.000000 | 0.900000 | 0.600000 | 4.638358 |
| FieldDiff-validator | 0.300000 | 3/10 | 0.505000 | 1.000000 | 0.800000 | 0.570000 | 11.076965 |
| FieldDiff-K | 0.300000 | 3/10 | 0.505000 | 1.000000 | 0.800000 | 0.570000 | 11.074187 |
| smoke full_regen | 0.200000 | 2/10 | 0.500000 | 0.900000 | 0.900000 | - | 18.109680 |
| smoke hybrid_remask_v2 | 0.100000 | 1/10 | 0.275000 | 0.500000 | 0.500000 | - | 1.344085 |

#### Dream 10-case Smoke

输出：`results/fielddiff_dream_smoke`

| method | repair_success | successes | argument_f1 | json_validity | schema_validity | field_parse_success_rate | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FieldDiff-no-remask | 0.700000 | 7/10 | 0.825000 | 1.000000 | 0.900000 | 0.950000 | 4.837839 |
| FieldDiff-validator | 1.000000 | 10/10 | 1.000000 | 1.000000 | 1.000000 | 0.950000 | 6.282852 |
| FieldDiff-K | 1.000000 | 10/10 | 1.000000 | 1.000000 | 1.000000 | 0.950000 | 6.283194 |
| smoke full_regen | 0.500000 | 5/10 | 0.741667 | 1.000000 | 0.900000 | - | 11.615610 |
| smoke hybrid_remask_v2 | 0.200000 | 2/10 | 0.305000 | 0.600000 | 0.400000 | - | 0.371217 |

### 下一步建议

1. 如果继续优化 no-gold，优先做 LLaDA parser/prompt 修复：支持 fenced JSON fallback、非字符串 value 的 trailing semicolon 容错，并强化 field-table 输出约束。
2. Dream no-gold 的主要收益来自 value grounding；下一步可降低 destructive edit，并加入 execution/schema proxy 让 value grounding 更稳。
3. 论文写作时把 gold-feedback 主结果、plain no-gold、same-subset no-gold full_regen、grounded no-gold full pool、ablation、diagnosis、smoke 结果分表呈现。

## 二、FieldDiff-Lite：no-gold 风险定位实验


日期：2026-06-10

本节记录 FieldDiff-Lite 相关实现与实验，并和前面的 FieldDiff-validator /
grounded no-gold / FieldDiff-K 结果区分。

### 实现状态

已实现：

- `fielddiff_lite` 新方法，未覆盖 `fielddiff_validator_remask`。
- robust field parser fallback：
  - field table
  - fenced JSON
  - full JSON fallback
  - parse mode 记录
  - quoted number / boolean coercion
- `field_localizer.py`：
  - fixed `FieldRiskWeights`
  - schema risk
  - query-value grounding risk
  - conservative function compatibility risk
  - lightweight DLM field instability hook
- risk history / process metrics：
  - `risk_breakdown`
  - `risk_selected_fields`
  - `parse_mode`
  - `avg_risk_selected_fields_per_round`
  - `avg_top_field_risk`
  - `risk_triggered_round_rate`
  - `instability_triggered_rate`
- offline localization metrics：
  - `field_localization_precision`
  - `field_localization_recall`
  - `field_localization_top1_hit_rate`

验证：

```text
PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src \
/ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q

106 passed in 9.41s
```

### Smoke 结果

#### LLaDA 10-case smoke

目录：

- `results/fielddiff_llada_lite_smoke`
- `results/fielddiff_llada_lite_smoke_report`

| method | success | field_parse_success_rate | localization precision | localization recall |
| --- | ---: | ---: | ---: | ---: |
| fielddiff_no_remask | 0/10 | 0.300000 | 0.000000 | 0.000000 |
| fielddiff_validator_remask | 0/10 | 0.153333 | 0.000000 | 0.000000 |
| fielddiff_lite | 0/10 | 0.153333 | 0.333333 | 0.194444 |

说明：LLaDA smoke 前 10 个 case 没有成功样本，但 risk/localization 指标正常落盘。

#### Dream 10-case smoke

目录：

- `results/fielddiff_dream_lite_smoke`
- `results/fielddiff_dream_lite_smoke_report`

| method | success | field_parse_success_rate | localization precision | localization recall |
| --- | ---: | ---: | ---: | ---: |
| fielddiff_no_remask | 3/10 | 0.600000 | 0.000000 | 0.000000 |
| fielddiff_validator_remask | 4/10 | 0.600000 | 0.000000 | 0.000000 |
| fielddiff_lite | 4/10 | 0.600000 | 0.555556 | 0.518519 |

说明：Dream smoke 中 `fielddiff_lite` 和当前 grounded validator 持平，高于 no-remask。

### 完整 pool no-gold full_regen baseline

目录：

- `results/nogold_llada_fullregen_full`
- `results/nogold_llada_fullregen_full_report`
- `results/nogold_dream_fullregen_full`
- `results/nogold_dream_fullregen_full_report`

| model | method | cases | success | executable_accuracy |
| --- | --- | ---: | ---: | ---: |
| LLaDA | full_regen | 121 | 7/121 | 0.057851 |
| Dream | full_regen | 144 | 15/144 | 0.104167 |

这补齐了 full-pool no-gold full_regen baseline。注意：在 no-gold 设置下，
schema-valid 但语义错误的 initial calls 会早停，因此 full_regen baseline 主要修
schema/parser 可见失败。

### FieldDiff-Lite full-pool 结果

目录：

- `results/fielddiff_llada_lite_full`
- `results/fielddiff_llada_lite_full_report`
- `results/fielddiff_dream_lite_full`
- `results/fielddiff_dream_lite_full_report`

#### 主对比

| model | method | success | executable_accuracy |
| --- | --- | ---: | ---: |
| LLaDA | no-gold full_regen | 7/121 | 0.057851 |
| LLaDA | fielddiff_no_remask | 2/121 | 0.016529 |
| LLaDA | current grounded validator-remask | 20/121 | 0.165289 |
| LLaDA | FieldDiff-Lite | 16/121 | 0.132231 |
| Dream | no-gold full_regen | 15/144 | 0.104167 |
| Dream | fielddiff_no_remask | 22/144 | 0.152778 |
| Dream | current grounded validator-remask | 54/144 | 0.375000 |
| Dream | FieldDiff-Lite | 54/144 | 0.375000 |

#### 过程与定位指标

| model | method | field_parse_success_rate | localization precision | localization recall | top1 hit | risk_triggered_round_rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | FieldDiff-Lite | 0.395041 | 0.378788 | 0.208466 | 0.383838 | 0.466942 |
| Dream | FieldDiff-Lite | 0.752894 | 0.503968 | 0.397534 | 0.511905 | 0.576389 |

#### 配对分析

| comparison | left success | right success | right-only | left-only | McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA full_regen vs FieldDiff-Lite | 7 | 16 | 12 | 3 | 0.035156 |
| LLaDA current grounded validator vs FieldDiff-Lite | 20 | 16 | 0 | 4 | 0.125000 |
| Dream full_regen vs FieldDiff-Lite | 15 | 54 | 46 | 7 | 4.0032e-08 |
| Dream current grounded validator vs FieldDiff-Lite | 54 | 54 | 4 | 4 | 1.000000 |

配对分析输出目录：

- `results/fielddiff_llada_lite_paired_vs_fullregen_full`
- `results/fielddiff_llada_lite_paired_vs_validator`
- `results/fielddiff_dream_lite_paired_vs_fullregen_full`
- `results/fielddiff_dream_lite_paired_vs_validator`

### 解读

FieldDiff-Lite 的结论是混合的：

- 正面：
  - 相比 full-pool no-gold full_regen，FieldDiff-Lite 在两个模型上都明显更强。
  - LLaDA：16/121 vs 7/121，paired p=0.035156。
  - Dream：54/144 vs 15/144，paired p=4.0032e-08。
  - Dream 上 FieldDiff-Lite 与当前 grounded validator 持平，并提供了真实
    localization metrics。
  - localization precision/recall 非零，说明 localizer 确实在定位错误字段，而不是
    只靠 parser fallback。
- 负面：
  - LLaDA FieldDiff-Lite 低于当前 grounded validator：16/121 vs 20/121。
  - Dream FieldDiff-Lite 没有超过当前 grounded validator：54/144 vs 54/144。
  - latency 明显增加：FieldDiff-Lite 约为 validator 的 1.8-2.2 倍。
  - instability 触发率低：LLaDA 0.027548，Dream 0.023148，当前 lightweight
    instability 对主结果贡献可能有限。

当前最稳的论文表述：

```text
FieldDiff-Lite 是一个 no-gold risk-localized 版本。它显著强于 no-gold
full regeneration，并能报告字段定位质量；但它还没有超过当前 grounded
validator-remask，说明无 gold 的自主字段定位仍然是主要瓶颈。
```

### 后续更新

`planv5` 之后又补充了 signal ablation、case-level 诊断和 NexusRaven external
smoke。本节记录这些后续结果。后续只维护本文件，不再维护单独后续总结。

#### 代码与配置更新

新增/修复：

- `fielddiff_lite` 的 JSON 配置现在会从 `run_bfcl_subset.py` 透传到 repair loop。
- `fielddiff_lite` 支持固定权重 ablation：
  - `schema`
  - `grounding`
  - `function`
  - `instability`
  - `proxy`
- 修复 localizer 边界：当 function weight 为 0 时，`name` 不再作为有效 risk 字段触发 relocalization。
- 修复 `build_report.py`：mixed methods 指标列不一致时，CSV header 使用所有 metric keys 的并集。
- 新增 NexusRaven 转换脚本：
  - `scripts/prepare_nexusraven_subset.py`
  - 只保留单个 Python function call 且参数均可 literal parse 的样本。
  - 不转换 nested / parallel calls，避免把外部 benchmark 硬塞进当前 single-call harness。

新增配置：

- BFCL failure-pool ablation：
  - `configs/experiment_llada_fielddiff_lite_no_instability_full.json`
  - `configs/experiment_llada_fielddiff_lite_schema_only_full.json`
  - `configs/experiment_llada_fielddiff_lite_grounding_only_full.json`
  - `configs/experiment_llada_fielddiff_lite_function_only_full.json`
  - `configs/experiment_dream_fielddiff_lite_no_instability_full.json`
  - `configs/experiment_dream_fielddiff_lite_schema_only_full.json`
  - `configs/experiment_dream_fielddiff_lite_grounding_only_full.json`
  - `configs/experiment_dream_fielddiff_lite_function_only_full.json`
- NexusRaven smoke：
  - `configs/experiment_nexusraven_llada_vanilla.json`
  - `configs/experiment_nexusraven_dream_vanilla.json`
  - `configs/experiment_nexusraven_llada_nogold_repair.json`
  - `configs/experiment_nexusraven_dream_nogold_repair.json`

### 信号消融

#### LLaDA BFCL failure pool

| variant | success | field_parse_success_rate | localization precision | localization recall | top1 hit | instability triggered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| full | 16/121 | 0.395041 | 0.378788 | 0.208466 | 0.383838 | 0.027548 |
| no_instability | 16/121 | 0.395041 | 0.378788 | 0.208466 | 0.383838 | 0.000000 |
| schema_only | 8/121 | 0.154408 | 0.111111 | 0.068519 | 0.111111 | 0.000000 |
| grounding_only | 8/121 | 0.313085 | 0.277778 | 0.149928 | 0.282828 | 0.000000 |
| function_only | 18/121 | 0.299115 | 0.250842 | 0.129750 | 0.242424 | 0.000000 |

Paired notes:

- full vs no_instability：0 right-only, 0 left-only, McNemar p=1.0。
- full vs function_only：function_only 18/121 vs full 16/121，right-only 4，left-only 2，McNemar p=0.6875。

解释：

- Lightweight instability 对 LLaDA 当前没有贡献。
- schema-only 和 grounding-only 都明显弱。
- function-only 略高于 full，但差异不显著；更可能说明 LLaDA 上 schema/grounding risk 有误伤，而不是 function-only 是稳定更优方法。

#### Dream BFCL failure pool

| variant | success | field_parse_success_rate | localization precision | localization recall | top1 hit | instability triggered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| full | 54/144 | 0.752894 | 0.503968 | 0.397534 | 0.511905 | 0.023148 |
| no_instability | 54/144 | 0.752894 | 0.503968 | 0.397534 | 0.500000 | 0.000000 |
| schema_only | 43/144 | 0.591782 | 0.279762 | 0.198214 | 0.273810 | 0.000000 |
| grounding_only | 49/144 | 0.707755 | 0.446429 | 0.342772 | 0.452381 | 0.000000 |
| function_only | 43/144 | 0.573669 | 0.262897 | 0.185913 | 0.250000 | 0.000000 |

Paired notes:

- full vs no_instability：0 right-only, 0 left-only, McNemar p=1.0。
- full vs grounding_only：full 54/144 vs grounding_only 49/144，full-only 5，grounding-only-only 0，McNemar p=0.0625。

解释：

- Dream 上 full risk model 优于单独 grounding/function/schema。
- grounding 是最主要的单一信号，但还不能完全替代 full risk combination。
- Lightweight instability 仍然没有贡献，论文里应降级为 optional auxiliary signal，不能作为核心 claim。

### Lite 与 grounded case 分析

#### LLaDA

`fielddiff_validator_remask` vs `fielddiff_lite`：

- validator-only：4 cases
- Lite-only：0 cases

4 个 validator-only case 的模式：

| case_id | initial_error_type | Lite final error | 主要问题 |
| --- | --- | --- | --- |
| multiple_34 | none | function_selection_error | Lite 从 `math.lcm` 误切到 `math.sqrt` |
| parallel_6 | schema_error | missing_required_arg | repair 后 arguments 为空，parse/field fill 失败 |
| parallel_multiple_23 | none | function_selection_error | multi-intent 场景误选 debt ratio |
| parallel_multiple_43 | none | function_selection_error | artwork price 误切到 sculpture details |

结论：

- LLaDA Lite 的主要失败不是 JSON/schema，而是 no-gold function relocalization 在多意图或相似 tool 上误切。
- 这支持把 LLaDA no-gold 结果写成 limitation：autonomous localization recall 低，function switching 需要更保守。

#### Dream

`fielddiff_validator_remask` vs `fielddiff_lite`：

- validator-only：4 cases
- Lite-only：4 cases

Lite-only 成功的代表模式：

| case_id | grounded validator final error | Lite 成功原因 |
| --- | --- | --- |
| parallel_2 | semantic_mismatch | `resistivity` 从 `"resistivity of copper"` 修成 `"copper"` |
| parallel_23 | semantic_mismatch | duration 从 120 修成 10 |
| parallel_multiple_4 | function_selection_error | 在 multi-intent 中选择 integral call |
| simple_python_44 | semantic_mismatch | medium 从 `"air"` 修成 `"vacuum"` |

validator-only 的代表模式：

| case_id | Lite final error | 主要问题 |
| --- | --- | --- |
| parallel_21 | missing_required_arg | 把两个 location 合成字符串列表，当前 single-call target 只接受 San Francisco |
| parallel_multiple_23 | function_selection_error | 输出多 call JSON，与当前 single-call evaluator 不兼容 |
| parallel_multiple_29 | semantic_mismatch | limit 从 5 变成 10 |
| simple_python_45 | semantic_mismatch | 生成自然语言 value `"liquid to steam"`，gold 为 `"vaporization"` |

结论：

- Dream Lite 的新增收益主要来自 value grounding/semantic repair。
- 失败集中在 multi-intent/parallel 被压成 single-call target、以及 schema-valid 但 gold 需要规范化值的场景。

### NexusRaven 外部 smoke

#### 数据转换

转换输出：

- `data/nexusraven_singlecall_smoke.jsonl`
- 100 cases
- 50 VirusTotal + 50 OTX
- 只包含 single function call 且参数全为 literal 的样本。

验证：

- 100/100 gold tool calls 可被现有 validator 判为成功。

#### Vanilla 与 failure pool

| model | vanilla success | failure pool |
| --- | ---: | ---: |
| LLaDA | 27/100 | 73 |
| Dream | 7/100 | 93 |

#### NexusRaven failure pool 上的 no-gold repair

| model | no-gold full_regen | FieldDiff-Lite | grounded validator | grounded K |
| --- | ---: | ---: | ---: | ---: |
| LLaDA | 3/73 | 5/73 | 5/73 | 5/73 |
| Dream | 10/93 | 13/93 | 17/93 | 17/93 |

配对分析：

| model | comparison | right-only | left-only | McNemar p |
| --- | --- | ---: | ---: | ---: |
| LLaDA | full_regen -> FieldDiff-Lite | 3 | 1 | 0.625000 |
| LLaDA | full_regen -> grounded validator | 2 | 0 | 0.500000 |
| LLaDA | FieldDiff-Lite -> grounded validator | 1 | 1 | 1.000000 |
| LLaDA | grounded validator -> grounded K | 0 | 0 | 1.000000 |
| Dream | full_regen -> FieldDiff-Lite | 7 | 4 | 0.548828 |
| Dream | full_regen -> grounded validator | 11 | 4 | 0.118469 |
| Dream | FieldDiff-Lite -> grounded validator | 4 | 0 | 0.125000 |
| Dream | grounded validator -> grounded K | 0 | 0 | 1.000000 |

过程指标：

| model | method | field_parse_success_rate | argument_f1 | json_validity | schema_validity | destructive_edit_rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | FieldDiff-Lite | 0.328767 | 0.652892 | 1.000000 | 1.000000 | 0.011416 |
| LLaDA | grounded validator | 0.374429 | 0.647108 | 1.000000 | 1.000000 | 0.021005 |
| Dream | FieldDiff-Lite | 0.774194 | 0.611393 | 1.000000 | 1.000000 | 0.026882 |
| Dream | grounded validator | 0.802151 | 0.601161 | 1.000000 | 1.000000 | 0.053763 |

解释：

- NexusRaven smoke 在两个模型上都显示 field-level no-gold repair 高于 no-gold full_regen，但差异小且不显著。
- LLaDA 上 FieldDiff-Lite 和 grounded validator 都是 5/73，case overlap 不完全相同。
- Dream 上 grounded validator 达到 17/93，是当前 NexusRaven smoke 中最强方法；它比 FieldDiff-Lite 多 4 个成功，但 paired p=0.125，仍不足以作为强显著结论。
- FieldDiff-K 继续与 grounded validator 完全相同，不能作为主贡献。
- 这个结果适合作为 external generalization sanity check，而不是主结果。
- Dream 的 parse/localization 指标仍明显强于 LLaDA，和 BFCL failure-pool 观察一致。

### 更新后的结论

后续实验强化了四个结论：

1. Field-level no-gold repair 的 improvement 不是 BFCL-only。NexusRaven smoke 上也有同方向提升，但幅度小且不显著。
2. Lightweight DLM instability 在当前实现中没有实际贡献，应从核心方法 claim 中移除或降级为 optional。
3. no-gold autonomous localization 的主要瓶颈仍然是错误字段定位，尤其是 LLaDA 的 parse/localization recall 和 function relocalization 误切。
4. NexusRaven 上 grounded validator 仍然有价值：LLaDA 与 FieldDiff-Lite 持平，Dream 高于 FieldDiff-Lite；但它仍属于 grounded proxy，不应写成完全 autonomous repair。

论文中更稳的写法：

```text
Field-level no-gold repair 强于 no-gold full regeneration，并提供了无 gold 字段定位质量分析；
但它不能替代 localized-feedback FieldDiff-validator。NexusRaven 外部 smoke 也显示
同方向趋势，但提升不显著，说明自主字段定位仍是主要瓶颈。
```

### 关键产物

消融报告：

- `results/fielddiff_llada_lite_ablation_no_instability_report`
- `results/fielddiff_llada_lite_ablation_schema_only_report`
- `results/fielddiff_llada_lite_ablation_grounding_only_report`
- `results/fielddiff_llada_lite_ablation_function_only_report`
- `results/fielddiff_dream_lite_ablation_no_instability_report`
- `results/fielddiff_dream_lite_ablation_schema_only_report`
- `results/fielddiff_dream_lite_ablation_grounding_only_report`
- `results/fielddiff_dream_lite_ablation_function_only_report`

Case-level / paired 报告：

- `results/fielddiff_llada_lite_paired_full_vs_no_instability`
- `results/fielddiff_dream_lite_paired_full_vs_no_instability`
- `results/fielddiff_llada_lite_paired_full_vs_function_only`
- `results/fielddiff_dream_lite_paired_full_vs_grounding_only`
- `results/nexusraven_llada_paired_fullregen_vs_lite`
- `results/nexusraven_dream_paired_fullregen_vs_lite`
- `results/nexusraven_llada_paired_fullregen_vs_grounded_validator`
- `results/nexusraven_dream_paired_fullregen_vs_grounded_validator`
- `results/nexusraven_llada_paired_lite_vs_grounded_validator`
- `results/nexusraven_dream_paired_lite_vs_grounded_validator`
- `results/nexusraven_llada_paired_grounded_validator_vs_k`
- `results/nexusraven_dream_paired_grounded_validator_vs_k`

NexusRaven 产物：

- `data/nexusraven_singlecall_smoke.jsonl`
- `data/nexusraven_llada_failure_pool.jsonl`
- `data/nexusraven_dream_failure_pool.jsonl`
- `results/nexusraven_llada_vanilla_report`
- `results/nexusraven_dream_vanilla_report`
- `results/nexusraven_llada_nogold_repair_report`
- `results/nexusraven_dream_nogold_repair_report`
- `results/nexusraven_llada_grounded_validator_report`
- `results/nexusraven_dream_grounded_validator_report`

## 三、FieldDiff-Learned：学习型字段定位实验


日期：2026-06-10

本节记录 `fielddiff_learned` 相关实现与实验，并和 FieldDiff-validator /
FieldDiff-Lite 结果区分。

### 方法

`fielddiff_learned` 是一个 no-gold self-localized FieldDiff 变体：

```text
initial failed tool call + user prompt + schema
-> learned field localizer scores each field
-> mask top-risk fields
-> DLM refills masked fields
-> controller serializes valid tool-call JSON
```

训练只用于 field localizer，不训练 LLaDA/Dream：

- 训练标签来自 `vanilla_output` 与 gold call 的离线字段比较。
- repair/test 阶段不使用 gold。
- 特征只使用通用信息：schema、prompt、当前 call、field value、validation/schema
  hints、function rank、FieldDiff-Lite risk features。
- 不写 BFCL/NexusRaven 特定函数或字段规则。

### 实现

新增/修改：

- `src/toolremask/learned_localizer.py`
  - field-level logistic localizer
  - feature extraction
  - JSON save/load
  - held-out evaluation helpers
- `scripts/train_field_localizer.py`
  - 从 failure pool 生成字段级训练样本
  - 支持 group held-out split
- `src/toolremask/fielddiff.py`
  - 新增 `fielddiff_learned`
  - learned score 驱动 no-gold remasking
  - 支持 `lite_fallback`
- `scripts/run_bfcl_subset.py`
  - 透传 `fielddiff_learned.model_path`
- configs:
  - `configs/experiment_llada_fielddiff_learned_cross_full.json`
  - `configs/experiment_dream_fielddiff_learned_cross_full.json`
  - `configs/experiment_nexusraven_llada_fielddiff_learned.json`
  - `configs/experiment_nexusraven_dream_fielddiff_learned.json`

验证：

```text
PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src \
/ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q

110 passed in 5.46s
```

### 字段定位器训练指标

Held-out split uses stable buckets by gold function name.

| train pool | total examples | eval examples | eval precision | eval recall | eval F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA BFCL failures | 392 | 83 | 0.650794 | 0.953488 | 0.773585 |
| Dream BFCL failures | 307 | 88 | 0.507937 | 0.969697 | 0.666667 |
| Combined BFCL failures | 699 | 171 | 0.570312 | 0.960526 | 0.715686 |

Full training models used for repair:

- BFCL LLaDA repair uses localizer trained on Dream failure pool:
  `results/fielddiff_learned_models/dream_for_llada/model.json`
- BFCL Dream repair uses localizer trained on LLaDA failure pool:
  `results/fielddiff_learned_models/llada_for_dream/model.json`
- NexusRaven repair uses BFCL combined localizer:
  `results/fielddiff_learned_models/bfcl_combined_full/model.json`

这保证 learned repair 的主对比是跨模型设置，而不是在同一模型的 failure 输出上训练和测试。

### BFCL failure pool 结果

| model | no-gold full_regen | FieldDiff-Lite | grounded validator | FieldDiff-Learned | gold FieldDiff-validator |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 7/121 | 16/121 | 20/121 | 14/121 | 42/121 |
| Dream | 15/144 | 54/144 | 54/144 | 62/144 | 102/144 |

过程与定位指标：

| model | method | field_parse_success_rate | localization precision | localization recall | top1 hit |
| --- | --- | ---: | ---: | ---: | ---: |
| LLaDA | FieldDiff-Lite | 0.395041 | 0.378788 | 0.208466 | 0.383838 |
| LLaDA | FieldDiff-Learned | 0.774105 | 0.722222 | 0.581866 | 0.727273 |
| Dream | FieldDiff-Lite | 0.752894 | 0.503968 | 0.397534 | 0.511905 |
| Dream | FieldDiff-Learned | 0.935648 | 0.573413 | 0.663719 | 0.714286 |

配对分析：

| comparison | left success | right success | right-only | left-only | McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA Lite vs Learned | 16 | 14 | 8 | 10 | 0.814529 |
| LLaDA full_regen vs Learned | 7 | 14 | 11 | 4 | 0.118469 |
| LLaDA grounded validator vs Learned | 20 | 14 | 8 | 14 | 0.286279 |
| Dream Lite vs Learned | 54 | 62 | 19 | 11 | 0.200488 |
| Dream full_regen vs Learned | 15 | 62 | 53 | 6 | 1.7539e-10 |
| Dream grounded validator vs Learned | 54 | 62 | 22 | 14 | 0.242985 |

目录：

- `results/fielddiff_llada_learned_cross_full`
- `results/fielddiff_llada_learned_cross_full_report`
- `results/fielddiff_dream_learned_cross_full`
- `results/fielddiff_dream_learned_cross_full_report`
- `results/fielddiff_llada_learned_paired_vs_lite`
- `results/fielddiff_dream_learned_paired_vs_lite`
- `results/fielddiff_llada_learned_paired_vs_fullregen`
- `results/fielddiff_dream_learned_paired_vs_fullregen`
- `results/fielddiff_llada_learned_paired_vs_grounded_validator`
- `results/fielddiff_dream_learned_paired_vs_grounded_validator`

### NexusRaven 外部 smoke

NexusRaven 使用 BFCL-combined localizer；localizer 训练不使用任何 NexusRaven 标签。

| model | full_regen | FieldDiff-Lite | grounded validator | FieldDiff-Learned |
| --- | ---: | ---: | ---: | ---: |
| LLaDA | 3/73 | 5/73 | 5/73 | 4/73 |
| Dream | 10/93 | 13/93 | 17/93 | 19/93 |

过程与定位指标：

| model | method | field_parse_success_rate | localization precision | localization recall | top1 hit |
| --- | --- | ---: | ---: | ---: | ---: |
| NexusRaven LLaDA | FieldDiff-Learned | 0.991781 | 0.189744 | 0.220513 | 0.246154 |
| NexusRaven Dream | FieldDiff-Learned | 0.990681 | 0.527412 | 0.579825 | 0.789474 |

配对分析：

| comparison | left success | right success | right-only | left-only | McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: |
| NexusRaven LLaDA Lite vs Learned | 5 | 4 | 1 | 2 | 1.000000 |
| NexusRaven LLaDA full_regen vs Learned | 3 | 4 | 2 | 1 | 1.000000 |
| NexusRaven LLaDA grounded validator vs Learned | 5 | 4 | 1 | 2 | 1.000000 |
| NexusRaven Dream Lite vs Learned | 13 | 19 | 10 | 4 | 0.179565 |
| NexusRaven Dream full_regen vs Learned | 10 | 19 | 14 | 5 | 0.063568 |
| NexusRaven Dream grounded validator vs Learned | 17 | 19 | 10 | 8 | 0.814529 |

目录：

- `results/nexusraven_llada_fielddiff_learned`
- `results/nexusraven_llada_fielddiff_learned_report`
- `results/nexusraven_dream_fielddiff_learned`
- `results/nexusraven_dream_fielddiff_learned_report`
- `results/nexusraven_llada_learned_paired_vs_lite`
- `results/nexusraven_dream_learned_paired_vs_lite`
- `results/nexusraven_llada_learned_paired_vs_fullregen`
- `results/nexusraven_dream_learned_paired_vs_fullregen`
- `results/nexusraven_llada_learned_paired_vs_grounded_validator`
- `results/nexusraven_dream_learned_paired_vs_grounded_validator`

### 解读

FieldDiff-Learned 的结果有正有负，但仍然有分析价值：

- 在 BFCL 上，它显著提升了相对 FieldDiff-Lite 的字段定位指标。
- Dream repair 在 BFCL 上从 54/144 提升到 62/144，在 NexusRaven 上从 13/93 提升到 19/93，但相对 Lite 的提升尚未达到统计显著。
- LLaDA repair 在 BFCL 上从 16/121 降到 14/121，在 NexusRaven 上从 5/73 降到 4/73。
- learned localizer 的 recall 较高，往往会 mask 更多字段。更好的定位并不会自动转化成更好的 DLM repair，尤其是在 LLaDA 上。
- 跨数据集泛化并不均匀：NexusRaven Dream 有正向趋势，但 NexusRaven LLaDA 的 localization precision/recall 较低。

推荐论文定位：

```text
FieldDiff-Learned 是一个探索性的 no-gold self-localization 变体。它说明 oracle-localized feedback 可以部分蒸馏成 learned field-risk model，从而提升定位质量，并在 Dream 上给出正向趋势。但 repair success 相对 FieldDiff-Lite 的提升还不稳定、也不显著。因此论文主 claim 仍应保持为 validator-localized field denoising；learned localization 更适合作为 no-gold 分析和 future work，而不是主方法。
```

### Top-1 后续实验

`planv7` 假设 learned localizer 可能因为 recall 高而过度 mask。为验证这个假设，我们跑了 top-1-only learned variant：

```text
fielddiff_learned_top1:
  use the same cross-model learned localizer
  select at most one learned-risk field per round
  no additional DLM training
```

配置：

- `configs/experiment_llada_fielddiff_learned_top1_cross_full.json`
- `configs/experiment_dream_fielddiff_learned_top1_cross_full.json`

由于 top-1 在两个模型上都退化，下面配置已准备但没有继续运行：

- `configs/experiment_llada_fielddiff_learned_top1_threshold055_cross_full.json`
- `configs/experiment_dream_fielddiff_learned_top1_threshold055_cross_full.json`

#### Top-1 BFCL 结果

| model | FieldDiff-Lite | Learned top-2 | Learned top-1 |
| --- | ---: | ---: | ---: |
| LLaDA | 16/121 | 14/121 | 8/121 |
| Dream | 54/144 | 62/144 | 45/144 |

过程与定位指标：

| model | method | field_parse_success_rate | localization precision | localization recall | top1 hit | avg_masked_fields |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | Learned top-2 | 0.774105 | 0.722222 | 0.581866 | 0.727273 | 1.856749 |
| LLaDA | Learned top-1 | 0.641873 | 0.732323 | 0.344300 | 0.727273 | 1.000000 |
| Dream | Learned top-2 | 0.935648 | 0.573413 | 0.663719 | 0.714286 | 1.793982 |
| Dream | Learned top-1 | 0.935185 | 0.625000 | 0.504478 | 0.714286 | 1.000000 |

配对分析：

| comparison | left success | right success | right-only | left-only | McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA learned top-2 vs top-1 | 14 | 8 | 2 | 8 | 0.109375 |
| LLaDA Lite vs learned top-1 | 16 | 8 | 6 | 14 | 0.115318 |
| LLaDA full_regen vs learned top-1 | 7 | 8 | 6 | 5 | 1.000000 |
| LLaDA grounded validator vs learned top-1 | 20 | 8 | 6 | 18 | 0.022656 |
| Dream learned top-2 vs top-1 | 62 | 45 | 7 | 24 | 0.003327 |
| Dream Lite vs learned top-1 | 54 | 45 | 13 | 22 | 0.175465 |
| Dream full_regen vs learned top-1 | 15 | 45 | 39 | 9 | 1.5222e-05 |
| Dream grounded validator vs learned top-1 | 54 | 45 | 13 | 22 | 0.175465 |

目录：

- `results/fielddiff_llada_learned_top1_cross_full`
- `results/fielddiff_llada_learned_top1_cross_full_report`
- `results/fielddiff_dream_learned_top1_cross_full`
- `results/fielddiff_dream_learned_top1_cross_full_report`
- `results/fielddiff_llada_learned_top1_paired_vs_top2`
- `results/fielddiff_dream_learned_top1_paired_vs_top2`
- `results/fielddiff_llada_learned_top1_paired_vs_lite`
- `results/fielddiff_dream_learned_top1_paired_vs_lite`
- `results/fielddiff_llada_learned_top1_paired_vs_fullregen`
- `results/fielddiff_dream_learned_top1_paired_vs_fullregen`
- `results/fielddiff_llada_learned_top1_paired_vs_grounded_validator`
- `results/fielddiff_dream_learned_top1_paired_vs_grounded_validator`

#### Top-1 解读

Top-1-only 不支持简单的 over-masking 假设：

- LLaDA drops from 14/121 to 8/121.
- Dream drops from 62/144 to 45/144, significantly worse than learned top-2
  with McNemar p=0.003327.
- Precision 略有提升，但 recall 明显下降。损失的 recall 对 repair 的伤害大于减少 mask 带来的收益。

因此，learned variant 的弱点并不只是“mask 的字段太多”。更强的解释是：

```text
FieldDiff-Learned 需要足够的 recall 来暴露所有与 repair 相关的字段，但 DLM field refilling operator 仍然不稳定。把 localizer 限制为 top-1 会减少 repair 机会，并使结果变差。
```

这强化了论文分析：no-gold FieldDiff 的瓶颈同时来自 localization recall 和 DLM field refilling 质量，而不是单个 scalar threshold。

## 四、FieldDiff-VR：候选生成与 verifier reranking 实验


日期：2026-06-11

本节记录 `fielddiff_vr` 相关实现与实验，并和 FieldDiff-validator、
FieldDiff-Lite、FieldDiff-Learned 结果区分。

### 方法

`fielddiff_vr` 对应 `planv8.md` 里的 training-free 增强：

```text
initial tool call + user prompt + schema
-> reverse-consistency / risk localizer 生成 structured mask sets
-> DLM 对每个 mask set 生成多个 field candidates
-> verifier 用 schema/function/grounding/reverse-consistency/preservation/residual-risk rerank
-> 选最高分 candidate 写回 field state
```

它不训练 localizer，不使用 gold feedback，不写 BFCL/NexusRaven 特定函数或字段规则。

本轮没有接入 AR verifier。`planv8.md` 把 AR verifier 标为可选，并建议优先保持纯 DLM 设置；因此主实验只跑
FieldDiff-VR 的 DLM candidate generation + generic verifier reranking。

### 实现

新增/修改：

- `src/toolremask/fielddiff_vr.py`
  - `reverse_consistency_risks`
  - `generate_structured_mask_sets`
  - `rerank_vr_candidates`
  - `update_state_with_candidate`
- `src/toolremask/fielddiff.py`
  - 新增 `fielddiff_vr`
  - no-gold schema-valid calls 继续通过 VR localizer 触发 repair
  - history 记录 `vr_mask_sets` / `vr_candidates`
  - process metrics 记录 `avg_vr_candidates_per_round` / `avg_vr_mask_sets_per_round`
- `src/toolremask/repair_loop.py`
  - 透传 `fielddiff_vr_config`
- `scripts/run_bfcl_subset.py`
  - 读取并透传 `fielddiff_vr`
- `src/toolremask/metrics.py`
  - 汇总 VR process metrics
- configs:
  - `configs/experiment_llada_fielddiff_vr_full.json`
  - `configs/experiment_dream_fielddiff_vr_full.json`
  - `configs/experiment_nexusraven_llada_fielddiff_vr.json`
  - `configs/experiment_nexusraven_dream_fielddiff_vr.json`

主要配置：

```json
{
  "max_mask_sets": 3,
  "max_fields_per_set": 3,
  "candidates_per_set": 3
}
```

验证：

```text
PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src \
/ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q

114 passed in 4.19s
```

### 完整结果

#### BFCL failure pool 结果

| model | full_regen | grounded validator | FieldDiff-Lite | FieldDiff-Learned | FieldDiff-VR | gold validator upper |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 7/121 | 20/121 | 16/121 | 14/121 | 14/121 | 42/121 |
| Dream | 15/144 | 54/144 | 54/144 | 62/144 | 61/144 | 102/144 |

过程指标：

| model | field_parse_success_rate | avg_vr_candidates_per_round | avg_vr_mask_sets_per_round | localization precision | localization recall | top1 hit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 0.671488 | 5.198347 | 1.798898 | 0.717172 | 0.382443 | 0.717172 |
| Dream | 0.965278 | 5.565972 | 1.873843 | 0.654762 | 0.538832 | 0.702381 |

Paired analysis, right method = `fielddiff_vr`:

| model | left method | left success | VR success | right-only | left-only | McNemar p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | full_regen | 7 | 14 | 10 | 3 | 0.092285 |
| LLaDA | grounded validator | 20 | 14 | 3 | 9 | 0.145996 |
| LLaDA | FieldDiff-Lite | 16 | 14 | 3 | 5 | 0.726562 |
| LLaDA | FieldDiff-Learned | 14 | 14 | 9 | 9 | 1.000000 |
| Dream | full_regen | 15 | 61 | 54 | 8 | 1.709e-09 |
| Dream | grounded validator | 54 | 61 | 12 | 5 | 0.143463 |
| Dream | FieldDiff-Lite | 54 | 61 | 13 | 6 | 0.167068 |
| Dream | FieldDiff-Learned | 62 | 61 | 16 | 17 | 1.000000 |

#### NexusRaven failure pool 结果

| model | full_regen | grounded validator | FieldDiff-Lite | FieldDiff-Learned | FieldDiff-VR |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 3/73 | 5/73 | 5/73 | 4/73 | 7/73 |
| Dream | 10/93 | 17/93 | 13/93 | 19/93 | 22/93 |

过程指标：

| model | field_parse_success_rate | avg_vr_candidates_per_round | avg_vr_mask_sets_per_round | localization precision | localization recall | top1 hit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA | 1.000000 | 4.171233 | 1.390411 | 0.233333 | 0.292308 | 0.276923 |
| Dream | 0.991935 | 5.215054 | 1.756272 | 0.593202 | 0.576096 | 0.750000 |

Paired analysis, right method = `fielddiff_vr`:

| model | left method | left success | VR success | right-only | left-only | McNemar p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| LLaDA | full_regen | 3 | 7 | 5 | 1 | 0.218750 |
| LLaDA | grounded validator | 5 | 7 | 4 | 2 | 0.687500 |
| LLaDA | FieldDiff-Lite | 5 | 7 | 5 | 3 | 0.726562 |
| LLaDA | FieldDiff-Learned | 4 | 7 | 4 | 1 | 0.375000 |
| Dream | full_regen | 10 | 22 | 16 | 4 | 0.011818 |
| Dream | grounded validator | 17 | 22 | 10 | 5 | 0.301758 |
| Dream | FieldDiff-Lite | 13 | 22 | 10 | 1 | 0.011719 |
| Dream | FieldDiff-Learned | 19 | 22 | 7 | 4 | 0.548828 |

### 解读

FieldDiff-VR 的结果喜忧参半，但有价值：

- Dream 上有效：BFCL 从 grounded/Lite 的 54/144 提到 61/144；NexusRaven 从 Lite 的 13/93、grounded 的 17/93、Learned 的 19/93 提到 22/93。
- Dream 上对 full_regen 的提升显著：BFCL p=1.709e-09，NexusRaven p=0.011818。
- NexusRaven Dream 上对 Lite 的提升显著：13/93 -> 22/93，p=0.011719。
- LLaDA 上不够好：BFCL 只有 14/121，低于 grounded validator 的 20/121 和 Lite 的 16/121；NexusRaven 是 7/73，方向正向但不显著。
- VR 提高了过程可解释性：每轮平均生成约 4-6 个候选、1.4-1.9 个 mask set，并保留候选 score/history，能证明这是 test-time candidate repair flow，不是单次 prompt。

当前结论：

```text
FieldDiff-VR 是一个对 Dream 有用的 training-free no-gold 增强，并在 NexusRaven 上显示跨 benchmark 正向收益；但它不能普遍替代 grounded no-gold validator 或 learned localizer。它的主要价值是作为 verifier-ranked candidate repair module，尤其适用于 DLM field candidates 可解析且语义多样的场景。
```

论文写法建议：

- 不要把 VR 写成主表唯一最强方法。
- 可以把 VR 作为 no-gold test-time search/reranking extension：
  - Dream/BFCL：比 grounded/Lite 多 7 个成功；
  - Dream/NexusRaven：跨数据集比 full_regen/Lite 显著更强；
  - LLaDA 作为 limitation，说明 candidate quality / verifier selection 对模型敏感。
- 主 claim 仍应保持：
  `validator-localized field denoising` 是最强核心结果；
  no-gold 方法包括 Lite/Learned/VR，揭示 autonomous localization 与 candidate selection 是主要瓶颈。

### 产物

Predictions 与 reports：

- `results/fielddiff_llada_vr_full`
- `results/fielddiff_llada_vr_full_report`
- `results/fielddiff_dream_vr_full`
- `results/fielddiff_dream_vr_full_report`
- `results/nexusraven_llada_fielddiff_vr`
- `results/nexusraven_llada_fielddiff_vr_report`
- `results/nexusraven_dream_fielddiff_vr`
- `results/nexusraven_dream_fielddiff_vr_report`

配对分析：

- `results/fielddiff_llada_vr_paired_vs_fullregen`
- `results/fielddiff_llada_vr_paired_vs_grounded_validator`
- `results/fielddiff_llada_vr_paired_vs_lite`
- `results/fielddiff_llada_vr_paired_vs_learned`
- `results/fielddiff_dream_vr_paired_vs_fullregen`
- `results/fielddiff_dream_vr_paired_vs_grounded_validator`
- `results/fielddiff_dream_vr_paired_vs_lite`
- `results/fielddiff_dream_vr_paired_vs_learned`
- `results/nexusraven_llada_vr_paired_vs_fullregen`
- `results/nexusraven_llada_vr_paired_vs_grounded_validator`
- `results/nexusraven_llada_vr_paired_vs_lite`
- `results/nexusraven_llada_vr_paired_vs_learned`
- `results/nexusraven_dream_vr_paired_vs_fullregen`
- `results/nexusraven_dream_vr_paired_vs_grounded_validator`
- `results/nexusraven_dream_vr_paired_vs_lite`
- `results/nexusraven_dream_vr_paired_vs_learned`

## 五、FieldDiff-VR-AR：Qwen 自回归 verifier 实验


日期：2026-06-11

本节记录 `fielddiff_vr_ar` 的实现、smoke 验证和 Dream full-pool
实验，并和纯 `fielddiff_vr` full results 区分。

### 方法

`fielddiff_vr_ar` 是 `FieldDiff-VR` 的双模型 verifier 扩展：

```text
LLaDA / Dream DLM
-> 生成 structured mask sets 和多个 field candidates
-> 先用 generic verifier 得到 base_score
-> 取 base_score top-N candidates
-> Qwen AR verifier 输出 {"score": 0..1, "reason": "..."}
-> final_score = base_score + ar_weight * ar_score
-> 选 final_score 最高的 candidate 写回 field state
```

和纯 `fielddiff_vr` 的区别：

- 纯 VR：只用 schema / grounding / reverse consistency / preservation / residual risk。
- VR-AR：在纯 VR 分数上额外加入 Qwen 自回归 verifier 分数。

当前默认配置：

```json
{
  "ar_verifier": {
    "enabled": true,
    "mode": "causal_lm",
    "weight": 2.0,
    "max_candidates": 3,
    "model": {
      "name": "models/Qwen__Qwen3-8B",
      "max_new_tokens": 64,
      "temperature": 0.0
    }
  }
}
```

### 实现

新增/修改：

- `src/toolremask/fielddiff_vr.py`
  - `parse_ar_verifier_score`
  - AR verifier prompt
  - rerank 时对 base-score top-N candidates 调用 verifier
  - `components.ar_verifier`、`ar_verifier_raw`、`ar_verifier_latency_s`
- `src/toolremask/fielddiff.py`
  - 新增独立方法名 `fielddiff_vr_ar`
  - 透传 `fielddiff_vr_verifier_adapter`
  - 记录 `ar_verifier_enabled`
  - 新增 process metric `avg_ar_verifier_scored_candidates_per_round`
- `src/toolremask/repair_loop.py`
  - 透传第二 adapter
- `scripts/run_bfcl_subset.py`
  - 根据 `fielddiff_vr.ar_verifier` 构建 Qwen `CausalLMAdapter`
- `src/toolremask/metrics.py`
  - 汇总 AR verifier process metric
- configs:
  - `configs/experiment_llada_fielddiff_vr_ar_full.json`
  - `configs/experiment_dream_fielddiff_vr_ar_full.json`
  - `configs/experiment_nexusraven_llada_fielddiff_vr_ar.json`
  - `configs/experiment_nexusraven_dream_fielddiff_vr_ar.json`

### 测试

验证命令：

```text
PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src \
/ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q

117 passed in 5.45s
```

新增测试覆盖：

- AR verifier JSON / numeric score parsing。
- AR score 可以改变 VR candidate rerank 结果。
- `fielddiff_vr_ar` 使用外部 verifier adapter，且 history 记录 `components.ar_verifier`。

### Smoke 结果

已跑两个 1-case smoke，验证 LLaDA/Dream + Qwen 双模型路径都能加载和落盘。

| model | cases | success | avg_ar_verifier_scored_candidates_per_round | avg_vr_candidates_per_round |
| --- | ---: | ---: | ---: | ---: |
| LLaDA + Qwen | 1 | 0/1 | 3.000000 | 5.000000 |
| Dream + Qwen | 1 | 1/1 | 3.000000 | 3.000000 |

Smoke 产物：

- `results/fielddiff_llada_vr_ar_smoke`
- `results/fielddiff_llada_vr_ar_smoke_report`
- `results/fielddiff_dream_vr_ar_smoke`
- `results/fielddiff_dream_vr_ar_smoke_report`

### Dream 完整 pool 结果

已在两个 Dream failure pool 上跑完 full-pool VR-AR：

| dataset | method | cases | success | field_parse_success_rate | avg_vr_candidates_per_round | avg_ar_verifier_scored_candidates_per_round | average_latency_s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BFCL failure pool | `fielddiff_vr_ar` | 144 | 61/144 (0.423611) | 0.965278 | 5.565972 | 3.000000 | 74.731327 |
| NexusRaven failure pool | `fielddiff_vr_ar` | 93 | 22/93 (0.236559) | 0.991935 | 5.215054 | 3.000000 | 75.848440 |

产物：

- `results/fielddiff_dream_vr_ar_full`
- `results/fielddiff_dream_vr_ar_full_report`
- `results/nexusraven_dream_fielddiff_vr_ar`
- `results/nexusraven_dream_fielddiff_vr_ar_report`

### 与纯 VR 的对比

VR-AR 和纯 `fielddiff_vr` 在两个 Dream full pools 上成功集合完全相同。
也就是说，Qwen AR verifier 被实际调用了，但没有改变最终 repair 结果。

| dataset | pure VR | VR-AR | right_only | left_only | McNemar p | pure VR latency | VR-AR latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BFCL failure pool | 61/144 | 61/144 | 0 | 0 | 1.000000 | 68.095084 | 74.731327 |
| NexusRaven failure pool | 22/93 | 22/93 | 0 | 0 | 1.000000 | 69.221511 | 75.848440 |

配对分析产物：

- `results/fielddiff_dream_vr_ar_paired_vs_vr`
- `results/nexusraven_dream_vr_ar_paired_vs_vr`

解读：

- 当前配置下，Qwen AR verifier 没有带来额外成功 case。
- AR verifier 增加了每个 case 约 6.6 秒平均延迟。
- 这说明 pure VR 的 base score 已经决定了最终候选排序，或者当前 AR prompt/weight 对候选间语义差异不敏感。
- 因此 VR-AR 不适合作为主方法，应作为 negative/appendix experiment 保留。

### 与其他 no-gold baseline 的对比

虽然 VR-AR 不优于纯 VR，但它继承了 VR 相对 Lite/full_regen 的提升。
这部分不能被解读为 AR verifier 的贡献，只能说明 VR-family candidate search
强于更轻量的 no-gold baseline。

| dataset | baseline | baseline success | VR-AR success | right_only | left_only | McNemar p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BFCL failure pool | `fielddiff_lite` | 54/144 | 61/144 | 13 | 6 | 0.167068 |
| BFCL failure pool | `full_regen` | 15/144 | 61/144 | 54 | 8 | 1.70933e-09 |
| NexusRaven failure pool | `fielddiff_lite` | 13/93 | 22/93 | 10 | 1 | 0.0117188 |
| NexusRaven failure pool | `full_regen` | 10/93 | 22/93 | 16 | 4 | 0.0118179 |

配对分析产物：

- `results/fielddiff_dream_vr_ar_paired_vs_lite`
- `results/fielddiff_dream_vr_ar_paired_vs_fullregen`
- `results/nexusraven_dream_vr_ar_paired_vs_lite`
- `results/nexusraven_dream_vr_ar_paired_vs_fullregen`

### 状态

`fielddiff_vr_ar` 已实现并通过单测、smoke 和 Dream full-pool 验证。
当前结论是：

- 作为双模型 reranker，VR-AR 路径是可运行的，且每轮稳定评分 3 个候选。
- 在 Dream BFCL 和 Dream NexusRaven full pools 上，VR-AR 与纯 VR 完全打平。
- VR-AR 增加延迟但没有提升成功率，所以不建议进入主表主方法。
- 论文里更合理的定位是：AR verifier negative result / appendix，主线仍然是 `FieldDiff-validator`、`FieldDiff-Lite`、`FieldDiff-VR` 和 learned/self-localized variants。

暂不建议继续跑 LLaDA full-pool VR-AR，除非需要完整负结果矩阵。
理由是 Dream 上 AR verifier 已经没有改变任何 paired outcome，而 LLaDA pure VR
本身更弱，继续 full-pool VR-AR 的边际信息量较低、成本较高。

## 六、Planv9：candidate oracle、CSA、call-list 与 correction SFT

日期：2026-06-11

本节记录 `planv9.md` 中三个方向的完整执行结果，并和前面 FieldDiff 主线区分：

- A. Candidate Oracle Analysis + Candidate-Set-Aware VR：已完成离线 oracle 分析、实现 `fielddiff_vr_csa`，并在 BFCL / NexusRaven 四个 full repair pools 上跑完。
- B. Call-list FieldDiff：已完成 parallel / nested / multi-intent 数据可行性 probe；当前 `FieldState`、runner 和 evaluator 仍是 single-call 抽象，因此本轮不声称完成 call-list repair。
- C. 跨工具/跨数据集 correction-aware SFT：已完成训练数据构造；当前环境缺少 `peft`、`trl`、`datasets`，因此本轮不做不可复现的 LoRA/SFT 训练。

### A. Candidate oracle analysis

目的：判断 `FieldDiff-VR` 的失败主要来自候选生成没有覆盖正确答案，还是候选集中存在正确答案但 reranker 没选中。

做法：

```text
对每个 VR full-pool case：
  读取 history[*].vr_candidates
  离线用 gold evaluator 检查每个 candidate 是否正确
  candidate_oracle_success = 任一候选正确
```

注意：candidate oracle 只用于离线诊断，不作为 no-gold repair 方法结果。

| dataset | model | pure VR | candidate oracle | oracle gap | generation miss | rerank gap | avg unique candidates | candidate-level success |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BFCL | LLaDA | 14/121 | 18/121 | +4 | 103 | 4 | 1.818182 | 0.057491 |
| BFCL | Dream | 61/144 | 68/144 | +7 | 75 | 8 | 2.750000 | 0.246554 |
| NexusRaven | LLaDA | 7/73 | 8/73 | +1 | 65 | 1 | 1.876712 | 0.070370 |
| NexusRaven | Dream | 22/93 | 26/93 | +4 | 67 | 4 | 3.053763 | 0.174528 |

产物：

- `results/fielddiff_llada_vr_candidate_oracle`
- `results/fielddiff_dream_vr_candidate_oracle`
- `results/nexusraven_llada_vr_candidate_oracle`
- `results/nexusraven_dream_vr_candidate_oracle`

解读：

- 四个 pool 的 oracle gap 都很小：LLaDA BFCL +4，Dream BFCL +7，NexusRaven LLaDA +1，NexusRaven Dream +4。
- 主要失败来自 generation miss，而不是 reranker miss。尤其 LLaDA 两个 pool 的 generation miss 分别是 103/121 和 65/73。
- 因此继续调 reranker 的上限有限；更关键的后续方向是改 mask-set proposal、candidate generation 或直接增强 DLM 的字段生成能力。

### B. Candidate-Set-Aware VR

实现：新增 `fielddiff_vr_csa`，在纯 `fielddiff_vr` 的候选 rerank 分数中加入 candidate-set consensus signal。

关键改动：

- `src/toolremask/fielddiff_vr.py`
  - `rerank_vr_candidates(...)` 新增 `candidate_set_weight`
  - 新增 `_apply_candidate_set_scores`
  - history 中记录 `components.candidate_set_consensus`
- `src/toolremask/fielddiff.py`
  - 新增方法名 `fielddiff_vr_csa`
  - 配置支持 `candidate_set_weight`
  - history 中记录 `candidate_set_rerank_enabled`
- `tests/test_fielddiff_vr.py`
  - 新增 `test_reranker_can_use_candidate_set_consensus`

配置：

- `configs/experiment_llada_fielddiff_vr_csa_full.json`
- `configs/experiment_dream_fielddiff_vr_csa_full.json`
- `configs/experiment_nexusraven_llada_fielddiff_vr_csa.json`
- `configs/experiment_nexusraven_dream_fielddiff_vr_csa.json`

#### CSA full-pool 结果

| dataset | model | pure VR | VR-CSA | argument_f1 | field_parse_success_rate | avg_vr_candidates_per_round | avg_latency_s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BFCL | LLaDA | 14/121 | 14/121 | 0.344845 | 0.671488 | 5.231405 | 68.415244 |
| BFCL | Dream | 61/144 | 61/144 | 0.619147 | 0.965278 | 5.565972 | 68.066946 |
| NexusRaven | LLaDA | 7/73 | 7/73 | 0.655316 | 1.000000 | 4.171233 | 54.582901 |
| NexusRaven | Dream | 22/93 | 22/93 | 0.676805 | 0.991935 | 5.215054 | 68.837161 |

#### CSA 与纯 VR 的配对分析

| dataset | model | pure VR | VR-CSA | right_only | left_only | McNemar p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BFCL | LLaDA | 14/121 | 14/121 | 0 | 0 | 1.000000 |
| BFCL | Dream | 61/144 | 61/144 | 0 | 0 | 1.000000 |
| NexusRaven | LLaDA | 7/73 | 7/73 | 0 | 0 | 1.000000 |
| NexusRaven | Dream | 22/93 | 22/93 | 0 | 0 | 1.000000 |

产物：

- `results/fielddiff_llada_vr_csa_full`
- `results/fielddiff_llada_vr_csa_full_report`
- `results/fielddiff_llada_vr_csa_paired_vs_vr`
- `results/fielddiff_dream_vr_csa_full`
- `results/fielddiff_dream_vr_csa_full_report`
- `results/fielddiff_dream_vr_csa_paired_vs_vr`
- `results/nexusraven_llada_fielddiff_vr_csa`
- `results/nexusraven_llada_fielddiff_vr_csa_report`
- `results/nexusraven_llada_vr_csa_paired_vs_vr`
- `results/nexusraven_dream_fielddiff_vr_csa`
- `results/nexusraven_dream_fielddiff_vr_csa_report`
- `results/nexusraven_dream_vr_csa_paired_vs_vr`

结论：

- `fielddiff_vr_csa` 在四个 full pools 上均与纯 `fielddiff_vr` 完全同胜负。
- 该结果和 candidate oracle 分析一致：当前 VR 的主要瓶颈不是 rerank score 缺少 candidate-set consensus，而是候选集合本身经常没有正确答案。
- 因此 CSA 不建议进入主表主方法，可作为 planv9 negative result / diagnostic result 保留。

### C. Call-list FieldDiff 可行性 probe

`planv9.md` 建议把 single-call field state：

```text
name
arguments.x
arguments.y
```

扩展为 call-list field state：

```text
calls[0].name
calls[0].arguments.x
calls[1].name
calls[1].arguments.y
```

这方向是方法上有价值的，但当前代码核心抽象仍是 single-call：

- `FieldState` 表达单个 `{name, arguments}`。
- `validate_tool_call` 假定单个 function call。
- `run_bfcl_subset.py` 和现有 metrics/report 以单个 `final_text`/`repair_success` 为主。

本轮先做了数据可行性分析，覆盖 BFCL parallel / parallel_multiple 和 NexusRaven parallel / nested 样本。

| source | cases | gold_calls | multi_call_cases | single_call_cases / parseable_cases | notes |
| --- | ---: | ---: | ---: | ---: | --- |
| BFCL parallel sample | 200 | 518 | 200 | 0 | 全部是 multi-call |
| NexusRaven parallel/nested sample | 70 | 190 | 70 | 70 parseable | 59 nested，21 parallel |
| combined | 270 | 708 | 270 | 0 single-call compatible | max calls per case = 6 |

产物：

- `scripts/analyze_call_list_feasibility.py`
- `results/fielddiff_call_list_feasibility`

结论：

- call-list 是真实且重要的扩展方向：probe 中 270/270 都不是 single-call compatible。
- 但它需要重构 state space、validator、serialization、metrics 和 runner；不能用当前 single-call FieldDiff 直接声明支持 parallel/nested。
- 论文中可把 call-list 写为 future work 或 limitation，不应混入当前 full-pool repair success 主表。

### D. Correction-aware SFT 数据准备

`planv9.md` 的第三条方向是用跨工具/跨数据集 correction 数据训练 localizer / repair model。本轮完成了可复现数据构造，但没有训练模型。

依赖检查：

| package | status |
| --- | --- |
| `peft` | missing |
| `trl` | missing |
| `datasets` | missing |
| `accelerate` | present |
| `transformers` | present |
| `torch` | present |

数据构造形式：

```text
prompt + schema + initial failed call + validator feedback -> gold JSON call
```

构造结果：

| metric | value |
| --- | ---: |
| examples | 431 |
| train_examples | 335 |
| eval_examples | 96 |
| BFCL examples | 265 |
| NexusRaven examples | 166 |
| LLaDA-source examples | 194 |
| Dream-source examples | 237 |
| avg_prompt_chars | 1897.397 |
| max_prompt_chars | 3770 |

按 vanilla error type：

| error_type | examples |
| --- | ---: |
| function_selection_error | 155 |
| json_syntax | 37 |
| missing_required_arg | 47 |
| schema_error | 40 |
| semantic_mismatch | 152 |

产物：

- `scripts/prepare_correction_sft_data.py`
- `results/fielddiff_correction_sft_data`

结论：

- SFT 路线的数据已经可复现准备好，覆盖 BFCL 与 NexusRaven、LLaDA 与 Dream 来源失败。
- 当前环境缺少训练所需依赖，因此本轮不把 SFT 写成实验成功或失败，只写为 blocked training route。
- 如果后续要继续，建议先补依赖并做 held-out tool split，避免 correction SFT 变成对已见工具的记忆。

### Planv9 总结

Planv9 的完整执行后，最稳结论是：

1. Candidate oracle 显示 VR 的主要瓶颈是 candidate generation miss，不是 reranker。
2. Candidate-Set-Aware VR 在四个 full pools 上与纯 VR 完全同胜负，是清晰的负结果。
3. Call-list FieldDiff 是必要的下一代抽象，但当前工程栈仍是 single-call，需单独重构后再跑。
4. Correction-aware SFT 数据已经准备好，但训练依赖缺失，本轮只记录数据准备和阻塞条件。

因此，planv9 没有产生新的强主方法；它加强的是诊断结论：**no-gold FieldDiff 的下一步不应继续微调 reranker，而应优先解决候选生成覆盖率、call-list state space，或通过 correction-aware training 提升字段生成/定位能力。**

---

## 十一、CallList-FieldDiff：BFCL parallel / multi-call 完整实验

> 本节是 planv9 feasibility probe 之后新增的完整实现与实验结果，和前面的 single-call BFCL / NexusRaven / VR-AR 结果区分。前面 “Call-list FieldDiff 可行性 probe” 的结论只描述当时尚未重构 state space 的状态；本节记录已经完成 call-list state、validator、parser、metrics 和 runner 后的 full experiment。

### 11.1 方法与实现

新增 call-list FieldDiff 路径，保持原 single-call FieldDiff 不变。输出统一表示为：

```json
{"calls":[{"name":"...","arguments":{...}}]}
```

字段路径从 single-call 的：

```text
name
arguments.x
```

扩展为：

```text
calls[0].name
calls[0].arguments.x
calls[1].name
calls[1].arguments.y
```

新增模块：

- `src/toolremask/call_list_types.py`
- `src/toolremask/call_list_validation.py`
- `src/toolremask/call_list_metrics.py`
- `src/toolremask/call_list_state.py`
- `src/toolremask/call_list_parser.py`
- `src/toolremask/call_list_prompt.py`
- `src/toolremask/call_list_fielddiff.py`

新增 runner / config / tests：

- `scripts/prepare_call_list_bfcl_pool.py`
- `scripts/run_call_list_experiment.py`
- `configs/experiment_call_list_bfcl_llada.json`
- `configs/experiment_call_list_bfcl_dream.json`
- `tests/test_call_list_validation.py`
- `tests/test_call_list_state.py`
- `tests/test_call_list_fielddiff.py`
- `tests/test_call_list_runner_utils.py`

call-list validator 支持：

- full call-list object：`{"calls":[...]}`
- single `{name, arguments}` fallback
- order-insensitive gold matching
- duplicate same-function alignment
- call count mismatch
- schema / type / missing required arg
- semantic mismatch paths

本轮方法：

| method | 说明 |
| --- | --- |
| `call_list_vanilla` | 初始 call-list 生成，不修复 |
| `call_list_full_regen` | 出错后完整重新生成 call list |
| `call_list_fielddiff_validator` | gold/localized validator 指出错误 call/field 后，只 remask 对应字段 |
| `call_list_fielddiff_lite` | no-gold lightweight self-localized repair |

### 11.2 数据与运行

数据来自 BFCL `parallel` + `parallel_multiple`，构造为 call-list repair pool。

| dataset | cases | predictions per model | methods |
| --- | ---: | ---: | --- |
| BFCL parallel + parallel_multiple | 400 | 1600 | vanilla / full_regen / validator / lite |

产物：

- `data/call_list_bfcl_parallel_pool.jsonl`
- `results/call_list_llada_full/predictions.jsonl`
- `results/call_list_llada_full/metrics.json`
- `results/call_list_dream_full/predictions.jsonl`
- `results/call_list_dream_full/metrics.json`

### 11.3 LLaDA full 结果

| method | success | call_argument_f1 | call_name_f1 | call_count_acc | json_validity | schema_validity | field_parse_success_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `call_list_vanilla` | 184/400 = 0.4600 | 0.644913 | 0.811198 | 0.6575 | 0.9775 | 0.9650 | 0.000000 |
| `call_list_full_regen` | 205/400 = 0.5125 | 0.688183 | 0.835472 | 0.7100 | 0.9775 | 0.9625 | 0.000000 |
| `call_list_fielddiff_validator` | **219/400 = 0.5475** | **0.843193** | **0.960286** | **0.9800** | **1.0000** | 0.9375 | 0.663580 |
| `call_list_fielddiff_lite` | 187/400 = 0.4675 | 0.648161 | 0.814532 | 0.6450 | **1.0000** | **0.9950** | 0.435811 |

LLaDA paired analysis：

| comparison | left | right | right_only | left_only | paired diff | 95% CI | McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| vanilla vs validator | 184/400 | 219/400 | 35 | 0 | +0.0875 | [0.0600, 0.1150] | 5.82077e-11 |
| full_regen vs validator | 205/400 | 219/400 | 32 | 18 | +0.0350 | [0.0000, 0.0700] | 0.0649086 |
| lite vs validator | 187/400 | 219/400 | 34 | 2 | +0.0800 | [0.0525, 0.1100] | 1.94123e-08 |
| full_regen vs lite | 205/400 | 187/400 | 8 | 26 | -0.0450 | [-0.0750, -0.0175] | 0.00293506 |

LLaDA 结论：

- `call_list_fielddiff_validator` 相对 vanilla 有显著提升，说明 call-list field state + localized remask 能处理真实 parallel / multi-call 输出。
- 相对 `full_regen`，validator 的绝对提升为 +14/400，McNemar p=0.0649，趋势为正但没有达到 0.05 显著性。
- `call_list_fielddiff_lite` 在 LLaDA 上弱于 `full_regen`，说明 no-gold call-list localization 仍不够强，不能作为 LLaDA call-list 主结果。
- validator 的 `call_argument_f1`、`call_name_f1` 和 `call_count_acc` 提升明显，证明收益不只来自 JSON 格式修复。

### 11.4 Dream full 结果

| method | success | call_argument_f1 | call_name_f1 | call_count_acc | json_validity | schema_validity | field_parse_success_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `call_list_vanilla` | 15/400 = 0.0375 | 0.153685 | 0.335417 | 0.7350 | 0.6075 | 0.4625 | 0.000000 |
| `call_list_full_regen` | 26/400 = 0.0650 | 0.184829 | 0.384952 | 0.7000 | 0.6375 | 0.4975 | 0.000000 |
| `call_list_fielddiff_validator` | **71/400 = 0.1775** | **0.455746** | **0.802167** | **1.0000** | **1.0000** | 0.6400 | 0.726840 |
| `call_list_fielddiff_lite` | 22/400 = 0.0550 | 0.279792 | 0.522778 | 0.3325 | **1.0000** | **0.9400** | 0.737762 |

Dream paired analysis：

| comparison | left | right | right_only | left_only | paired diff | 95% CI | McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| vanilla vs validator | 15/400 | 71/400 | 56 | 0 | +0.1400 | [0.1050, 0.1750] | 2.77556e-17 |
| full_regen vs validator | 26/400 | 71/400 | 54 | 9 | +0.1125 | [0.0750, 0.1500] | 6.10828e-09 |
| lite vs validator | 22/400 | 71/400 | 49 | 0 | +0.1225 | [0.0900, 0.1550] | 3.55271e-15 |
| full_regen vs lite | 26/400 | 22/400 | 13 | 17 | -0.0100 | [-0.0375, 0.0175] | 0.584665 |

Dream 结论：

- `call_list_fielddiff_validator` 是强正结果：71/400，明显超过 vanilla 的 15/400 和 full_regen 的 26/400。
- 相对 `full_regen`，validator 的 paired diff 为 +0.1125，McNemar p=6.10828e-09，显著。
- validator 保持 JSON validity 1.0，并把 call_count_accuracy 提升到 1.0，说明 call-list state 的结构控制有效。
- `call_list_fielddiff_lite` 没超过 `full_regen`，但 JSON/schema 稳定性明显更好；当前 no-gold call-list localizer 仍是弱项。

### 11.5 Failure-only repair 口径

上面的 `success` 是 400 条全量 call-list case 的 executable accuracy，包含 initial already-correct cases。为了和前面的 single-call failure-pool repair 口径对齐，这里单独报告 initial failed cases 上的修复成功数。

| model | initial failed cases | full_regen repair | call_list_fielddiff_validator repair | call_list_fielddiff_lite repair |
| --- | ---: | ---: | ---: | ---: |
| LLaDA | 216 | 26/216 = 0.1204 | **35/216 = 0.1620** | 5/216 = 0.0231 |
| Dream | 385 | 18/385 = 0.0468 | **56/385 = 0.1455** | 7/385 = 0.0182 |

Failure-only 结论：

- Dream 上 validator 的 repair-only 增益很清楚：56/385，高于 full_regen 的 18/385。
- LLaDA 上 validator 也高于 full_regen：35/216 vs 26/216，但和全量 paired analysis 一样，幅度小于 Dream。
- no-gold lite 在 failure-only 口径下很弱：LLaDA 5/216，Dream 7/385。call-list no-gold localization 仍是当前最大短板。

主要错误类型分布：

| model | method | top remaining errors |
| --- | --- | --- |
| LLaDA | full_regen | semantic_mismatch 179, json_syntax 9, schema_error 3 |
| LLaDA | validator | semantic_mismatch 140, missing_required_arg 23, function_selection_error 16 |
| LLaDA | lite | semantic_mismatch 203, function_selection_error 8, schema_error 2 |
| Dream | full_regen | semantic_mismatch 150, json_syntax 145, missing_required_arg 43 |
| Dream | validator | missing_required_arg 137, function_selection_error 104, semantic_mismatch 81 |
| Dream | lite | semantic_mismatch 299, function_selection_error 55, missing_required_arg 19 |

### 11.6 NexusRaven call-list 外部 nested/parallel fast stress 结果

为补外部 multi-call 数据集，本轮新增 NexusRaven call-list pool 构造路径，覆盖 `VirusTotalMultiple` 和 `CVECPE_nested`：

| split | cases | gold calls | nested cases | parallel cases | functions per case |
| --- | ---: | ---: | ---: | ---: | ---: |
| NexusRaven call-list | 126 | 336 | 115 | 11 | 8 |
| NexusRaven call-list fast | 126 | 336 | 115 | 11 | 6 |

新增产物：

- `scripts/prepare_nexusraven_call_list_pool.py`
- `data/call_list_nexusraven_pool.jsonl`
- `data/call_list_nexusraven_pool_fast.jsonl`
- `configs/experiment_call_list_nexusraven_llada.json`
- `configs/experiment_call_list_nexusraven_dream.json`
- `configs/experiment_call_list_nexusraven_llada_fast.json`
- `configs/experiment_call_list_nexusraven_dream_fast.json`
- `results/call_list_nexusraven_llada_fast_full/predictions.jsonl`
- `results/call_list_nexusraven_llada_fast_full/metrics.json`
- `results/call_list_nexusraven_dream_fast_full/predictions.jsonl`
- `results/call_list_nexusraven_dream_fast_full/metrics.json`
- `tests/test_nexusraven_call_list_pool.py`

实现细节：

- nested dependency 统一表示为 `{"ref_call": <zero-based call index>}`。
- schema 支持 positional alias，例如 `arg0` / `arg1`，用于匹配 NexusRaven 的 positional function calls。
- 对 nested 引用字段使用 union type，例如 `["array", "object"]`，因此 `{"ref_call":0}` 可以通过 schema 和 field parser。
- 每条 case 使用 deterministic schema pruning：保留 gold functions，再加入同域 distractors，固定为 8 个 functions；这是为了避免 full-domain NexusRaven schema 造成 DLM prompt 过长。
- fast setting 进一步把 schema pruning 缩到 6 个 functions/case，并使用 `max_rounds=1`、`steps=64`。Dream 使用 `max_new_tokens=256`，LLaDA 使用 `gen_length=128`。这是 NexusRaven nested stress 的低成本设置，不和 BFCL full call-list 主配置等强度比较。

当前状态：

- pool 构造完成，126/126 gold call-list 都能通过本地 validator。
- 原 full prompt 设置下 LLaDA 1-case / 3-case smoke 成本过高；本轮改用 fast setting 跑完 Dream 与 LLaDA full pool。
- 每个模型 126 cases × 4 methods，共 504 条 prediction，runner 使用 `--resume` 增量写入；两个模型均已完整跑完。

Dream fast stress 结果：

| method | success | call_argument_f1 | call_name_f1 | call_count_acc | json_validity | schema_validity | field_parse_success_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `call_list_vanilla` | 0/126 = 0.0000 | 0.017498 | 0.200038 | 0.857143 | 0.468254 | 0.261905 | 0.000000 |
| `call_list_full_regen` | 0/126 = 0.0000 | 0.018406 | 0.221996 | 0.841270 | 0.484127 | 0.253968 | 0.000000 |
| `call_list_fielddiff_validator` | 0/126 = 0.0000 | 0.016090 | **0.336640** | **1.000000** | **1.000000** | 0.928571 | **0.436508** |
| `call_list_fielddiff_lite` | 0/126 = 0.0000 | **0.020427** | 0.205329 | 0.722222 | **1.000000** | **0.944444** | 0.142857 |

LLaDA fast stress 结果：

| method | success | call_argument_f1 | call_name_f1 | call_count_acc | json_validity | schema_validity | field_parse_success_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `call_list_vanilla` | 0/126 = 0.0000 | 0.067442 | 0.421769 | 0.769841 | 0.658730 | 0.269841 | 0.000000 |
| `call_list_full_regen` | 0/126 = 0.0000 | 0.111356 | **0.547128** | 0.753968 | 0.753968 | 0.349206 | 0.000000 |
| `call_list_fielddiff_validator` | 0/126 = 0.0000 | **0.119462** | 0.449339 | **0.968254** | **1.000000** | 0.928571 | 0.285714 |
| `call_list_fielddiff_lite` | 0/126 = 0.0000 | 0.115238 | 0.495200 | 0.412698 | **1.000000** | **0.928571** | **0.327586** |

主要错误类型分布：

| model | method | top remaining errors |
| --- | --- | --- |
| Dream | vanilla | json_syntax 67, schema_error 26, semantic_mismatch 18, function_selection_error 15 |
| Dream | full_regen | json_syntax 65, schema_error 29, semantic_mismatch 20, function_selection_error 12 |
| Dream | validator | function_selection_error 101, semantic_mismatch 16, schema_error 9 |
| Dream | lite | function_selection_error 82, semantic_mismatch 37, schema_error 7 |
| LLaDA | vanilla | schema_error 49, json_syntax 43, semantic_mismatch 34 |
| LLaDA | full_regen | schema_error 51, semantic_mismatch 42, json_syntax 31, function_selection_error 2 |
| LLaDA | validator | function_selection_error 83, semantic_mismatch 34, schema_error 9 |
| LLaDA | lite | semantic_mismatch 92, function_selection_error 25, schema_error 9 |

解释：

- 这是一个 negative stress result：在 NexusRaven nested/parallel exact evaluation 下，四个方法的 exact success 都是 0/126。
- FieldDiff 系列仍然明显改善结构可靠性：Dream/LLaDA 的 validator 与 lite 都达到 JSON validity 1.0，schema validity 约 0.93-0.94；vanilla/full_regen 仍有大量 JSON syntax 和 schema error。
- FieldDiff 的失败从格式错误转移到 function selection 和 semantic mismatch，说明 call-list state / parser / schema controller 有效，但当前 fast setting 没解决 nested dependency 的精确语义生成。
- 因为 exact success 全为 0，本节不做 McNemar paired success analysis。可报告的是结构指标和错误类型迁移，而不是 repair success gain。
- sanity check：将 gold call-list 重新送入本地 evaluator，126/126 都通过，说明全 0 不是 evaluator 把 gold 答案判错。
- 该 NexusRaven fast schema 的 756 个函数声明全部 `required=[]`，因此 schema validity 只表示函数名、JSON 结构、argument type / extra-field 约束基本通过，不代表必填 gold arguments 已经生成。Dream validator 中类似 `{"arguments":{}}` 的输出可以 schema-valid，但仍会因 exact argument mismatch 失败。
- 额外做了 alias-normalized 复算，把 `arg0`/`arg1` 与 schema 中的原始参数名视作等价。结论不变：Dream 四个方法仍为 0/126，LLaDA validator 仍为 0/126；LLaDA lite 只有 1/126 alias-equivalent success，LLaDA full_regen 也只有 1/126。主表继续保留 strict exact 口径。

Qwen3-8B AR sanity probe：

为确认 NexusRaven call-list 是否只是 evaluator / pool 不可解，本轮又用 `models/Qwen__Qwen3-8B` 在同一个 fast pool 上抽 8 个 case 做小样本直接生成诊断：5 个 nested + 3 个 parallel。该 probe 只用于难度核对，不作为 FieldDiff 主表结果。

| setting | strict success | nested | parallel | json_validity | call_count_acc | call_name_f1 | call_argument_f1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 原 call-list prompt | 2/8 | 0/5 | 2/3 | 0.875 | 0.875 | 0.857143 | 0.520833 |
| 原 prompt + positional alias 约束 | 4/8 | 2/5 | 2/3 | 0.875 | 0.875 | 0.857143 | 0.729167 |

产物：

- `results/qwen3_nexusraven_call_list_probe/predictions.jsonl`
- `results/qwen3_nexusraven_call_list_probe/metrics.json`
- `results/qwen3_nexusraven_call_list_probe_argprompt/predictions.jsonl`
- `results/qwen3_nexusraven_call_list_probe_argprompt/metrics.json`

Qwen probe 说明：

- Qwen3-8B 可以严格做对部分 NexusRaven call-list case，尤其 parallel：两个 prompt 设置下都是 2/3。
- 原 prompt 下 nested 0/5，但 alias-normalized 复算可到 3/5，说明许多失败来自 `arg0`/原始参数名别名不一致，而不是调用链完全错误。
- 加入通用 positional alias 约束后，strict nested 从 0/5 提升到 2/5，总 strict success 从 2/8 提升到 4/8。
- 剩余失败包括：只输出单个 argument object 而非 top-level `{"calls":[...]}`、把 `{"ref_call":0}` 写成字符串、少生成一个 call、以及 `comments` vs `related_comments` 这类语义枚举混淆。
- 因此 NexusRaven call-list 并非完全不可解；DLM fast setting 的 0/126 更应写成 DLM + current prompt/localizer 在 nested exact semantics 上的负结果，而不是数据集或 evaluator 本身无效。

DLM prompt ablation：

基于 Qwen probe 的失败模式，本轮把同样的通用约束加入 `src/toolremask/call_list_prompt.py`：

- 如果 schema 中有 `arg0` / `arg1` / `arg2`，要求使用这些 positional alias key。
- 不要在已有 `argN` alias 时改用原始参数名。
- nested dependency 必须写成 `{"ref_call": 0}`，不能写成字符串。

随后在同一个 8-case probe 子集上重跑 Dream / LLaDA fast call-list 四个方法。该 probe 的目标是验证 prompt 是否能让 DLM 从 strict 0 变成非零，不替代 126-case full result。

产物：

- `data/call_list_nexusraven_prompt_probe8.jsonl`
- `configs/experiment_call_list_nexusraven_dream_prompt_probe8.json`
- `configs/experiment_call_list_nexusraven_llada_prompt_probe8.json`
- `results/call_list_nexusraven_dream_prompt_probe8/predictions.jsonl`
- `results/call_list_nexusraven_dream_prompt_probe8/metrics.json`
- `results/call_list_nexusraven_llada_prompt_probe8/predictions.jsonl`
- `results/call_list_nexusraven_llada_prompt_probe8/metrics.json`

Prompt ablation 结果：

| model | method | strict success | json_validity | schema_validity | call_count_acc | call_name_f1 | call_argument_f1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dream | `call_list_vanilla` | 0/8 | 0.625 | 0.375 | 0.750 | 0.312500 | 0.041667 |
| Dream | `call_list_full_regen` | 0/8 | 0.500 | 0.250 | 0.750 | 0.279167 | 0.000000 |
| Dream | `call_list_fielddiff_validator` | 0/8 | 1.000 | 0.875 | 1.000 | 0.531250 | 0.031250 |
| Dream | `call_list_fielddiff_lite` | 0/8 | 1.000 | 0.875 | 0.625 | 0.312500 | 0.041667 |
| LLaDA | `call_list_vanilla` | 0/8 | 1.000 | 1.000 | 0.250 | 0.654167 | 0.000000 |
| LLaDA | `call_list_full_regen` | 0/8 | 1.000 | 0.875 | 0.500 | **0.770833** | **0.134615** |
| LLaDA | `call_list_fielddiff_validator` | 0/8 | 1.000 | 1.000 | 1.000 | 0.708333 | 0.022727 |
| LLaDA | `call_list_fielddiff_lite` | 0/8 | 1.000 | 1.000 | 0.250 | 0.654167 | 0.056818 |

Prompt ablation 说明：

- 加强 prompt 后，DLM strict success 仍为 0/8；因此 full-pool 0/126 不能只归因于 prompt。
- prompt 对结构指标有帮助，尤其 LLaDA：vanilla JSON/schema 提升到 1.0，full_regen 的 `call_name_f1` 到 0.770833、`call_argument_f1` 到 0.134615。
- alias-normalized 复算后，Dream 仍是 0/8；LLaDA 每个方法最多只有 1/8 alias-equivalent success。说明 DLM 主要仍卡在 call-list 语义链，而不是单纯卡在参数别名。
- 典型失败包括：只生成最终消费函数而漏掉前置 call、call order 反转、把 `{"ref_call":0}` 写成 `{"0":0}`、arguments 为空、以及无法补齐 nested chain 的中间调用。
- 结论：prompt 是瓶颈之一，但对 DLM 不够；要让 NexusRaven nested exact success 非零，可能需要更长生成预算、多轮 call insertion/ordering controller，或 AR/Qwen-style generator 作为 baseline / reranker。

### 11.7 与 single-call 结果的关系

call-list 实验不是替换前面的 single-call BFCL 主结果，而是补充一个真实 multi-call / parallel setting：

- single-call FieldDiff 证明：在 failed single tool call 上，schema-field repair 明显强于 full regeneration。
- BFCL call-list FieldDiff 证明：相同思想可以扩展到 `calls[i].name` / `calls[i].arguments.x` 这样的 call-list field state，并且在 Dream 上产生强显著提升。
- 这比普通 JSON constrained decoding 更有区分度，因为方法显式建模 call index、function name、argument field、order-insensitive matching 和 duplicate-function alignment。

### 11.8 当前边界

- call-list 主正结果仍来自 `validator` / localized feedback；这应写成 validator-localized repair，而不是完全 autonomous multi-call tool calling。
- no-gold `call_list_fielddiff_lite` 当前不够强：LLaDA 弱于 full_regen，Dream 与 full_regen 无显著差异。
- LLaDA 的 initial 质量较高，validator 相对 full_regen 的提升不如 Dream 显著；但相对 vanilla 仍显著，且结构指标提升明显。
- NexusRaven call-list nested/parallel pool 已跑完 fast stress inference，但 exact success 为 0/126；它只能作为外部 stress negative result，说明结构控制有效而 nested exact semantics 仍未解决。
- 论文中建议把 call-list 放为 “parallel / multi-call extension”，主 claim 仍保持为 field-state denoising repair。

### 11.9 本节结论

CallList-FieldDiff 可以做，而且已经完成 BFCL parallel / multi-call full experiment。最重要结果是：

| model | vanilla | full_regen | call_list_fielddiff_validator | conclusion |
| --- | ---: | ---: | ---: | --- |
| LLaDA | 184/400 | 205/400 | **219/400** | 相对 vanilla 显著；相对 full_regen 正向但 p=0.0649 |
| Dream | 15/400 | 26/400 | **71/400** | 相对 vanilla 和 full_regen 均强显著 |

因此，call-list state space 是比 planv9 中 CSA 更值得保留的增强方向。它能把 FieldDiff 从 single-call repair 扩展到 BFCL parallel / multi-call setting；NexusRaven nested/parallel fast stress 进一步显示该扩展能稳定 JSON/schema/call-count 结构，但还不能解决 nested dependency 的 exact semantic match。no-gold call-list localization 和 nested function selection 仍需要增强。

## 12. 外部 single-call repair pools 结果（2026-06-17）

本节记录当前外部数据集完整实验结果，和前面的 BFCL / NexusRaven 结果分开。这里的外部 pool 分两类：

- OpenFunctions / Gorilla APIBench：strict single-call 外部 pool。
- WildToolBench step：从 WildToolBench 轨迹中抽取的 step-level single-call repair pool，不等同于官方 WildToolBench leaderboard setting。

ToolBench step pool 已按当前实验策略停止，不纳入本节完整主表；它只保留为 stress/negative partial 结果，不作为完整外部泛化结论。

### 12.1 实验设置

| setting | feedback | methods | 说明 |
| --- | --- | --- | --- |
| no-gold | `use_gold_feedback=false` | `vanilla`, `full_regen`, `fielddiff_validator_remask`, `fielddiff_lite` | 不用 gold 定位错误；`fielddiff_validator_remask` 在这里是 grounded / proxy 版本。 |
| gold/localized | `use_gold_feedback=true` | `vanilla`, `full_regen`, `fielddiff_validator_remask` | 使用 localized validator feedback，是 FieldDiff-validator 的主方法 / upper-bound 设置。 |

方法含义：

- `vanilla`：模型一次性原始生成，不做修复。
- `full_regen`：看到 feedback 后整段 tool call 重新生成。
- `fielddiff_validator_remask`：FieldDiff-validator；gold/localized 设置下由 validator 指出错误字段，no-gold 设置下只用 schema/grounding proxy。
- `fielddiff_lite`：no-gold risk-localized FieldDiff。

### 12.2 覆盖状态

| dataset | setting | model | completed / total |
| --- | --- | --- | ---: |
| OpenFunctions | no-gold | LLaDA | 112/112 |
| OpenFunctions | no-gold | Dream | 112/112 |
| OpenFunctions | gold/localized | LLaDA | 112/112 |
| OpenFunctions | gold/localized | Dream | 112/112 |
| Gorilla APIBench | no-gold | LLaDA | 1743/1743 |
| Gorilla APIBench | no-gold | Dream | 1743/1743 |
| Gorilla APIBench | gold/localized | LLaDA | 1743/1743 |
| Gorilla APIBench | gold/localized | Dream | 1743/1743 |
| WildToolBench step | no-gold | LLaDA | 1783/1783 |
| WildToolBench step | no-gold | Dream | 1783/1783 |
| WildToolBench step | gold/localized | LLaDA | 1783/1783 |
| WildToolBench step | gold/localized | Dream | 1783/1783 |

说明：OpenFunctions、Gorilla APIBench、WildToolBench step 的 no-gold 和 gold/localized 结果均已补齐。ToolBench 已按实验策略停止，不纳入完整主表。

### 12.3 OpenFunctions 完整结果

OpenFunctions 是小规模 strict single-call 外部 pool，共 112 条。

| setting | model | method | success | json_validity | schema_validity | field_parse_success_rate |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| no-gold | LLaDA | `vanilla` | 62/112 | 1.0000 | 0.9911 | - |
| no-gold | LLaDA | `full_regen` | 62/112 | 1.0000 | 0.9911 | - |
| no-gold | LLaDA | `fielddiff_validator_remask` | 60/112 | 1.0000 | 1.0000 | 0.3839 |
| no-gold | LLaDA | `fielddiff_lite` | 61/112 | 1.0000 | 1.0000 | 0.4152 |
| no-gold | Dream | `vanilla` | 39/112 | 0.9375 | 0.8661 | - |
| no-gold | Dream | `full_regen` | 41/112 | 0.9643 | 0.9464 | - |
| no-gold | Dream | `fielddiff_validator_remask` | 48/112 | 1.0000 | 1.0000 | 0.5232 |
| no-gold | Dream | `fielddiff_lite` | 47/112 | 1.0000 | 1.0000 | 0.5173 |
| gold/localized | LLaDA | `vanilla` | 62/112 | 1.0000 | 0.9911 | - |
| gold/localized | LLaDA | `full_regen` | 64/112 | 1.0000 | 0.9911 | - |
| gold/localized | LLaDA | `fielddiff_validator_remask` | **69/112** | 1.0000 | 1.0000 | 0.3690 |
| gold/localized | Dream | `vanilla` | 39/112 | 0.9375 | 0.8661 | - |
| gold/localized | Dream | `full_regen` | 45/112 | 0.9554 | 0.9018 | - |
| gold/localized | Dream | `fielddiff_validator_remask` | **56/112** | 1.0000 | 1.0000 | 0.5740 |

结论：

- OpenFunctions gold/localized 支持主 claim：FieldDiff-validator 明显优于 vanilla / full_regen。
- Dream 提升更明显：`39/112 -> 56/112`，相对 full_regen 也有 `+11`。
- no-gold 下 Dream 仍有收益：`39/112 -> 48/112`；LLaDA no-gold 不提升，说明 no-gold localization 不是稳定主方法。

### 12.4 Gorilla APIBench 完整结果

Gorilla APIBench strict single-call pool 共 1743 条。该 pool 的 exact success 很低，因为 gold 往往要求精确库 API / 模型名 / positional 参数匹配；它更适合作为结构合法性 stress，而不是 FieldDiff 的核心成功率主表。

| setting | model | method | success | json_validity | schema_validity | field_parse_success_rate |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| no-gold | LLaDA | `vanilla` | 24/1743 | 0.9966 | 0.9931 | - |
| no-gold | LLaDA | `full_regen` | 24/1743 | 0.9989 | 0.9971 | - |
| no-gold | LLaDA | `fielddiff_validator_remask` | 17/1743 | 1.0000 | 0.9989 | 0.3659 |
| no-gold | LLaDA | `fielddiff_lite` | 20/1743 | 1.0000 | 0.9989 | 0.3839 |
| no-gold | Dream | `vanilla` | 10/1743 | 0.9753 | 0.4842 | - |
| no-gold | Dream | `full_regen` | 11/1743 | 0.9885 | 0.6081 | - |
| no-gold | Dream | `fielddiff_validator_remask` | 11/1743 | 1.0000 | 0.9891 | 0.7661 |
| no-gold | Dream | `fielddiff_lite` | 11/1743 | 1.0000 | 0.9914 | 0.7701 |
| gold/localized | LLaDA | `vanilla` | 24/1743 | 0.9966 | 0.9931 | - |
| gold/localized | LLaDA | `full_regen` | 26/1743 | 0.9989 | 0.9937 | - |
| gold/localized | LLaDA | `fielddiff_validator_remask` | 26/1743 | 1.0000 | 0.9989 | 0.7543 |
| gold/localized | Dream | `vanilla` | 10/1743 | 0.9753 | 0.4842 | - |
| gold/localized | Dream | `full_regen` | 12/1743 | 0.9868 | 0.5691 | - |
| gold/localized | Dream | `fielddiff_validator_remask` | **14/1743** | 1.0000 | 0.9891 | 0.9638 |

结论：

- APIBench exact success 整体过低，不适合作为主正结果。
- FieldDiff 主要贡献是结构合法性：Dream 的 schema validity 从 vanilla 0.4842 / full_regen 0.5691-0.6081 提升到约 0.989。
- gold/localized Dream 有小幅 exact success 提升：`10/1743 -> 14/1743`。
- 该结果应写成外部 stress / limitation，而不是主方法强胜。

### 12.5 WildToolBench step 完整结果

WildToolBench step pool 是 trajectory-derived single-call repair pool，共 1783 条。

| setting | model | method | success | json_validity | schema_validity | field_parse_success_rate |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| no-gold | LLaDA | `vanilla` | 116/1783 | 0.9355 | 0.8878 | - |
| no-gold | LLaDA | `full_regen` | 137/1783 | 0.9652 | 0.9450 | - |
| no-gold | LLaDA | `fielddiff_validator_remask` | 81/1783 | 1.0000 | 0.9630 | 0.6634 |
| no-gold | LLaDA | `fielddiff_lite` | 86/1783 | 1.0000 | 0.9613 | 0.6242 |
| no-gold | Dream | `vanilla` | 138/1783 | 0.7414 | 0.4442 | - |
| no-gold | Dream | `full_regen` | 195/1783 | 0.8878 | 0.5996 | - |
| no-gold | Dream | `fielddiff_validator_remask` | 121/1783 | 1.0000 | 0.9327 | 0.8067 |
| no-gold | Dream | `fielddiff_lite` | 125/1783 | 1.0000 | 0.9282 | 0.8000 |
| gold/localized | LLaDA | `vanilla` | 116/1783 | 0.9355 | 0.8878 | - |
| gold/localized | LLaDA | `full_regen` | 225/1783 | 0.9591 | 0.8946 | - |
| gold/localized | LLaDA | `fielddiff_validator_remask` | **231/1783** | 1.0000 | 0.8805 | 0.7270 |
| gold/localized | Dream | `vanilla` | 138/1783 | 0.7414 | 0.4442 | - |
| gold/localized | Dream | `full_regen` | 276/1783 | 0.8777 | 0.5008 | - |
| gold/localized | Dream | `fielddiff_validator_remask` | **369/1783** | 1.0000 | 0.8609 | 0.8101 |

结论：

- no-gold 下 full_regen 更稳：WildToolBench no-gold 上 FieldDiff 的 exact success 低于 full_regen。
- gold/localized 下 FieldDiff-validator 更强，尤其 Dream：`276/1783 -> 369/1783`，并保持 JSON validity 1.0。
- LLaDA gold/localized 也超过 full_regen：`225/1783 -> 231/1783`，但幅度较小。
- FieldDiff 在 WildToolBench 上仍显著改善结构合法性，尤其 Dream schema validity 从 full_regen 0.5008 提升到 0.8609。

### 12.6 外部结果当前总体判断

截至 2026-06-17，外部数据集结果支持以下写法：

1. FieldDiff-validator 的主优势仍然来自 localized / gold-like feedback，而不是完全 no-gold autonomous repair。
2. OpenFunctions 和 WildToolBench gold/localized 都显示 FieldDiff-validator 可以超过 full_regen；Dream 上最稳定。
3. APIBench exact success 过低，应作为 stress / limitation，不作为主正结果。
4. no-gold 外部结果显示 FieldDiff 能稳定提升 JSON/schema validity，但 exact success 通常不如 full_regen；这进一步支持论文中 “autonomous localization remains the bottleneck” 的边界叙述。
5. 外部实验应分成主表和附录：OpenFunctions + WildToolBench gold/localized 可进主表；APIBench 和 no-gold 适合作为 realism / stress analysis。

### 12.7 ToolBench step partial 结果（已停止，不进主表）

ToolBench step pool 曾启动 no-gold partial run，但已经按实验策略停止。该结果不完整，不用于主表或完整外部泛化结论，只保留为运行记录和低优先级 stress 证据。

| model | completed / total | method | success | json_validity | schema_validity | field_parse_success_rate |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| LLaDA | 629/1852 | `vanilla` | 89/631 | 0.9604 | 0.9160 | - |
| LLaDA | 629/1852 | `full_regen` | 100/631 | 0.9477 | 0.9271 | - |
| LLaDA | 629/1852 | `fielddiff_validator_remask` | 78/630 | 1.0000 | 0.9413 | 0.3455 |
| LLaDA | 629/1852 | `fielddiff_lite` | 79/629 | 1.0000 | 0.9412 | 0.3536 |
| Dream | 591/1852 | `vanilla` | 25/593 | 0.5582 | 0.3558 | - |
| Dream | 591/1852 | `full_regen` | 54/592 | 0.6774 | 0.5743 | - |
| Dream | 591/1852 | `fielddiff_validator_remask` | 7/592 | 1.0000 | 0.9882 | 0.9380 |
| Dream | 591/1852 | `fielddiff_lite` | 9/591 | 1.0000 | 0.9865 | 0.9390 |

说明：ToolBench partial 的趋势和 WildToolBench no-gold 类似，FieldDiff 提升 JSON/schema validity，但 exact success 低于 full_regen；由于 coverage 不完整且用户已要求停止，不应纳入主结论。
