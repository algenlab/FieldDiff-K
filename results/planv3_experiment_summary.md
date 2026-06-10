# Planv3 实验结果总结

生成时间：2026-06-09

## 结论

planv3 已完成 LLaDA 和 Dream 的全量 failure-only repair 实验。结果显示：v2 的结构化 JSON-path repair 修复了部分工程问题，尤其 hybrid policy 有明显收益，但仍没有超过 full regeneration。当前最可行的系统形态不是纯 local remask，而是 `hybrid_remask_v2`。

主结论：

- `hybrid_remask_v2` 接近 LLaDA full regeneration，但仍略低：19.83% vs 21.49%。
- `hybrid_remask_v2` 明显提升 Dream 的 local repair，但仍低于 full regeneration：17.36% vs 27.78%。
- 纯 local v2 没有稳定提升，说明 DLM 局部 infill 仍是瓶颈。
- planv3 断开了 schema JSON 污染回退路径，因此 JSON validity 数字比 planv2 更严苛，也更真实地暴露 malformed local infill。

## 输出位置

- LLaDA planv3 repair pool: `results/planv3_llada_repair_pool`
- LLaDA planv3 report: `results/planv3_llada_repair_report/report.md`
- Dream planv3 repair pool: `results/planv3_dream_repair_pool`
- Dream planv3 report: `results/planv3_dream_repair_report/report.md`

## 方法说明

没有修改模型源码、权重或 tokenizer。planv3 仍是 training-free inference-time repair controller。

新增/优化的方法：

- `parser_remask_v2`: schema/validator-guided JSON-path local repair。
- `execution_remask_v2`: execution policy 入口，目前仍主要复用 validator feedback。
- `oracle_remask_v2`: 最小 JSON-path oracle spans，用于诊断 upper bound。
- `hybrid_remask_v2`: wrong-function 使用 full regeneration，其余错误使用 v2 local repair。

关键机制变化：

- extra argument 删除整个 key-value pair。
- missing argument 按 schema type 插入 typed slot。
- wrong function 不再默认 mask 整个 arguments。
- local infill 输出优先从 `Partial tool call:` 区域抽取，避免抽到 schema JSON。
- 若模型只返回 arguments object，repair loop 会恢复外层 `{"name": ..., "arguments": ...}`。

## LLaDA-8B-Instruct Planv3

| method | repair_success_failed_only | function_selection_accuracy | argument_f1 | json_validity | schema_validity | field_preservation_rate | destructive_edit_rate | edit_locality | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vanilla | 0.000000 | 0.429752 | 0.212574 | 0.991736 | 0.801653 | 0.991736 | 0.008264 | 0.000000 | 0.000031 |
| json_repair | 0.000000 | 0.429752 | 0.212574 | 0.991736 | 0.801653 | 0.991736 | 0.008264 | 0.004707 | 0.000081 |
| full_regen | 0.214876 | 0.636364 | 0.382271 | 0.991736 | 0.834711 | 0.964187 | 0.037190 | 0.125960 | 11.363671 |
| parser_remask | 0.074380 | 0.462810 | 0.244372 | 0.727273 | 0.512397 | 0.958678 | 0.173554 | 0.340129 | 1.191895 |
| execution_remask | 0.074380 | 0.462810 | 0.244372 | 0.727273 | 0.512397 | 0.958678 | 0.173554 | 0.340129 | 1.191115 |
| oracle_remask | 0.090909 | 0.471074 | 0.236128 | 0.652893 | 0.454545 | 0.953168 | 0.181818 | 0.397589 | 1.493751 |
| parser_remask_v2 | 0.066116 | 0.404959 | 0.202676 | 0.752066 | 0.586777 | 0.975207 | 0.157025 | 0.268378 | 0.937086 |
| execution_remask_v2 | 0.066116 | 0.404959 | 0.202676 | 0.752066 | 0.586777 | 0.975207 | 0.157025 | 0.268378 | 0.937031 |
| oracle_remask_v2 | 0.041322 | 0.330579 | 0.143939 | 0.694215 | 0.512397 | 0.933884 | 0.198347 | 0.344797 | 1.052268 |
| hybrid_remask_v2 | 0.198347 | 0.504132 | 0.318930 | 0.809917 | 0.702479 | 0.983471 | 0.132231 | 0.232294 | 4.662947 |

Planv2 -> Planv3 对比：

- parser local: 0.107438 -> 0.066116
- oracle local: 0.074380 -> 0.041322
- hybrid_v2: 0.198347; full_regen: 0.214876

## Dream-v0-Instruct-7B Planv3

