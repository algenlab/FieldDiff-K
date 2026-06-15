结论：**训练版 FieldDiff-Learned 有价值，但没有成为主方法。**
它明显提升了“字段定位质量”，尤其是 precision / recall / top1 hit；但这种定位提升没有稳定转化成 repair success。也就是说：

> **localizer 学会了更好地找错字段，但 DLM 不一定能把这些字段修好。**

这非常关键。它说明现在瓶颈已经从 “能不能定位错误字段” 进一步暴露为：

> **定位之后，DLM 的字段重填能力、字段迁移能力、函数切换稳定性仍然不足。**

---

## 1. 训练设计本身是合理的

`fielddiff_learned` 是 no-gold self-localized FieldDiff：输入初始失败 tool call、用户 prompt、schema，由 learned localizer 给每个字段打风险分，然后 mask top-risk fields，再让 DLM 重填字段。训练只作用于 field localizer，不训练 LLaDA/Dream；repair/test 阶段不使用 gold；特征也限制在 schema、prompt、当前 call、field value、schema hints、function rank 和 FieldDiff-Lite risk features，没有写 BFCL/NexusRaven 特定规则。

这个设定是干净的，尤其是你们用了 cross-model repair：LLaDA repair 用 Dream failure pool 训练出的 localizer，Dream repair 用 LLaDA failure pool 训练出的 localizer；NexusRaven 用 BFCL combined localizer，而且 NexusRaven 标签没有参与训练。这个能缓解“同模型同数据过拟合”的质疑。

---

## 2. Localizer 本身学得不错

训练 / held-out metrics 是不错的：

| Train pool             | eval precision | eval recall | eval F1 |
| ---------------------- | -------------: | ----------: | ------: |
| LLaDA BFCL failures    |          0.651 |       0.953 |   0.774 |
| Dream BFCL failures    |          0.508 |       0.970 |   0.667 |
| Combined BFCL failures |          0.570 |       0.961 |   0.716 |

这说明 learned localizer 确实能从特征里学到“哪些字段可能错”。尤其 recall 很高，说明它倾向于多抓错误字段。

在 repair 过程中的 localization metrics 也明显优于 FieldDiff-Lite：

| Model | Method  | parse success | precision |    recall |  top1 hit |
| ----- | ------- | ------------: | --------: | --------: | --------: |
| LLaDA | Lite    |         0.395 |     0.379 |     0.208 |     0.384 |
| LLaDA | Learned |     **0.774** | **0.722** | **0.582** | **0.727** |
| Dream | Lite    |         0.753 |     0.504 |     0.398 |     0.512 |
| Dream | Learned |     **0.936** | **0.573** | **0.664** | **0.714** |

这个表很重要：**learned localizer 确实把字段定位做强了**。

---

## 3. 但 repair success 没有稳定提升

BFCL failure-pool 主结果：

| Model | full_regen |       Lite | grounded validator |    Learned | gold FieldDiff |
| ----- | ---------: | ---------: | -----------------: | ---------: | -------------: |
| LLaDA |      7/121 | **16/121** |             20/121 |     14/121 |         42/121 |
| Dream |     15/144 |     54/144 |             54/144 | **62/144** |        102/144 |

Dream 上 Learned 从 54/144 提到 62/144，是正向趋势；但 paired p=0.200，不显著。LLaDA 上 Learned 反而从 16/121 掉到 14/121。

和 full_regen 比：

* Dream：62/144 vs 15/144，显著，p=1.75e-10；
* LLaDA：14/121 vs 7/121，提升但不显著，p=0.118。

所以 Learned 可以说：

> **明显强于 no-gold full regeneration，尤其 Dream；但还没有稳定超过 Lite 或 grounded validator。**

不能说：

> Learned localizer 是新的主方法。

---

## 4. 为什么定位更好了，修复反而没明显更好？

这是当前最重要的分析点。

### 原因一：高 recall 可能导致 over-masking

Learned localizer recall 很高，说明它更倾向于多 mask 字段。多 mask 的好处是更不容易漏掉错字段；坏处是 DLM 要重填更多字段，增加了破坏原本可用字段的风险。

尤其对 LLaDA，定位质量虽然大幅提升，但 repair success 从 16/121 降到 14/121。这说明 LLaDA 的字段重填能力不够稳定：**找对更多字段，不等于能修好更多字段。**

### 原因二：DLM refilling 是独立瓶颈

你们现在的结果说明了一个分离现象：

```text
localization quality ↑
repair success 不一定 ↑
```

这说明 FieldDiff 的瓶颈不只是 localizer，还有 DLM 对 masked fields 的 conditional generation 能力。

这个也符合 DLM agent/tool-use 的现有观察。DiffuAgent 对 LLaDA/Dream 这类 dLLM 的 agentic workflow 评估指出，dLLM 在 tool-calling 场景中难以维持 strict JSON schemas / symbolic precision，需要更精确、因果、逻辑 grounded 的机制进入 denoising process。([OpenReview][1])

### 原因三：LLaDA 和 Dream 行为差异很大

Dream 对 learned localizer 比较友好：BFCL 从 54 到 62，NexusRaven 从 13 到 19；LLaDA 则 BFCL 从 16 到 14，NexusRaven 从 5 到 4。

