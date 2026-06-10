这个结果**非常关键**：FieldDiff 这版已经不是“小信号”了，至少在 **LLaDA full failure pool** 上，已经从 diagnostic result 变成了一个**真正可写 method paper 的正结果**。

但现在还不能直接开吹，有两个硬限制：**Dream full pool 还没跑完**，以及 **当前主结果仍是 gold-feedback failure-pool repair setting**。这两个不解决，论文 claim 不能太大。

---

# 1. 主结论

**LLaDA 上 FieldDiff 成了。**

在 121 个 LLaDA vanilla failure cases 上：

| 方法                      | repair success |        成功数 | argument F1 | JSON validity | destructive edit |
| ----------------------- | -------------: | ---------: | ----------: | ------------: | ---------------: |
| planv3 full_regen       |         21.49% |     26/121 |       0.382 |         0.992 |            0.037 |
| planv3 hybrid_remask_v2 |         19.83% |     24/121 |       0.319 |         0.810 |            0.132 |
| FieldDiff-no-remask     |          9.09% |     11/121 |       0.259 |         1.000 |            0.008 |
| **FieldDiff-validator** |     **34.71%** | **42/121** |   **0.511** |     **1.000** |        **0.000** |
| **FieldDiff-K**         |     **34.71%** | **42/121** |   **0.511** |     **1.000** |        **0.000** |

这说明 FieldDiff-validator 比 full regeneration 多修对 **16 个 case**，从 **26/121 提到 42/121**；同时 argument F1 从 **0.382 提到 0.511**，JSON validity 到 **1.0**，destructive edit 降到 **0**。

这已经满足我们之前设的强标准：**LLaDA FieldDiff 超过 full_regen**。

---

# 2. 这个结果为什么重要

之前 v2/v3 的核心瓶颈是：DLM 在完整 JSON 里做局部 infill 会把结构搞坏。v3 里 local JSON remask 的 JSON validity 很低，LLaDA parser_remask_v2 只有 0.752，hybrid_remask_v2 也只有 0.810。

FieldDiff 现在把 JSON validity 拉到 **1.0**，说明这个设计解决了旧方法最致命的问题：

> **不要让 DLM 修 JSON token；把 tool call 提升到 field state，让 controller 负责 serialization。**

这不是单纯工程优化，因为 FieldDiff-validator 相比 FieldDiff-no-remask 提升非常大：

* no-remask：11/121
* validator-remask：42/121

这说明收益不是来自“一次性 slot filling”，而是来自 **validator-guided iterative field remasking**。

这一点很重要，因为之前我们担心 FieldDiff 会被说成普通 slot filling。现在数据可以反驳：

> 单次 field filling 不够；迭代 validator-guided field denoising 才是主要收益来源。

这个就有 DLM 论文味了。

---

# 3. 现在可以怎么写 claim

现在可以写一个比较强的 claim：

> **FieldDiff lifts tool-call repair from token-level JSON infilling to schema-field-level denoising. On LLaDA failure-only repair, validator-guided FieldDiff repairs 42/121 failed calls, outperforming full regeneration’s 26/121 while achieving perfect JSON validity and zero destructive edits.**

中文：

> FieldDiff 把 tool-call repair 从 token 级 JSON infill 提升到 schema field 级去噪。在 LLaDA 的 failure-only repair 上，validator-guided FieldDiff 修对 42/121，超过 full regeneration 的 26/121，同时 JSON validity 为 1.0、destructive edit 为 0。

这个 claim 是数据支撑的。

但不要写：

> FieldDiff universally improves DLM tool calling.

因为 Dream full 还没跑完，目前只有 10-case smoke。

---

# 4. K 没起作用，这是一个明显短板

FieldDiff-K 和 FieldDiff-validator 完全一样：

| 方法                  | success | argument F1 | field parse | latency |
| ------------------- | ------: | ----------: | ----------: | ------: |
| FieldDiff-validator |  42/121 |       0.511 |       0.637 | 12.620s |
| FieldDiff-K         |  42/121 |       0.511 |       0.637 | 12.620s |

这说明 **当前 K-state search 没有产生额外收益**。

所以现在不要主打：

> structured diffusion search works.

应该主打：

> validator-guided field remasking works.

K 只能作为失败消融或者 future work。你需要检查：

1. K 个候选是不是完全重复；
2. temperature 是否为 0 导致无分叉；
3. field prompt 是否没有要求 multiple candidates；
4. beam state scoring 是否真的进入分支；
5. `fielddiff_k` 是否实际复用了 validator 单路径逻辑。

如果 K 没修，论文里就写 FieldDiff-validator；不要把 FieldDiff-K 放在标题里。

