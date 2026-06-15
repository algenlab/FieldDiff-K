结论先说：

> **FieldDiff-Lite 不是失败，但也没有达到“方法增强成功”的目标。**
> 它证明了 no-gold risk-localized FieldDiff 明显强于 no-gold full regeneration，但没有超过你已有的 grounded validator-remask。
> 所以它现在更适合作为 **no-gold self-localization analysis**，还不能替代当前主方法。

---

# 1. 主结果怎么看

最新 FieldDiff-Lite full-pool 结果是：

| Model | no-gold full_regen | no-remask | current grounded validator | **FieldDiff-Lite** |
| ----- | -----------------: | --------: | -------------------------: | -----------------: |
| LLaDA |              7/121 |     2/121 |                 **20/121** |         **16/121** |
| Dream |             15/144 |    22/144 |                 **54/144** |         **54/144** |

这说明两件事：

第一，**FieldDiff-Lite 明显强于 no-gold full_regen**。LLaDA 是 16/121 vs 7/121，paired p=0.035；Dream 是 54/144 vs 15/144，paired p=4.0e-08。这个结果说明“field-level risk localization + remasking”比直接整段重生成更适合 no-gold repair。

第二，**FieldDiff-Lite 没有超过当前 grounded validator-remask**。LLaDA 从 20/121 降到 16/121；Dream 完全持平 54/144。也就是说，新的统一 risk localizer 没有比已有 grounded proxy 更强。

所以不能写：

> FieldDiff-Lite significantly improves over our previous no-gold method.

只能写：

> FieldDiff-Lite significantly improves over no-gold full regeneration, but does not yet improve over the stronger grounded validator-remask baseline.

---

# 2. 它的正面价值是什么？

## 2.1 它证明 no-gold repair 不是完全没戏

以前最大问题是：no-gold 结果弱，像是必须靠 gold/oracle 才能修。现在 FieldDiff-Lite 至少证明：

> 在无 gold 情况下，只要用 schema、grounding、function compatibility、DLM instability 这些通用风险信号控制 remasking，也能明显超过 no-gold full regeneration。

这点有意义，因为 CRITIC 这类 self-correction 工作也说明，外部反馈/验证信号能帮助模型修正输出，而不是单纯让模型自由重答。([ICLR 会议论文集][1])

## 2.2 它给出了真正的 localization metrics

之前 grounded proxy 只是看最终成功率。现在 FieldDiff-Lite 报了：

| Model | localization precision | localization recall | top1 hit |
| ----- | ---------------------: | ------------------: | -------: |
| LLaDA |                  0.379 |               0.208 |    0.384 |
| Dream |                  0.504 |               0.398 |    0.512 |

这很重要。它说明 localizer 不是完全乱选字段，尤其 Dream 的 top-1 hit 已经超过 0.5。但 recall 仍然低，说明它经常没找到所有错误字段。

这可以写成一个很清楚的分析：

> FieldDiff-Lite can identify some erroneous fields without gold feedback, but localization recall remains the main bottleneck.

## 2.3 它证明 LLaDA 和 Dream 差异很大

Field parse success：

| Model | FieldDiff-Lite field_parse_success_rate |
| ----- | --------------------------------------: |
| LLaDA |                                   0.395 |
| Dream |                                   0.753 |

Dream 的 parser / field-table alignment 明显更好，所以 Dream 的 no-gold 结果也更强。LLaDA 的主要问题仍然是：field output 格式不稳定，parser 读不出来。

这个是很有价值的 model-specific finding。

---

# 3. 它的问题在哪里？

## 问题 1：没有超过当前 grounded validator

这是最大问题。你设计 FieldDiff-Lite 的目标是把 grounded proxy 升级成更统一、更强的 no-gold localizer。但结果是：

* LLaDA：16/121 < 20/121；
* Dream：54/144 = 54/144。

所以，**作为“方法增强”，现在不够强。**

更准确的定位是：

> FieldDiff-Lite formalizes no-gold field risk localization, but the current implementation does not improve over the previous grounded schedule.

---

## 问题 2：instability signal 基本没起作用

报告里写得很清楚：

* LLaDA instability triggered rate：0.0275；
* Dream instability triggered rate：0.0231。

这太低了，说明你加的 DLM-native signal 几乎没参与决策。

所以如果你论文里强调：

> We use DLM field instability.

审稿人会问：它到底贡献了多少？

现在必须做 ablation：

| Variant                 | 目的                                          |
| ----------------------- | ------------------------------------------- |
| without-instability     | 看 instability 是否有贡献                         |
| instability-only add-on | 看它是否能独立带来提升                                 |
| full                    | schema + grounding + function + instability |

如果 full 和 without-instability 一样，那 instability 不能作为主贡献。

---

## 问题 3：LLaDA localizer recall 太低

