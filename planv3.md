不算“全盘不好”，但确实暴露了一个很关键的问题：

> **FieldDiff 的主结果依然很强；但是 no-gold 方向目前只在 Dream 上有明显进展，LLaDA 基本没救起来。**

所以判断要分开：

1. **gold-feedback / validator-localized 主实验：依然很好，可以写论文主结果。**
2. **plain no-gold：很弱。**
3. **grounded no-gold：Dream 明显改善，LLaDA 仍然弱。**
4. **如果你的目标是“完全无 gold 自主修复”，现在还不够；如果目标是“validator-localized repair + no-gold realism check”，现在仍然有意义。**

---

# 1. 新结果到底变了什么

之前 plain no-gold 是：

| Model | plain no-gold FieldDiff-validator |
| ----- | --------------------------------: |
| LLaDA |                         4/50 = 8% |
| Dream |                        8/50 = 16% |

现在加了 grounded proxy 后：

| Model | grounded no-gold FieldDiff-validator |
| ----- | -----------------------------------: |
| LLaDA |                           5/50 = 10% |
| Dream |                          20/50 = 40% |

所以，**Dream 变好了很多，LLaDA 只多修对 1 个 case。**

文件里 paired analysis 也很清楚：LLaDA grounded-only wins 只有 1 个，plain-only wins 0，McNemar p=1.0，不显著；Dream grounded-only wins 12 个，plain-only wins 0，McNemar p=0.000488，显著。

也就是说：

> **grounding proxy 对 Dream 有用，对 LLaDA 基本没用。**

---

# 2. 这个结果是不是“很差”？

## 如果看 LLaDA no-gold：是，很差

LLaDA grounded no-gold：

* repair success：5/50
* field parse success：0.312
* JSON validity：1.0
* schema validity：0.9
* destructive edit：0

这个说明 FieldDiff 的结构层面还是稳的，JSON 没坏，schema 也不错；但**语义修复没做起来**。而且 field_parse_success 只有 0.312，说明 LLaDA 在 no-gold grounded prompt 下连字段表解析都不稳定。

所以 LLaDA no-gold 目前不能作为正向结果讲，只能作为 limitation。

## 如果看 Dream no-gold：不差，甚至有希望

Dream grounded no-gold：

* repair success：20/50 = 40%
* argument F1：0.702
* JSON validity：1.0
* schema validity：0.98
* field parse success：0.72
* destructive edit：0.02

这个其实是不错的。尤其和 Dream plain no-gold 比：

| 指标                  | plain no-gold | grounded no-gold |
| ------------------- | ------------: | ---------------: |
| repair success      |          8/50 |        **20/50** |
| argument F1         |         0.614 |        **0.702** |
| field parse success |         0.342 |        **0.720** |
| JSON validity       |           1.0 |              1.0 |
| schema validity     |          0.98 |             0.98 |
| destructive edit    |           0.0 |             0.02 |

这说明 grounded proxy 确实解决了一部分 no-gold 失败：plain no-gold 在 schema-valid 但语义错时会提前停止，而 grounded proxy 会继续修。文件里也明确说，Dream 新增成功全部来自 plain no-gold 内部判定为 `none` 后提前停止的 case。

所以 Dream 不是坏结果，是一个**部分正向结果**。

---

# 3. 现在真正的问题是什么？

现在可以很明确地说：

> **FieldDiff 的 repair mechanism 是有效的，但 no-gold error localization 仍然不稳，且模型差异很大。**

这和 self-correction 领域的结论是一致的。没有外部反馈时，LLM 自己判断哪里错本来就很难；“Large Language Models Cannot Self-Correct Reasoning Yet” 明确研究了无外部反馈的 intrinsic self-correction，发现模型在 reasoning 任务中很难自我修正，甚至可能变差。([arXiv][1])

相反，有外部工具/验证器反馈时，自修复会可靠很多。CRITIC 这类工作就是通过工具交互反馈让 LLM verify and correct its output，强调 external feedback 对 self-correction 的重要性。([OpenReview][2])

所以你的结果不是反常，而是说明：

> **无 gold 自主定位错误比“给定错误定位后修复”难得多。**

---

# 4. 那这篇还有意义吗？

有，但 paper claim 必须非常精准。

现在不能写：

> FieldDiff enables autonomous no-gold tool-call repair.

这肯定不行。

应该写：

> **FieldDiff is effective for validator-localized tool-call repair; no-gold experiments show that semantic error localization remains the bottleneck.**

这个是有意义的。因为 BFCL 这类 benchmark 本来就是为了评估模型准确调用 functions/tools，包含 serial/parallel function calls 和 AST evaluation；tool calling 的难点不只是 JSON 合法性，而是函数和参数是否准确。([OpenReview][3])

你的贡献可以是：