---

# 5. Dream smoke 很亮眼，但不能作为主结论

Dream 10-case smoke：

| 方法                     | repair success |
| ---------------------- | -------------: |
| FieldDiff-no-remask    |           7/10 |
| FieldDiff-validator    |          10/10 |
| FieldDiff-K            |          10/10 |
| smoke full_regen       |           5/10 |
| smoke hybrid_remask_v2 |           2/10 |

这个信号非常强，但只有 10 个 case，不能写成 Dream 主结论。文件也明确说 Dream full repair pool 尚未完成，不能把 smoke 的 10/10 写成 Dream 主结论。

但它说明 Dream 也可能从 FieldDiff 获益。之前 Dream 在 token-level local remask 上很差，主要因为局部 JSON infill 不稳定。现在 FieldDiff smoke 的 field_parse_success_rate 是 0.95，JSON/schema 都是 1.0，这说明 field-state prompt 对 Dream 可能特别友好。

所以：**必须等 Dream full pool**。如果 Dream full 也超过 full_regen，这篇就从 “LLaDA positive” 变成 “two-model strong positive”。

---

# 6. 统计上也有初步说服力，但需要 paired test

LLaDA 上 42/121 vs 26/121，差距是 **+13.22 个百分点**。粗略按非配对二比例检验，p 大约在 0.02 左右；Wilson 区间大概是：

* FieldDiff-validator：26.8%–43.5%
* full_regen：15.1%–29.6%

但是注意：这些是在**同一批 121 个 cases** 上跑的，严格来说应该做 **paired test**，比如 McNemar test 或 paired bootstrap。现在你需要导出 case-level 对照：

| case_id | full_regen_correct | fielddiff_correct |
| ------- | -----------------: | ----------------: |
| xxx     |                  1 |                 0 |
| yyy     |                  0 |                 1 |
| zzz     |                  1 |                 1 |

然后统计：

* FieldDiff 独有修对多少；
* full_regen 独有修对多少；
* 两者都修对多少；
* 两者都失败多少。

如果 FieldDiff 独有修对明显多于 full_regen 独有修对，paired significance 就会很强。

---

# 7. 最大风险：gold-feedback repair setting

这是现在最大的论文风险。

你的 FieldDiff 设计文档里说过：当前 repair 阶段会用 `validate_tool_call` 的 gold comparison，所以 semantic mismatch 的字段名可能来自 gold feedback；文档也要求后续跑 no-gold lightweight setting，并单独标注，不和 gold-feedback 主结果混表。

现在 LLaDA 结果非常强，但如果它依赖 gold feedback 来告诉模型“具体哪个字段错了”，审稿人会问：

> 现实 tool calling 里没有 gold answer，这个 repair setting 是否过于 oracle？

所以论文定位必须清楚。你有两个选择：

## 选择 A：承认是 gold-feedback failure-only repair

写成：

> We study the repairability of failed dLLM tool calls under validator-localized feedback.

这更像 diagnostic / controlled repair paper。

## 选择 B：补 no-gold setting

跑一个更真实版本：

* JSON/schema feedback：无 gold；
* function validity：无 gold；
* argument type：无 gold；
* execution feedback：如果能模拟则无 gold；
* user-query grounding heuristic：尽量无 gold；
* 不直接告诉 semantic mismatch gold field。

如果 no-gold 仍然有提升，论文就强很多。

