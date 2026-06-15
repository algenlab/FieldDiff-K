我看完统一总结后，判断如下：

> **够写成 paper，但不是“强方法碾压型 paper”。**
> 现在最稳的形态是：**一个 DLM tool-call repair 的方法 + 系统分析 paper**。
> 如果想冲 AAAI/ACL/EMNLP 主会，当前结果有机会但风险不低；如果目标是 Findings / workshop / CCF-B 风格，已经比较够了。

核心问题不是“实验不够多”，而是：

> **主方法最强结果依赖 localized / gold-like validator feedback；no-gold 系列方法有正向趋势，但没有稳定成为强主方法。**

---

# 1. 现在这套结果的真实强点

## 1.1 FieldDiff-validator 主结果很强

最强结果依然是 localized-feedback 的 `FieldDiff-validator`：

| Model | full_regen | FieldDiff-validator |  提升 |
| ----- | ---------: | ------------------: | --: |
| LLaDA |     26/121 |          **42/121** | +16 |
| Dream |     40/144 |         **102/144** | +62 |

而且 FieldDiff-validator 在两个模型上都做到 JSON validity 1.0、destructive edit rate 0.0。LLaDA paired McNemar p=0.0195，Dream p≈6.39e-15。

这个是可以写 paper 的。它说明：

> **如果错误字段能被定位，DLM 的 field-level denoising repair 明显比 full regeneration 更适合 tool-call repair。**

这不是小结论。

---

## 1.2 它解决了旧 local JSON remask 的核心失败

旧 ToolRemask / local JSON remask 的问题是 DLM 在 raw JSON token 上补字段时会破坏结构。现在 FieldDiff 把 JSON 提升成 schema-field state，让 controller 保证 serialization，所以结构稳定性直接上来了。你们结果里 FieldDiff-validator 的 JSON validity 是 1.0，而旧 planv3 parser_remask 在 LLaDA / Dream 上 JSON validity 明显低得多。

这个可以作为核心论点：

> **DLM tool-call repair 不应该在 raw JSON token space 里做，而应该在 schema-field space 里做。**

这和 DINGO / CFG 的方向不同。DINGO 是 diffusion LLM constrained decoding，核心是保证 regex / fixed-schema JSON 等 formal constraints，目标是让最终字符串结构合法；它不是做失败 tool call 的字段级语义修复。([OpenReview][1])

---

## 1.3 你们做出了很完整的 no-gold 负责任分析

你们不是只报 gold-feedback 正结果。你们还系统做了：

* FieldDiff-Lite：training-free no-gold risk localization；
* FieldDiff-Learned：学习型 localizer；
* top1 follow-up；
* FieldDiff-VR：candidate repair + verifier reranking；
* FieldDiff-VR-AR：Qwen verifier negative result；
* NexusRaven external smoke。

这让 paper 的可信度比单一正结果强很多。

尤其 VR 的结果有价值：Dream 上 BFCL 从 Lite/grounded 的 54/144 到 61/144，NexusRaven Dream 从 full_regen 10/93、Lite 13/93、grounded 17/93、Learned 19/93 到 VR 22/93；NexusRaven Dream 上 VR 相比 full_regen 和 Lite 是显著的。

所以 no-gold 部分虽然不是强胜点，但能支撑一个清楚结论：

> **autonomous no-gold repair 有非平凡收益，但仍不能替代 localized feedback。**

---

# 2. 现在这篇 paper 的主要弱点

## 2.1 最大弱点：主方法依赖 localized feedback

FieldDiff-validator 的强结果来自 localized / gold-like validator feedback。no-gold 方法里：

| Method                             |      LLaDA |       Dream |
| ---------------------------------- | ---------: | ----------: |
| no-gold full_regen                 |      7/121 |      15/144 |
| FieldDiff-Lite                     |     16/121 |      54/144 |
| FieldDiff-Learned                  |     14/121 |      62/144 |
| FieldDiff-VR                       |     14/121 |      61/144 |
| gold/localized FieldDiff-validator | **42/121** | **102/144** |

这说明 no-gold 仍然距离 localized upper bound 很远。

所以不能写：

> FieldDiff solves autonomous DLM tool calling.

只能写：

> FieldDiff solves localized-feedback repair; no-gold variants reveal autonomous localization/candidate selection remains the bottleneck.

这个区别很重要。

---

## 2.2 no-gold 方法没有统一最强

你们试了 Lite、Learned、VR、VR-AR，结论是：

| 方法           | 结论                                       |
| ------------ | ---------------------------------------- |
| Lite         | 比 no-gold full_regen 强，但弱于 / 持平 grounded |
| Learned      | localization 变好，但 repair success 不稳定     |
| top1 Learned | 明显变差，说明不是简单 over-masking                 |
| VR           | Dream 有价值，LLaDA 不稳                       |
| VR-AR        | 完全不提升，只增加延迟                              |