LLaDA localization recall 只有 0.208，说明它只能找出约 20% 的错误字段。就算 precision 还可以，recall 太低会导致很多错误字段没被 mask，repair 当然修不好。

这解释了为什么 LLaDA Lite 只有 16/121，甚至低于 grounded validator 的 20/121。

---

# 4. 这个结果对论文意味着什么？

现在论文主线应该这样分层：

## 主方法一：FieldDiff-validator

这是最强 controlled setting：

> 给定 localized validator feedback，FieldDiff 在 LLaDA 和 Dream 上显著超过 full regeneration。

这是主结果。

## 主方法二 / 分析方法：FieldDiff-Lite

FieldDiff-Lite 现在还不能当主方法替代 FieldDiff-validator，但可以作为 no-gold realism analysis：

> 在无 gold 的情况下，FieldDiff-Lite 明显强于 no-gold full regeneration，并提供字段定位质量分析；但它还不能超过更强的 grounded validator-remask，说明 autonomous field localization 仍是瓶颈。

这和 BFCL 的任务性质也对齐。BFCL 评估的是模型准确调用 functions/tools 的能力，包含 serial/parallel calls 和 AST evaluation；它不是只测 JSON 格式，而是测函数和参数是否正确。([Proceedings of Machine Learning Research][2])

所以你可以说：

> FieldDiff-Lite moves toward autonomous repair, but no-gold field localization remains substantially harder than localized-feedback repair.

---

# 5. 能不能继续优化？该怎么优化？

我建议别再大改方法，只做三个小的、最有价值的诊断/优化。

## A. 先做 signal ablation

报告里已经建议了，这个必须做：

| Ablation            | 目的                       |
| ------------------- | ------------------------ |
| schema-only         | 看结构信号有多少贡献               |
| grounding-only      | 看 value grounding 是否仍是主力 |
| function-only       | 看 function risk 是否误伤     |
| without-instability | 看 DLM instability 是否有用   |
| full                | 当前方法                     |

尤其要看 Dream：如果 grounding-only 已经等于 full，那 FieldDiff-Lite 其实主要还是 grounding proxy，而不是完整 risk model。

## B. 分析 Lite vs validator 的 left-only cases

现在 paired analysis 显示：

* LLaDA：validator-only 4 个，Lite-only 0 个；
* Dream：双方各 4 个。

这非常关键。要人工看这些 case：

* Lite 为什么漏掉 LLaDA 的 4 个？
* Dream Lite-only 的 4 个是不是说明 risk model 真有新增能力？
* function risk 是否误切？
* grounding risk 是否过高/过低？

如果 Lite 的失败来自 function risk 误触发，就应该调保守；如果来自 grounding recall 低，就改 grounding scorer。

## C. 不要再强调 instability，除非 ablation 显示有效

DINGO 这类 DLM constrained decoding 论文的贡献在于正式解决 diffusion LLM 的 formal constraint 问题，比如 regex / fixed-schema JSON，并且有明确算法保证。([OpenReview][3])
我们的 FieldDiff-Lite 如果强调 DLM-native instability，但实验上触发率 2–3%，会显得贡献不实。

现在更稳的表述是：

> FieldDiff-Lite uses a training-free risk localizer over schema, grounding, function compatibility, and optional DLM field instability.

把 instability 放成 optional / auxiliary，而不是核心。

---

# 6. 最终判断

我给这个结果的评价是：

| 维度                         | 判断                                                       |
| -------------------------- | -------------------------------------------------------- |
| 是否比 no-gold full_regen 强   | **是，且显著**                                                |
| 是否比当前 grounded validator 强 | **否**                                                    |
| 是否证明 risk localizer 有定位能力  | **部分证明，有非零 precision/recall/top1 hit**                   |
| 是否能作为主方法                   | **暂时不够**                                                 |
| 是否能作为 no-gold analysis     | **很合适**                                                  |
| 最大瓶颈                       | LLaDA parse / localization recall；instability signal 贡献弱 |
| 下一步                        | 做 ablation + case analysis，不要继续大改                        |

所以，最终结论是：

> **FieldDiff-Lite 是一个合格的 no-gold extension，但不是新的主胜点。它的价值在于证明：无 gold 的 field risk localization 能显著超过 no-gold full regeneration，并能量化 localization quality；但当前 autonomous localization 还不够强，无法超过已有 grounded validator-remask。**

[1]: https://proceedings.iclr.cc/paper_files/paper/2024/hash/fef126561bbf9d4467dbb8d27334b8fe-Abstract-Conference.html?utm_source=chatgpt.com "CRITIC: Large Language Models Can Self-Correct with ..."
[2]: https://proceedings.mlr.press/v267/patil25a.html?utm_source=chatgpt.com "The Berkeley Function Calling Leaderboard (BFCL)"
[3]: https://openreview.net/forum?id=KaYMGsnZ4R&utm_source=chatgpt.com "DINGO: Constrained Inference for Diffusion LLMs"
