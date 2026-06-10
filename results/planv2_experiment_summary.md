# Planv2 实验结果总结

生成时间：2026-06-09

## 结论

当前 planv2 的核心评测已经跑完：LLaDA 和 Dream 都完成了 200-case vanilla pool、failure-only repair pool，以及 planv2 要求的主要 baseline 和指标。

结果不支持“现有 local remask 方法已经优于 full regeneration”的强 claim。更稳妥的结论是：BFCL tool-call failure pool 中存在大量可局部定位的部分正确字段，但当前 training-free parser/schema/execution remask 还不能充分利用这些信号；full regeneration 仍是最强 repair baseline。这个结果适合作为论文级 negative/diagnostic finding，而不是直接作为方法已胜出的 positive result。

建议下一步继续，但 claim 要收窄为：

> Can diffusion language models repair tool calls with schema/execution-guided local remasking?

## 实验资产

代码与数据均在 `/ssd1/liaokunpeng/paper/DLM` 内。

关键输出：

- LLaDA vanilla pool: `results/planv2_llada_vanilla_pool`
- LLaDA failure-only repair: `results/planv2_llada_repair_pool`
- LLaDA repair report: `results/planv2_llada_repair_report/report.md`
- Dream vanilla pool: `results/planv2_dream_vanilla_pool`
- Dream failure-only repair: `results/planv2_dream_repair_pool`
- Dream repair report: `results/planv2_dream_repair_report/report.md`

数据文件：

- 200-case BFCL subset: `data/bfcl_v4_planv2_pool_200.jsonl`
- LLaDA failure pool: `data/llada_planv2_failure_pool.jsonl`
- Dream failure pool: `data/dream_planv2_failure_pool.jsonl`

## Vanilla Pool

| model | cases | executable_accuracy | json_validity | schema_validity | function_selection_accuracy | argument_f1 | failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA-8B-Instruct | 200 | 0.395000 | 0.995000 | 0.880000 | 0.655000 | 0.519440 | 121 |
| Dream-v0-Instruct-7B | 200 | 0.280000 | 0.880000 | 0.750000 | 0.590000 | 0.436349 | 144 |

Vanilla 错误分布：

| model | none | function_selection_error | semantic_mismatch | schema_error | missing_required_arg | json_syntax |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLaDA-8B-Instruct | 79 | 51 | 46 | 20 | 3 | 1 |
| Dream-v0-Instruct-7B | 56 | 50 | 44 | 15 | 11 | 24 |

观察：

- 失败不是主要由 JSON syntax 引起。LLaDA 只有 1 个 json_syntax，Dream 有 24 个，但 function/argument semantic failure 仍占主要部分。
- 这支持 planv2 的判断：只做 JSON/CFG syntax repair 不足以解决 DLM tool calling。

## Failure-Only Repair

LLaDA failure-only pool: 121 initial failures.

| method | repair_success_failed_only | function_selection_accuracy | argument_f1 | json_validity | schema_validity | field_preservation_rate | destructive_edit_rate | edit_locality | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vanilla | 0.000000 | 0.429752 | 0.212574 | 0.991736 | 0.801653 | 0.991736 | 0.008264 | 0.000000 | 0.000028 |
| json_repair | 0.000000 | 0.429752 | 0.212574 | 0.991736 | 0.801653 | 0.991736 | 0.008264 | 0.004707 | 0.000077 |
| full_regen | 0.214876 | 0.636364 | 0.382271 | 0.991736 | 0.834711 | 0.964187 | 0.037190 | 0.125960 | 11.386542 |
| random_remask | 0.000000 | 0.008264 | 0.125344 | 1.000000 | 0.768595 | 0.837190 | 0.165289 | 0.188734 | 0.313864 |
| confidence_remask | 0.000000 | 0.173554 | 0.147166 | 1.000000 | 0.834711 | 0.801653 | 0.148760 | 0.261095 | 1.305457 |
| parser_remask | 0.107438 | 0.512397 | 0.260035 | 1.000000 | 0.785124 | 0.977273 | 0.126722 | 0.421263 | 1.213981 |
| execution_remask | 0.107438 | 0.512397 | 0.260035 | 1.000000 | 0.785124 | 0.977273 | 0.126722 | 0.421263 | 1.213729 |
| oracle_remask | 0.074380 | 0.487603 | 0.237958 | 1.000000 | 0.917355 | 0.991736 | 0.148760 | 0.446474 | 1.174963 |

Dream failure-only pool: 144 initial failures.