| method | repair_success_failed_only | function_selection_accuracy | argument_f1 | json_validity | schema_validity | field_preservation_rate | destructive_edit_rate | edit_locality | avg_latency_s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vanilla | 0.000000 | 0.430556 | 0.231041 | 0.833333 | 0.652778 | 1.000000 | 0.000000 | 0.000000 | 0.000028 |
| json_repair | 0.000000 | 0.430556 | 0.231041 | 0.833333 | 0.652778 | 1.000000 | 0.000000 | 0.010666 | 0.000068 |
| full_regen | 0.277778 | 0.736111 | 0.460400 | 0.916667 | 0.750000 | 0.983218 | 0.071759 | 0.324593 | 10.908806 |
| parser_remask | 0.055556 | 0.479167 | 0.223054 | 0.604167 | 0.361111 | 0.973380 | 0.107639 | 0.437103 | 0.817073 |
| execution_remask | 0.055556 | 0.479167 | 0.223054 | 0.604167 | 0.361111 | 0.973380 | 0.107639 | 0.437103 | 0.815273 |
| oracle_remask | 0.062500 | 0.465278 | 0.241209 | 0.729167 | 0.486111 | 0.958333 | 0.128472 | 0.369543 | 1.091936 |
| parser_remask_v2 | 0.097222 | 0.472222 | 0.249344 | 0.597222 | 0.402778 | 0.997685 | 0.100694 | 0.411441 | 0.604943 |
| execution_remask_v2 | 0.097222 | 0.472222 | 0.249344 | 0.597222 | 0.402778 | 0.997685 | 0.100694 | 0.411441 | 0.604759 |
| oracle_remask_v2 | 0.097222 | 0.416667 | 0.222834 | 0.708333 | 0.541667 | 0.982639 | 0.128472 | 0.342720 | 0.789215 |
| hybrid_remask_v2 | 0.173611 | 0.534722 | 0.340118 | 0.659722 | 0.500000 | 0.997685 | 0.079861 | 0.344364 | 3.388154 |

Planv2 -> Planv3 对比：

- parser local: 0.069444 -> 0.097222
- oracle local: 0.090278 -> 0.097222
- hybrid_v2: 0.173611; full_regen: 0.277778

## 按错误类型的修复结果

LLaDA:

- `hybrid_remask_v2`: function_selection 16/51, missing_required_arg 1/3, schema_error 2/20, semantic_mismatch 5/46。
- `full_regen`: function_selection 18/51, missing_required_arg 1/3, schema_error 1/20, semantic_mismatch 6/46。
- LLaDA hybrid 的主要差距在 wrong-function 和 semantic mismatch，但已经接近 full_regen。

Dream:

- `hybrid_remask_v2`: function_selection 14/50, missing_required_arg 1/11, schema_error 0/15, semantic_mismatch 10/44。
- `full_regen`: function_selection 16/50, missing_required_arg 3/11, schema_error 3/15, semantic_mismatch 14/44。
- Dream hybrid 的差距主要来自 schema/missing/json-syntax 场景和 malformed local infill。

## 方法是否可行

结论：纯 local remasking 目前不可作为强方法；hybrid remasking 有一定可行性，但还没有赢 full regeneration。

证据：

- LLaDA `hybrid_remask_v2` 达到 24/121 = 19.83%，距离 full_regen 26/121 = 21.49% 只差 2 个 case。
- Dream `hybrid_remask_v2` 达到 25/144 = 17.36%，比 v2 local 的 14/144 = 9.72% 高很多，但距离 full_regen 40/144 = 27.78% 仍差 15 个 case。
- v2 local 的 field preservation 很高，LLaDA 0.975、Dream 0.998，但 repair success 不高，说明能保护字段但不会稳定修对错误字段。
- JSON validity 在 v2 local 中偏低，LLaDA 0.752、Dream 0.597，说明 DLM local infill 经常把局部 JSON 填坏。

## 失败原因

1. DLM 局部 infill 不稳定，尤其 Dream。它会生成 malformed value、重复引号或 chat special token。
2. `oracle_remask_v2` 没有形成 upper bound，说明瓶颈不是只有 span localization。
3. `execution_remask_v2` 与 `parser_remask_v2` 仍几乎一致，当前还没有真实 execution feedback 增量。
4. full regeneration 在 wrong-function 和 schema/missing 场景上仍更强。

## 下一步

如果继续冲方法正结果，优先做：

1. value-only generation：不要让 DLM 在完整 JSON 中 infill，而是单独生成 JSON value，再由 controller 写回。
2. deterministic schema patch：missing/extra/type-error 尽量不用 DLM，先结构化修 schema，再只让 DLM 修 semantic values。
3. true execution feedback：引入可执行 evaluator 或工具模拟结果，让 `execution_remask_v2` 和 parser policy 拉开差异。
4. single-call vs multi-call 分开报告，避免 parallel/multiple 的 gold 选择干扰 repair 结论。

论文层面建议：

- 不能写 `ToolRemask beats full regeneration`。
- 可以写 `hybrid repair narrows the gap on LLaDA, but pure local remasking is bottlenecked by DLM infilling reliability`。
- 当前更适合 diagnostic paper 或 method+negative finding，而不是强 positive method paper。