1. **FieldDiff 证明 structured field-level denoising 比 full regeneration 更适合 localized repair。**
2. **Gold-feedback 主实验在 LLaDA 和 Dream 都显著超过 full_regen。**
3. **No-gold 结果揭示：当前 DLM 的主要瓶颈不是修复器，而是错误字段定位器。**
4. **Grounded no-gold 在 Dream 上显著改善，说明 query-grounding proxy 是可行方向，但跨模型不稳定。**

这仍然是一篇清楚的论文。

---

# 5. 当前结果应该怎么写进论文

## 主结果表

放 gold-feedback / validator-localized：

| Model | full_regen |   FieldDiff |
| ----- | ---------: | ----------: |
| LLaDA |     26/121 |  **42/121** |
| Dream |     40/144 | **102/144** |

这个是主结果。paired test 也强，尤其 Dream。

## Realism check 表

单独放 no-gold，不要和主表混：

| Model | plain no-gold | grounded no-gold |
| ----- | ------------: | ---------------: |
| LLaDA |          4/50 |             5/50 |
| Dream |          8/50 |            20/50 |

然后解释：

> no-gold remains difficult. Grounded proxy substantially improves Dream but not LLaDA, indicating that semantic field localization is the remaining unsolved component.

这样审稿人会觉得你诚实，而不是藏问题。

---

# 6. 是否应该继续优化 no-gold？

我建议：**不要无限优化。先做一个很小的下一步确认。**

因为目前 no-gold 的问题不是 FieldDiff 主循环，而是 localizer/scorer。继续调 K 没意义，文件里 K 还是完全没有额外收益。

下一步只做三个小实验：

## A. 跑 full_regen 在同一个 50-case no-gold 子集上的结果

现在 no-gold 50-case 里没有对应的 full_regen 同子集结果。你不能把 Dream grounded 20/50 直接和 full 144 的 full_regen 40/144 比，因为样本不一样。

要补：

| Model | 50-case full_regen | plain no-gold | grounded no-gold |
| ----- | -----------------: | ------------: | ---------------: |
| LLaDA |                  ? |          4/50 |             5/50 |
| Dream |                  ? |          8/50 |            20/50 |

如果 Dream grounded 20/50 接近或超过同子集 full_regen，那 no-gold 就很有说服力。

## B. 检查 LLaDA field_parse 失败样本

LLaDA grounded field_parse_success_rate 从 0.113 到 0.312，虽然提升了，但还是太低。Dream 是 0.72。

这说明 LLaDA 主要死在输出格式/解析上。你应该抽 20 个 LLaDA parse failure 看看：

* 是不是没有按 `path = value` 输出？
* 是不是输出解释文字？
* 是不是字段 path 不匹配？
* 是不是 value 格式不对？
* 是不是 prompt 对 LLaDA 不友好？

如果只是 parser/prompt 问题，LLaDA 还有救。

## C. 把 grounded proxy 拆成两个 ablation

现在 grounded proxy 同时做：

1. function candidate 重排；
2. schema-valid 但字段值不被用户请求支持时继续修复。

要拆开：

| 方法                     | 目的                      |
| ---------------------- | ----------------------- |
| function-grounded only | 看是否修 function selection |
| value-grounded only    | 看是否修 semantic mismatch  |
| both                   | 当前 grounded proxy       |

因为 Dream 的新增成功来自 schema-valid 但语义错后继续修，说明 value-grounding 可能才是主要贡献。

---

# 7. 我的最终判断

这个新结果不是“论文没了”，而是把边界划得更清楚。

| 问题                             | 判断                                       |
| ------------------------------ | ---------------------------------------- |
| gold-feedback 主方法是否还强？         | **强，没变**                                 |
| no-gold 是否强？                   | **不强**                                   |
| grounded no-gold 是否有希望？        | **Dream 有希望，LLaDA 很弱**                   |
| 是否还能写 method paper？            | **可以，但必须限定为 validator-localized repair** |
| 是否能宣称真实自主 tool-calling repair？ | **不能**                                   |
| 下一步是否继续死磕 no-gold？             | **只做小规模诊断，不要无限调**                        |

最稳的论文定位是：

> **FieldDiff solves the repair problem given localized verifier feedback; no-gold experiments show that autonomous semantic error localization remains open.**

中文就是：

> **FieldDiff 解决的是“知道哪里错之后怎么修”；但“不知道哪里错时怎么找错”还没解决。**

这不是没有意义。恰恰相反，它把问题拆清楚了：
**repair mechanism 已经有效，error localization 是下一篇/后续工作的核心。**

[1]: https://arxiv.org/abs/2310.01798?utm_source=chatgpt.com "Large Language Models Cannot Self-Correct Reasoning Yet"
[2]: https://openreview.net/forum?id=Sx038qxjek&utm_source=chatgpt.com "CRITIC: Large Language Models Can Self-Correct with..."
[3]: https://openreview.net/forum?id=2GmDdhBdDk&utm_source=chatgpt.com "The Berkeley Function Calling Leaderboard (BFCL): From ..."