| method | repair_success_failed_only | function_selection_accuracy | argument_f1 | json_validity | schema_validity | field_preservation_rate | destructive_edit_rate | edit_locality | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vanilla | 0.000000 | 0.430556 | 0.231041 | 0.833333 | 0.652778 | 1.000000 | 0.000000 | 0.000000 | 0.000024 |
| json_repair | 0.000000 | 0.430556 | 0.231041 | 0.833333 | 0.652778 | 1.000000 | 0.000000 | 0.010666 | 0.000065 |
| full_regen | 0.277778 | 0.736111 | 0.460400 | 0.916667 | 0.750000 | 0.983218 | 0.071759 | 0.324593 | 10.907766 |
| random_remask | 0.000000 | 0.000000 | 0.154778 | 1.000000 | 0.902778 | 0.857060 | 0.151620 | 0.409896 | 0.308303 |
| confidence_remask | 0.041667 | 0.229167 | 0.171462 | 1.000000 | 0.854167 | 0.913542 | 0.160301 | 0.390379 | 0.930517 |
| parser_remask | 0.069444 | 0.500000 | 0.237318 | 1.000000 | 0.819444 | 0.987269 | 0.086806 | 0.520207 | 0.817187 |
| execution_remask | 0.069444 | 0.500000 | 0.237318 | 1.000000 | 0.819444 | 0.987269 | 0.086806 | 0.520207 | 0.816907 |
| oracle_remask | 0.090278 | 0.472222 | 0.248771 | 1.000000 | 0.805556 | 0.989583 | 0.118056 | 0.406022 | 0.991188 |

## 指标解读

- `repair_success_failed_only`: 在 vanilla 已失败样本上，repair 后完全正确的比例。这是 planv2 的主指标。
- `partial_correct_field_rate`: vanilla 初稿中已有多少字段是对的。LLaDA 为 0.290083，Dream 为 0.298958，说明失败样本里仍保留了可保护的正确信息。
- `field_preservation_rate`: repair 后保留原本正确字段的比例。parser/execution remask 在两模型上都接近 0.98，说明局部修复确实更能保护正确字段。
- `destructive_edit_rate`: 原本正确字段被改坏的比例。parser/execution remask 低于 random/confidence，但仍不够低。
- `edit_locality`: token 层编辑比例。当前 parser/execution remask 的 locality 并不理想，甚至高于 full_regen，这说明当前 span selection / infill 实现还没有做到真正窄的字段级编辑。

## Go / No-Go

Go，但不是按原始强方法 claim 继续。

可以继续的理由：

- 200-case failure pool 已经显示 DLM tool-call 失败主要是 function/argument semantic failure，而不是纯 JSON syntax failure。
- JSON repair baseline 基本不能修复失败样本，支持“syntax-only is not enough”。
- parser/execution remask 比 random/confidence 更有信号：在 LLaDA 上 10.74%，Dream 上 6.94%，同时 field preservation 高。
- 已经有完整的 failure-only repair protocol 和指标表，可以写成诊断型论文骨架。

必须收窄或补强的地方：

- full_regen 明显强于当前 local remask：LLaDA 21.49% vs 10.74%，Dream 27.78% vs 6.94%。
- 当前 oracle_remask 没有形成 upper bound，说明 infill/denoise 条件化能力或 span replacement 机制有问题。
- parser_remask 和 execution_remask 结果完全一致，当前 execution feedback 还没有提供额外定位能力。
- confidence-only proxy 较弱，需要在报告中诚实标注为 proxy，而不是完整 CORE/RemeDi 复现。

## 下一步建议

1. 优先修 method quality，而不是扩大样本：
   - 让 span localizer 精确到 JSON value span，避免大段 remask。
   - 对 missing arg 做结构化插入，而不是依赖普通 infill。
   - 区分 parser/schema/execution 三类 feedback，让 execution_remask 真正使用不同定位策略。

2. 重做 oracle upper bound：
   - oracle 应该只 mask 与 gold mismatch 的最小字段。
   - 如果 oracle 仍弱，问题在 DLM infill prompt / adapter，而不是 span localizer。

3. 加一个 AR retry baseline：
   - Qwen3 full regeneration / self-correction 在 failure-only pool 上作为上界或强 baseline。
   - 这能解释 DLM repair 是否有相对优势。

4. 论文叙事建议：
   - 主 claim 不写“ToolRemask beats regeneration”。
   - 更稳妥写成“a controlled failure-only study showing where schema/execution-guided DLM remasking helps and where it fails”。

