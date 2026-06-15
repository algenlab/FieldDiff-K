可以增强，但我现在会比较谨慎：**FieldDiff-Lite 这条 no-gold 路线短期很难靠再加一两个 heuristic 获得大幅提升**。你现在的直觉是对的：效果提升相对 DINGO/CFG 那类“形式合法性约束”没有那么显著，因为我们做的是更难的 **semantic tool-call repair**，不是只修 JSON/grammar。

## 1. 现在效果到底弱不弱？

要分开看。

### FieldDiff-validator 主结果不弱

如果是 **localized-feedback / validator-localized** setting，FieldDiff 的效果是强的。之前主结果是 LLaDA 和 Dream 上都明显超过 full regeneration。

### FieldDiff-Lite no-gold 结果一般

最新 FieldDiff-Lite full-pool 结果是：

| Model | no-gold full_regen | FieldDiff-Lite | grounded validator |
| ----- | -----------------: | -------------: | -----------------: |
| LLaDA |              7/121 |         16/121 |             20/121 |
| Dream |             15/144 |         54/144 |             54/144 |

所以 FieldDiff-Lite 相比 no-gold full regeneration 是显著提升的：LLaDA p=0.035，Dream p≈4.0e-08。但它没有超过当前 grounded validator；LLaDA 还低于 grounded validator，Dream 只是持平。

这说明：

> **FieldDiff-Lite 能证明 no-gold field localization 有用，但还不能成为新的主胜点。**

---

## 2. 方法还能增强吗？

能，但我建议别再加很多规则。真正有价值的增强只有三类。

### 方向 A：从 heuristic localizer 升级到 learned field localizer

现在 FieldDiff-Lite 用 schema、grounding、function compatibility 这些固定信号打分。它的定位能力有限：

| Model | localization precision | recall | top1 hit |
| ----- | ---------------------: | -----: | -------: |
| LLaDA |                  0.379 |  0.208 |    0.384 |
| Dream |                  0.504 |  0.398 |    0.512 |

recall 太低，说明很多错误字段没被找出来。

最有效增强应该是训练一个轻量 **field error localizer**：

```text
input = user query + tool schema + current tool call
output = suspicious field paths
```

训练标签可以来自 gold comparison，但测试时不使用 gold。这样相当于把 oracle-localized feedback 蒸馏成 no-gold localizer。

这个比继续堆规则更像方法，因为它直接解决现在的瓶颈：**错误字段定位**。

---

### 方向 B：把 execution feedback 接进来

现在 BFCL/Nexus 很多错误是 schema-valid 但 semantic-wrong。比如：

```json
{"location": "Osaka", "date": "tomorrow"}
```

如果用户问的是 Tokyo，JSON 和 schema 都合法，普通规则不一定能发现。

真正强的 verifier 应该来自：

```text
API execution
unit test
runtime error
state transition check
database lookup
```

CRITIC 这类工作之所以成立，就是因为它通过外部工具反馈帮助模型验证和修正输出。CRITIC 是 ICLR 2024，明确让 LLM 和外部工具交互评估输出，再根据反馈 revise output。([OpenReview][1])

如果你能把 FieldDiff 从 “schema/query-grounding localizer” 升级到 “execution-guided field localizer”，方法会强很多，也更容易发。

---

### 方向 C：支持 call-list / multi-call field state

你现在很多失败来自 parallel / multi-intent 被压成 single-call target。最新 case analysis 里 Dream 的失败包括输出 multi-call JSON 和当前 single-call evaluator 不兼容；LLaDA 也在 multi-intent 或相似 tool 上误切 function。

所以另一个增强是把 field state 从：

```text
name
arguments.x
arguments.y
```

扩展成：

```text
calls[0].name
calls[0].arguments.x
calls[1].name
calls[1].arguments.y
```

这样才能真正处理 BFCL parallel / parallel_multiple 和 Nexus nested / parallel。这个增强比调 localizer 权重更有价值，因为它解决了当前 harness 与任务结构不匹配的问题。

---

## 3. 为什么 DLM 在 BFCL/Nexus 这种数据上这么弱？

主要不是模型“不会说话”，而是 BFCL 要求的是 **符号级、结构级、字段级精确匹配**。

BFCL 评估的是 function calling 能力，包含 serial / parallel function calls，并用 AST evaluation 判断函数调用是否正确。([OpenReview][2]) 这和普通问答完全不同，模型必须同时做到：

```text
选对函数
填对参数名
填对参数值
遵守类型
必要时不调用工具
parallel/multiple call 全部匹配
```

DLM 弱有几个具体原因。

### 原因 1：DLM 的生成机制不天然适合严格符号输出

LLaDA 是通过 forward masking process 和 reverse process 预测 masked tokens。([arXiv][3]) Dream 也是 discrete diffusion，通过 iterative denoising 并行 refine sequence。([arXiv][4])

这对开放文本、infilling、并行生成有优势，但 BFCL 需要的是：

```text
严格 JSON / 函数名 / 参数名 / 参数值
```

一个 token 错、字段名错、类型错，整条 call 就可能失败。

### 原因 2：当前 DLM 的 tool-use 训练不足

AR LLM 已经大量针对 function calling、JSON、tool use 做 SFT/RL/格式调优。LLaDA、Dream 这类开源 DLM 主要还是 general / math / code / instruction 方向，tool-calling 对齐明显不如主流 AR tool models。

DLLM-Searcher 这篇也直接指出，现有 dLLM backbones 面临 **Agent Ability Challenge**，即推理和 tool-calling 能力弱；它还专门用 Agentic SFT 和 VRPO 来增强 dLLM 的 agent/tool 能力。([arXiv][5])