这说明目前还没有一个漂亮的 no-gold 主方法可以说：

> 我们稳定解决了 autonomous repair。

这会影响主会说服力。

---

## 2.3 外部泛化还偏弱

NexusRaven 是好选择，因为 NexusRaven-V2 本身支持 single、parallel、nested function calls。([GitHub][2])

但你们目前只转换了 100 个 single-call literal-parseable 样本，结果是：

| Dataset    | Model | full_regen |  Lite | Learned |    VR |
| ---------- | ----- | ---------: | ----: | ------: | ----: |
| NexusRaven | LLaDA |       3/73 |  5/73 |    4/73 |  7/73 |
| NexusRaven | Dream |      10/93 | 13/93 |   19/93 | 22/93 |

方向是正的，但样本小、提升有限，除了 Dream VR 对 full_regen/Lite 有显著性，整体还不足以说泛化很强。

所以如果投主会，reviewer 可能会问：

> 是否主要是 BFCL-derived repair pool 上的现象？

---

# 3. 够不够发 paper？

## 我的判断

| 投稿目标                  | 当前状态                       |
| --------------------- | -------------------------- |
| Workshop              | **够，而且比较扎实**               |
| Findings / CCF-B 类    | **够，有较大机会**                |
| AAAI / ACL / EMNLP 主会 | **可以冲，但风险中高**              |
| NeurIPS / ICLR 主会     | **除非补更强 no-gold 或理论，否则偏难** |

如果你按下面这个定位写，paper 是成立的：

> **DLM tool-call repair should operate over schema fields rather than raw JSON tokens. FieldDiff shows that localized schema-field denoising substantially outperforms full regeneration. A systematic no-gold study with Lite/Learned/VR shows that autonomous repair remains limited by field localization, candidate generation, and verifier ranking.**

这不是一个单纯“方法碾压”paper，而是一个：

> **method + diagnostic study paper**

这种 paper 是可以发的。

---

# 4. 论文核心论点应该怎么定

不要把核心写成：

> grounded validator 很强。

这会显得像 oracle trick。

应该写成：

> **Localized schema-field denoising is the right abstraction for DLM tool-call repair.**

更完整：

> **Existing constrained decoding methods improve formal validity, but tool-call correctness is defined over functions and arguments. FieldDiff lifts repair from token-level JSON strings to schema-field states. Under localized verifier feedback, it repairs failed dLLM tool calls more effectively than full regeneration while preserving valid fields. No-gold variants show positive but limited progress, revealing autonomous field localization and candidate selection as the remaining bottlenecks.**

这条线和相关工作能接上：

* BFCL 评估的是真实 function calling，包括 serial/parallel function calls 和 AST evaluation，不是普通 JSON 格式合法性。([Proceedings of Machine Learning Research][3])
* DiffuAgent / Bitter Lesson 已经指出 LLaDA、Dream 等 dLLM 在 BFCL/tool-calling 场景中缺乏 strict JSON schema / symbolic precision，难以作为可靠 agent backbone。([arXiv][4])
* CRITIC 说明 external feedback 对 self-correction 很重要。([OpenReview][5])
* DINGO / CFG 类工作解决 formal validity，而你们解决 field-level semantic repair。([OpenReview][1])

这是一条合理的 paper narrative。

---

# 5. 还有没有更 tricky 或更 solid 的方法？

有，但要分清楚“值得做”和“不值得继续”。

## 不建议继续做的方向

我不建议再做这些：

| 方向                              | 为什么不建议                     |
| ------------------------------- | -------------------------- |
| 继续调 Lite 权重                     | 容易变成 benchmark tuning，收益有限 |
| 继续加 hand-crafted grounding rule | 过拟合风险高                     |
| 继续 top1/top2/threshold          | top1 已经明显变差                |
| 继续 DLM instability              | ablation 显示无贡献             |
| 继续 AR verifier prompt tuning    | VR-AR 完全不提升，只增加延迟          |
| 继续 K-state search               | 多次实验完全同胜负                  |

这些方向已经被实验充分探索过了。继续做边际收益很低。

---

# 6. 如果要更 solid，我建议只考虑三个方向

## 方向 A：Candidate Oracle Analysis，然后做 Candidate-Set-Aware VR

这是最值得做的 **tricky but solid** 方向，而且不需要训练。

你现在 VR 的问题是：不知道失败来自哪里。

对每个 failed case 计算：

```text
candidate oracle success = 候选集合中是否存在任意正确 candidate
```

如果结果是：

| 情况                              | 说明                       | 下一步                               |
| ------------------------------- | ------------------------ | --------------------------------- |
| candidate oracle 高，VR success 低 | reranker 弱               | 改 verifier/rerank                 |
| candidate oracle 低              | 候选生成弱                    | 改 mask set / candidate generation |
| LLaDA oracle 低，Dream oracle 高   | DLM candidate quality 差异 | 解释模型差异                            |
| oracle 接近 gold validator upper  | VR 有潜力                   | 可作为主方法增强                          |