这说明方法不是纯粹的 localizer 问题，还和具体 DLM backbone 的 field completion behavior 强相关。

---

## 5. NexusRaven 结果：有正向趋势，但不够强

NexusRaven 外部 smoke：

| Model | full_regen |     Lite | grounded validator |   Learned |
| ----- | ---------: | -------: | -----------------: | --------: |
| LLaDA |       3/73 | **5/73** |           **5/73** |      4/73 |
| Dream |      10/93 |    13/93 |              17/93 | **19/93** |

Dream 上 Learned 是当前最好，19/93；相对 Lite 是 13→19，相对 full_regen 是 10→19，但 paired p 分别是 0.180 和 0.064，仍未达到常规显著。LLaDA 上 Learned 还低于 Lite。

NexusRaven localizer metrics 也显示强烈模型差异：

| Model            | precision | recall | top1 hit |
| ---------------- | --------: | -----: | -------: |
| NexusRaven LLaDA |     0.190 |  0.221 |    0.246 |
| NexusRaven Dream |     0.527 |  0.580 |    0.789 |

这说明 BFCL-trained localizer 到 NexusRaven 的迁移在 Dream 上还可以，在 LLaDA 上很差。

所以 NexusRaven 仍然只能写成：

> external smoke shows a positive Dream trend but uneven cross-dataset generalization.

不能写成强外部泛化结果。

---

## 6. 这对 paper 定位有什么影响？

目前 paper 不能变成：

> FieldDiff-Learned solves no-gold tool-call repair.

也不能变成：

> Learned localizer is the main method.

更稳的定位是：

> **FieldDiff-Learned shows that oracle-localized feedback can be partially distilled into a no-gold field-risk model, improving localization quality and giving positive trends on Dream, but repair success remains limited by the DLM’s field refilling ability.**

这其实是一个很有价值的 finding，因为它把问题拆成了两部分：

1. **错误字段定位**：learned localizer 能显著改善；
2. **字段重填修复**：DLM backbone 仍然不稳定，导致定位提升不能完全转化为成功率。

CRITIC 这类反馈式 self-correction 工作说明外部反馈对修复很重要；BFCL 本身又是一个评估 function/tool calling 的 benchmark，覆盖 real-world function calling settings。你的结果可以接在这个脉络上：**对 DLM 来说，仅有更好的 field-localized feedback 还不够，field-level denoising/refilling 本身也需要更强。** ([OpenReview][2])

---

## 7. 现在该怎么写最稳？

建议主线仍然是：

> **FieldDiff-validator：localized-feedback field denoising 是主方法。**

然后 no-gold 部分分两层：

### FieldDiff-Lite

Training-free no-gold localizer，显著强于 no-gold full_regen，但弱于 localized feedback。

### FieldDiff-Learned

Learned no-gold localizer，显著改善 localization metrics；Dream 有 positive trend，但 repair success 不稳定，因此作为 exploratory no-gold variant / future direction。

这样写最稳。

---

## 8. 还要不要继续增强 Learned？

短期不建议继续堆模型。你现在真正应该做的是诊断：

### A. 看 Learned 多 mask 了哪些字段

比较 Lite vs Learned：

```text
Learned-only selected fields
Lite-only selected fields
over-masked fields
missed fields
```

如果 Learned 成功定位但修坏，说明要控制 mask 数量。

### B. 做 top-1-only Learned

现在 learned localizer recall 很高，可能 mask 太多。试一个版本：

```text
只 mask top-1 field
```

或：

```text
mask score > threshold 的字段，但最多 1 个
```

目标是降低 over-masking，尤其 LLaDA。

### C. 加 confidence threshold

如果 localizer score 不够高，不修。避免无谓重填。

### D. 分析 repair failure 是 localization 错还是 refill 错

对每个失败 case 标：

```text
wrong field selected?
correct field selected but wrong refill?
correct refill but evaluation mismatch?
```

这会决定下一步是改 localizer，还是改 DLM field refill prompt。

---

## 9. 最终判断

| 问题                          | 判断                              |
| --------------------------- | ------------------------------- |
| learned localizer 有没有学到东西？  | **有，localization metrics 大幅提升** |
| repair success 是否显著超过 Lite？ | **没有**                          |
| Dream 是否有正向趋势？              | **有，但不显著**                      |
| LLaDA 是否改善？                 | **没有，反而下降**                     |
| NexusRaven 是否泛化？            | **Dream 有趋势，LLaDA 弱**           |
| 是否能作为主方法？                   | **不能**                          |
| 是否能作为 paper 分析？             | **很有价值**                        |

一句话：

> **FieldDiff-Learned 证明“错误定位”可以被学习出来，但也证明“定位更好 ≠ 修复更好”。这反而加强了论文的核心分析：DLM tool-call repair 的瓶颈分成 localization 和 field refilling 两部分，当前最可靠的结果仍然来自 localized-feedback FieldDiff-validator。**

[1]: https://openreview.net/forum?id=Jm9Syqh4N7&utm_source=chatgpt.com "The Bitter Lesson of Diffusion Language Models for Agentic..."
[2]: https://openreview.net/forum?id=Sx038qxjek&utm_source=chatgpt.com "CRITIC: Large Language Models Can Self-Correct with..."