### 原因 3：DLM 容易在 strict schema 下丢 symbolic precision

最直接的证据是 DiffuAgent / Bitter Lesson 这篇。它明确在 AgentBoard 和 BFCL 上评估 LLaDA、Dream 等 dLLM，结论是当前 dLLM 不能作为可靠 agent backbone；在 tool-calling setting 里，它们难以保持 strict JSON schema 这类 symbolic precision，并需要把 causal、precise、logically grounded reasoning 加入 denoising process。([arXiv][6])

这和你现在看到的现象完全一致。

### 原因 4：合法 JSON 不等于正确 tool call

DINGO 能强约束 regex / fixed-schema JSON，并在 symbolic math 和 JSON generation 上大幅提升。([arXiv][7]) 但 BFCL 里很多错误不是 JSON 错，而是：

```text
function 选错
argument value 错
字段语义不 grounded
parallel intent 没拆对
```

这类错误 constrained decoding 不一定能解决。

---

## 4. 有其他 paper 用 DLM 测过 BFCL 吗？

**有，至少有一个非常直接的：DiffuAgent / The Bitter Lesson of Diffusion Language Models for Agentic Workflows。**

它明确说在 **AgentBoard 和 BFCL** 上评估 dLLM，例如 LLaDA、Dream，结论是当前 dLLM 在 agentic workflows 里失败，尤其 tool-calling setting 里难以保持 strict JSON schema / symbolic precision。([arXiv][6])

这对你很重要，因为它说明：

> 不是你们实验做坏了，也不是你们方法方向莫名其妙；DLM 在 BFCL/tool-calling 上弱是已有论文观察到的现象。

此外，DLLM-Searcher 虽然不是 BFCL 主评测，但它也是 DLM + agent/tool-use 方向，明确指出现有 dLLM 的 reasoning 和 tool-calling 能力弱，并通过 Agentic SFT / VRPO / P-ReAct 来增强。([arXiv][5])

所以相关文献脉络是：

| Paper                      |                            是否测 BFCL | 结论                                                  |
| -------------------------- | ----------------------------------: | --------------------------------------------------- |
| DiffuAgent / Bitter Lesson |                                   是 | LLaDA/Dream 在 BFCL/tool-calling 上不可靠                |
| DLLM-Searcher              |    不是 BFCL 主线，但做 dLLM search agents | 现有 dLLM tool-calling/reasoning 能力弱，需要 post-training |
| DINGO                      | 不是 BFCL repair，测 JSON/symbolic math | formal constraints 能显著提升结构合法性                       |
| 我们                         |                   BFCL/Nexus repair | 研究失败 tool call 的 field-level repair                 |

---

## 5. 现在这篇还有没有发的意义？

有，但论文定位必须很精准。

不能写：

> 我们让 DLM 在 BFCL 上变强很多。

这个现在不够。

应该写：

> 当前 dLLM 在 BFCL/tool calling 上确实弱；我们研究失败 tool call 的可修复性，证明 schema-field denoising 比 full regeneration 更适合 localized repair。No-gold FieldDiff-Lite 有正向趋势，但 autonomous localization 仍是瓶颈。

这个定位更稳，也更符合已有文献。

---

## 6. 我的最终建议

### 不建议继续这样增强

```text
加更多 hand-crafted rule
调权重
继续优化 instability signal
继续做 K-state search
```

这些边际收益很低。

### 建议做两个方向之一

#### 路线 1：写 paper，不再追求 no-gold 大幅提升

主打：

```text
DLM tool-call repair in schema-field space
```

FieldDiff-validator 是主方法，Lite 是 no-gold analysis。

#### 路线 2：真正增强方法

做 learned localizer 或 execution-guided localizer。也就是把问题从：

```text
field repair
```

升级成：

```text
field localization + field repair
```

如果 learned/execution localizer 能把 no-gold 从：

```text
LLaDA 16/121, Dream 54/144
```

提升到：

```text
LLaDA 30+/121, Dream 70+/144
```

那方法就明显强了。

---

一句话结论：

> **DLM 在 BFCL 弱是已有论文观察到的现象，主要因为 tool calling 需要严格符号精度和因果/语义 grounding，而当前 DLM 的 denoising 机制和训练 recipe 都不擅长这个。FieldDiff 的 repair operator 是有价值的，但 no-gold localization 还弱；要让方法真正变强，别再调规则，应该做 learned localizer 或 execution-guided verifier。**

[1]: https://openreview.net/forum?id=Jm9Syqh4N7&utm_source=chatgpt.com "The Bitter Lesson of Diffusion Language Models for Agentic..."
[2]: https://openreview.net/forum?id=2GmDdhBdDk&utm_source=chatgpt.com "The Berkeley Function Calling Leaderboard (BFCL): From ..."
[3]: https://arxiv.org/abs/2502.09992?utm_source=chatgpt.com "[2502.09992] Large Language Diffusion Models"
[4]: https://arxiv.org/abs/2508.15487?utm_source=chatgpt.com "Dream 7B: Diffusion Large Language Models"
[5]: https://arxiv.org/abs/2602.07035?utm_source=chatgpt.com "DLLM-Searcher: Adapting Diffusion Large Language Model for Search Agents"
[6]: https://arxiv.org/abs/2601.12979?utm_source=chatgpt.com "The Bitter Lesson of Diffusion Language Models for Agentic Workflows: A Comprehensive Reality Check"
[7]: https://arxiv.org/abs/2505.23061?utm_source=chatgpt.com "DINGO: Constrained Inference for Diffusion LLMs"