这会给你一个非常 solid 的方法分析。它不是新 benchmark，而是对现有 VR 机制做“上界分解”。

如果 oracle 显示候选集中经常有正确答案，那就做：

> **Candidate-set-aware reranking**

比如改 rerank score、加入 stronger reverse consistency、execution proxy、canonical value normalization。
如果 oracle 显示候选集中没有正确答案，那就不要调 verifier，应该改 mask set 或 refill prompt。

这个方向最科学。

---

## 方向 B：Call-list FieldDiff，支持 parallel / multi-intent

这也是很 solid 的方向，而且符合你们失败分析。

你们很多失败来自：

* parallel / multi-intent 被压成 single-call；
* 输出 multi-call JSON 但当前 single-call evaluator 不兼容；
* multi-intent 场景 function relocalization 误切。

现在 FieldDiff 的 field state 是：

```text
name
arguments.x
arguments.y
```

应该扩展成：

```text
calls[0].name
calls[0].arguments.x
calls[1].name
calls[1].arguments.y
```

这能真正处理 BFCL parallel / parallel_multiple、NexusRaven parallel / nested。

这个不是小 trick，而是方法抽象升级：

> **from single-call field denoising to call-list field denoising**

这可能比继续 localizer 更有价值。BFCL 本身就包含 serial/parallel function calls 和 AST evaluation。([OpenReview][6]) NexusRaven 也支持 single、parallel、nested function calls。([GitHub][2])

如果你能把 call-list FieldDiff 跑起来，paper 的泛化和方法完整性会明显变强。

# 7. 我最推荐的下一步

如果你只想做一个最有性价比的增强，我建议：

# **做 Candidate Oracle Analysis + optional VR rerank fix**

原因：

1. 不需要训练；
2. 不引入过拟合风险；
3. 能解释 VR 为什么 Dream 有用、LLaDA 不稳；
4. 能明确告诉你下一个瓶颈是 candidate generation 还是 reranking；
5. 结果不管好坏都能写进 paper。

具体分析：

```text
For each case:
  generate all VR candidates
  evaluate each candidate with gold only offline
  if any candidate correct: candidate_oracle = 1
```

然后报告：

| Model | Dataset | VR success | candidate oracle | gap |
| ----- | ------- | ---------: | ---------------: | --: |
| LLaDA | BFCL    |     14/121 |                ? |   ? |
| Dream | BFCL    |     61/144 |                ? |   ? |
| LLaDA | Nexus   |       7/73 |                ? |   ? |
| Dream | Nexus   |      22/93 |                ? |   ? |

解释：

* 如果 Dream oracle 远高于 VR，说明 reranker 还有空间；
* 如果 LLaDA oracle 也低，说明 LLaDA candidate generation 不行；
* 如果 Nexus oracle 也有空间，说明 VR 泛化可提升。

这个会让 paper 的 no-gold 分析非常 solid。

---

# 8. 最终判断

现在的所有实验 **够写 paper**，但要按正确形态写：

> **主线：FieldDiff-validator demonstrates that localized schema-field denoising is effective for repairing failed DLM tool calls.**
> **分析线：Lite / Learned / VR / VR-AR systematically explore no-gold repair and reveal that autonomous field localization, candidate generation, and verifier ranking remain open bottlenecks.**

如果想继续增强，别再调局部 heuristic。最靠谱的增强方向是：

1. **Candidate oracle analysis + reranker/candidate generation 分解**；
2. **Call-list FieldDiff 支持 parallel / multi-intent**；
3. **跨工具/跨数据集的 correction-aware SFT**，但这是更重路线。

我的建议是：
**当前 paper 可以写；如果还要补一个 solid 的方法分析，就做 candidate oracle。**
这比继续加 tricky reranker 更有价值。

[1]: https://openreview.net/forum?id=KaYMGsnZ4R&utm_source=chatgpt.com "DINGO: Constrained Inference for Diffusion LLMs"
[2]: https://github.com/nexusflowai/NexusRaven-V2?utm_source=chatgpt.com "nexusflowai/NexusRaven-V2"
[3]: https://proceedings.mlr.press/v267/patil25a.html?utm_source=chatgpt.com "The Berkeley Function Calling Leaderboard (BFCL)"
[4]: https://arxiv.org/abs/2601.12979?utm_source=chatgpt.com "The Bitter Lesson of Diffusion Language Models for Agentic Workflows: A Comprehensive Reality Check"
[5]: https://openreview.net/forum?id=Sx038qxjek&utm_source=chatgpt.com "CRITIC: Large Language Models Can Self-Correct with..."
[6]: https://openreview.net/forum?id=2GmDdhBdDk&utm_source=chatgpt.com "The Berkeley Function Calling Leaderboard (BFCL): From ..."