BFCL 是真实函数调用 benchmark，官方 V4 页面强调它评估 LLM 准确调用 functions/tools 的能力，并包含 real-world data。([gorilla.cs.berkeley.edu](https://gorilla.cs.berkeley.edu/leaderboard.html?utm_source=chatgpt.com)) 所以如果要写成 tool-calling 方法，必须避免让人觉得你在用 gold oracle。

---

# 8. 和相关工作的关系现在更清楚了

FieldDiff 现在的定位比 ToolRemask 好很多。

LLaDA 本身是 masked diffusion LLM，通过 forward masking process 和 reverse process 预测 masked tokens。([arxiv.org](https://arxiv.org/abs/2502.09992?utm_source=chatgpt.com)) 你的 FieldDiff 相当于把 masked denoising 从 token space 提升到 field space。

DINGO 做的是 diffusion LLM 的 constrained inference，关注 regex / fixed-schema JSON 这类 formal constraints。([openreview.net](https://openreview.net/forum?id=KaYMGsnZ4R&utm_source=chatgpt.com)) FieldDiff 的结果可以说：我们不是只保证 JSON 合法，因为 JSON validity 已经是 1.0；我们真正提升了 **repair success** 和 **argument F1**。

DiffuAgent 观察到 dLLM 在 tool-calling setting 中难以保持 strict JSON schema 和 symbolic precision，需要把 precise / grounded 机制融入 denoising process。([arxiv.org](https://arxiv.org/abs/2601.12979?utm_source=chatgpt.com)) FieldDiff 正好可以回应这个问题：

> 将 validator feedback 融入 field-level denoising schedule，而不是只追加到 prompt 里整段重生成。

这个 related work narrative 是顺的。

---

# 9. 现在这篇论文的形态变了

之前我会说：这个方向只能写 diagnostic。

现在 LLaDA 结果出来后，我会改判断：

> **可以往 method paper 推了。**

但论文标题不要太大。建议：

**FieldDiff: Schema-Field Denoising for Diffusion-LM Tool-Call Repair**

或者更保守：

**Repairing Diffusion-LM Tool Calls via Validator-Guided Field Denoising**

摘要主线：

1. dLLM tool calls 失败主要不是 JSON syntax，而是 function/argument semantics。
2. token-level local JSON remasking 不稳定，容易破坏结构。
3. FieldDiff 把 tool call 表示为 schema field state。
4. Validator feedback 决定 field freeze/remask。
5. 在 LLaDA failure-only repair 上超过 full regeneration，且 JSON validity 1.0、destructive edits 0。
6. Dream full pool 和 no-gold setting 作为进一步验证。

---

# 10. 接下来最该做的事

## 第一优先级：等 Dream full pool

这是最重要的。现在 Dream smoke 不能写主结论。等 full 结果出来后，有三种情况：

| Dream full 结果                 | 论文判断                                                  |
| ----------------------------- | ----------------------------------------------------- |
| FieldDiff ≥ full_regen 40/144 | 强 method paper                                        |
| FieldDiff 30–39/144           | 中等 method paper，two-model evidence still good         |
| FieldDiff < 25/144            | LLaDA-specific positive + Dream limitation，需要弱化 claim |

## 第二优先级：跑 no-gold lightweight setting

不需要一开始全量，先跑 50 cases。目标不是超过 gold-feedback，而是证明没有 gold 也有趋势。

至少报告：

| Setting                 | FieldDiff success |
| ----------------------- | ----------------: |
| gold-feedback           |            42/121 |
| schema-only             |                 ? |
| schema + weak grounding |                 ? |
| schema + execution      |                 ? |

如果 no-gold 完全崩，那论文必须明确是 controlled repair / oracle feedback setting。

## 第三优先级：case-level paired analysis

必须做：

* McNemar test；
* paired bootstrap；
* FieldDiff-only wins；
* full_regen-only wins；
* overlap cases；
* 按错误类型拆分。

尤其要知道 42 个成功里来自哪里：

| Error type           | FieldDiff repaired | full_regen repaired |
| -------------------- | -----------------: | ------------------: |
| function_selection   |                    |                     |
| schema_error         |                    |                     |
| missing_required_arg |                    |                     |
| semantic_mismatch    |                    |                     |
| json_syntax          |                    |                     |

这个表可以直接解释 FieldDiff 到底修了什么。

## 第四优先级：修 K

现在 K 没收益，不要硬写。你可以尝试：

* temperature 0.2 / 0.4；
* explicit “provide 3 candidate field tables”；
* function top-k then argument repair；
* field-order perturbation；
* per-field candidate generation；
* duplicate state rate 统计。

如果修不好，删掉 K，把 FieldDiff-validator 当主方法。

---

# 11. 最终判断

**非常好。这个结果比 v2/v3 都强一档。**

| 维度                   | 判断                                                          |
| -------------------- | ----------------------------------------------------------- |
| LLaDA 主结果            | 强，42/121 明显超过 full_regen 26/121                             |
| JSON 问题              | 解决了，validity 1.0                                            |
| destructive edit     | 很好，0.0                                                      |
| argument F1          | 明显提升                                                        |
| validator remask 必要性 | 得到证明，11/121 → 42/121                                        |
| K-state search       | 当前没贡献                                                       |
| Dream 结论             | smoke 很强，但 full 未完成                                         |
| 最大论文风险               | gold-feedback setting                                       |
| 当前论文形态               | 可以冲 method paper，但要补 Dream full / no-gold / paired analysis |

现在最稳的结论是：

> **FieldDiff-validator 是目前第一个真正跑出来的正向方法版本。它证明把 tool-call repair 从 token-level JSON infilling 提升到 schema-field-level denoising 是有效的。**

接下来不要再大改方法。先把 **Dream full、no-gold、paired analysis、error-type breakdown** 补齐。只要 Dream full 不崩，这个方向就可以认真写论文了。
