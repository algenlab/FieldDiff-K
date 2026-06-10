我查完后的判断：**可以开始，但必须改窄 claim。**

**“DLM local remasking”这个大方向已经有人做过，而且 2025–2026 很密集；不能再把“局部 remask 错 token / 错 span”本身当创新点。** 但我没有找到一个已经完整覆盖你这个版本的工作：**面向 tool calling / BFCL，把 parser、schema、AST、execution feedback 映射成错误 span，然后用 DLM 做局部 remasking 修复，并系统比较 full regeneration、CRITIC-style retry、DINGO/CFG、JSON editor、random remask、confidence remask 的 repair 效果。**

所以我的建议是：**值得做，但题目必须从“local remasking for DLM”改成“execution-/schema-guided local remasking for DLM tool-call repair”。** 这个差异很关键。

---

# 1. 先说最重要的：local remasking 已经不是空白

LLaDA 本身就已经把 remasking 作为采样机制的一部分：它在每个中间采样步骤同时预测所有 masked tokens，然后根据 remasking 策略重新 mask 一部分预测 token；论文明确说支持 flexible remask strategies，并采用 low-confidence remasking。也就是说，**“低置信 token 重新 mask 再采样”是 LLaDA 级别的基础机制，不是新 idea。** ([arXiv][1])

更进一步，**ReMDM** 直接把“已经解码的 token 还能重新 mask 并修正”作为核心贡献。它的出发点就是：现代 masked discrete diffusion 一旦生成 token 后通常不能更新，即使该 token 引入错误；ReMDM 通过 remasking sampler 让预训练 masked diffusion model 获得 iterative refinement 和 inference-time scaling 能力。([arXiv][2])

**RemeDi** 更危险，因为它几乎就是“让 DLM 学会自己发现错误 token 并 remask”。它引入 self-reflective remasking，联合预测 token distribution 和 per-token confidence score，让低质量 token 被 remask 后再采样；还用了 Remask SFT 和 Remask RL。这个工作已经把“DLM 自我修错 / 自我 remask”做成模型训练方案。([arXiv][3])

**CORE** 也很接近 inference-time remasking。它不是只看静态 confidence，而是通过 targeted masked-context perturbations 检测 context-brittle tokens，然后训练无关地 remask 这些不稳定 token；在 LLaDA-8B-Base 上提升 reasoning/code benchmark，MBPP 最高提升 9.2 个百分点。([arXiv][4])

还有 **R3** 和 **Prism** 这类 test-time / process-guided remasking。R3 用 PRM review 中间 block，低 PRM 分数的 block remask 更多 token，再 refine；Prism 里也有 local branching via partial remasking，选择低置信 token 重新 mask 以探索多样轨迹。([arXiv][5])

另外，**ME-DLM / Edit-Based Refinement** 虽然不是纯 remasking，但它把 DLM 生成后的完整 response 通过 replacement / deletion / insertion 做最小局部编辑修正。它说明“DLM 生成后局部编辑 / 局部 refinement”也已经开始有人做。([arXiv][6])

所以结论很明确：

> **不能写：We propose local remasking for DLMs.**
> 这个已经被 LLaDA / ReMDM / RemeDi / CORE / R3 / Prism / ME-DLM 覆盖得很厉害。

---

# 2. 但你的 tool-call repair 版本还没有被完全做掉

我重点查了三个方向：**DLM + tool calling**、**DLM + constrained decoding / JSON**、**DLM + execution-guided local repair**。

## 2.1 DLM tool calling 已经有人评测，但没有做 diffusion-native local repair

最重要的相邻工作是 **The Bitter Lesson of Diffusion Language Models for Agentic Workflows / DiffuAgent**。它系统评估了 LLaDA、Dream 等 dLLM 在 AgentBoard 和 BFCL 上的 agent 能力，结论非常负面：当前 dLLM 不能可靠作为 agent backbone；在 tool-calling setting 里，dLLM 难以保持 strict JSON schemas 下的 symbolic precision，还会 hallucinate API parameters。([arXiv][7])

它的表格里，Qwen-8B 在 tool-calling overall 上是 57.8，而 LLaDA-8B 是 19.4，Dream-7B 是 13.6；多轮 tool calling 里几个 dLLM 基本为 0。论文还把失败分成 JSON schema error、parameter/value error、wrong function，指出 dLLM 在 strict structural constraints 上明显吃亏。

但 DiffuAgent 做的是 **evaluation framework + modular agent analysis**，不是你说的“DLM 局部 remask 错误 tool-call span”。它有一个 post-hoc tool-call editor，但这个 editor 是把 malformed outputs 后处理成 schema-compliant formats，而且明确“不改变 selected function or parameters”。也就是说，它主要修格式，不修 semantic tool-call correctness。

## 2.2 DLLM-Searcher 做了 DLM agent/tool-call，但不是失败后局部修复

**DLLM-Searcher** 也是很近的相邻工作。它发现 dLLM 在 multi-step reasoning 和 strict tool-call format following 上弱，于是做 Agentic SFT / VRPO，并提出 P-ReAct：预填 `<tool_call>` 和 `</tool_call>` 边界 token，再对边界内位置加 confidence bias，让工具调用区域优先解码。([arXiv][8])

P-ReAct 的重点是 **控制生成顺序和 tool-call 优先解码**，不是“生成失败后根据 validator/execution feedback 局部 remask 修复”。它还需要训练，实验也集中在 search agent，不是 BFCL function-call repair。([arXiv][8])

这说明：**DLM + agent/tool-call 方向已经有人开始做，但 repair setting 还没有被标准化。**

## 2.3 DINGO / CFG constrained decoding 已经覆盖“合法 JSON”，但没有覆盖 semantic repair

**DINGO** 是你必须避开的坑。它做 diffusion LLM constrained inference，可以严格满足 regex / fixed-schema JSON 这类 formal constraints，并在 symbolic math 和 JSON generation benchmark 上相对 unconstrained inference 最高提升 68 个百分点。([arXiv][9])

还有一个很直接的自动研究系统报告：**Syntax Constraints Are Not Enough: Semantic Errors Dominate Diffusion LM Tool-Calling Failures**。这个报告不是传统同行评审论文，而且页面明确标注由 automated research system 生成，但内容高度相关。它在 LLaDA-8B + BFCL-v3 上比较 unconstrained、best-of-2、CFG-constrained decoding，发现 CFG 把 parse failures 从 6.76% 降到 2.67%，AST parse rate 提到 96.67%，但 overall success 只从 36.19% 到 36.76%，提升 0.57 个百分点；错误分类显示 wrong function / wrong arguments 这类 semantic errors 约占 60%。([Analemma AI][10])

这个结果反而支持你的方向：**只做语法约束不够，必须修 function selection 和 arguments。**

但它也提醒你：**不能把论文写成“我们让 DLM 生成合法 JSON”。** 这条已经被 DINGO/CFG 打穿了，而且对 BFCL 成功率帮助有限。

## 2.4 最接近你的是 CDC：execution / constraint-aware local remasking for code

真正最接近你 idea 的是 **Constrained Code Generation with Discrete Diffusion / CDC**。这篇 2026 年工作把 discrete diffusion code model 的中间 denoising state 当作可干预的 full program state，在 reverse denoising 里加入 constraint-aware local denoising operators。它会根据 program analysis、functionality/security constraints 定位相关区域，然后局部调整 denoising trajectory。([arXiv][11])

CDC 的 GradGuide 使用 execution-label surrogate 做 localization 和 correction，高风险 spans 会在下一次 reverse transition 前被 remask；MDFI 会在 denoising checkpoint 调用 static-analysis evaluator，构造 partial code property graph、选 AST semantic neighborhoods，然后注入 remediation feedback。([arXiv][11])

它还和 AR re-prompt 做了 locality/efficiency 比较：AR re-prompt 近似重写整个程序，而 CDC 只统计被 remask 或插入的局部区域；实验里 GradGuide/MDFI 的编辑 span 和 token cost 明显更低。([arXiv][11])

这篇是最大的 novelty 风险。它已经证明了：

> discrete diffusion 的优势之一是可以在中间状态做 constraint-guided local repair，而不是整段重新生成。

但它做的是 **code generation / program synthesis / security constraints**，不是 **tool-call JSON/API function calling / BFCL / parser-schema-execution feedback / function selection + argument repair**。所以你的安全空间不是“execution-guided local remasking”这个大概念，而是：

> **tool-call object repair as a structured API invocation problem, not program body repair.**

---

# 3. 现在这个 idea 的真实 novelty map

我会这样画边界：

| 方向                                                                        |         已有人做了吗 | 对你有什么影响                                               |
| ------------------------------------------------------------------------- | -------------: | ----------------------------------------------------- |
| DLM low-confidence remasking                                              |             已做 | 不能当贡献                                                 |
| DLM inference-time remasking                                              |             已做 | ReMDM/CORE/R3/Prism 会成为强 related work                 |
| DLM self-reflective remasking training                                    |             已做 | 不要主打“让 DLM 学会 remask 错 token”                         |
| DLM edit/refinement after generation                                      |             已做 | ME-DLM 是相邻 work                                       |
| DLM constrained JSON / regex decoding                                     |             已做 | DINGO/CFG 是必须比较的 baseline                             |
| DLM tool-calling failure analysis                                         |          已做一部分 | DiffuAgent 和 FARS/Analemma 报告都已经指出 DLM tool calling 差 |
| DLM search agent tool-call order control                                  |             已做 | DLLM-Searcher/P-ReAct 是相关但不是 repair                   |
| DLM execution-guided local repair for code                                |             已做 | CDC 是最危险相邻 work                                       |
| **DLM schema/execution-guided local remasking for BFCL tool-call repair** | **我没找到完整同型工作** | **可以做，但 claim 要精准**                                   |

所以：**有价值，但不是蓝海级大空白，而是“相邻工作很多、但具体 intersection 还没被系统做”的可快速推进题。**

---

# 4. 我建议你把论文 claim 改成这样

不要叫：

> Local Remasking for Diffusion Language Models

这个太宽，容易被 ReMDM/RemeDi/CORE/R3/CDC 打掉。

建议叫：

> **ToolRemask: Execution- and Schema-Guided Local Remasking for Diffusion Language Model Tool Calling**

或者更稳：

> **Can Diffusion Language Models Repair Tool Calls? A Study of Execution-Guided Local Remasking**

核心 claim：

> DLM 的 tool-call 失败不只是 syntax error；很多是 wrong function / wrong argument / wrong value。我们提出一个 training-free repair framework，把 parser、schema、AST、execution feedback 映射到可编辑 span，只 remask 错误字段，冻结已正确字段，从而降低 full regeneration 的 destructive edits。

这比“DLM local remasking”更难被已有工作覆盖。

---

# 5. 这个 idea 为什么仍然值得做

## 理由 1：问题是真实的

DiffuAgent 已经证明当前 dLLM 在 BFCL/tool-calling agent 中明显落后 AR LLM，尤其在 strict JSON schemas、API parameter hallucination、parameter/value errors 上失败。([arXiv][7])

## 理由 2：BFCL 是现成、认可度高、可复现的评测

BFCL V4 官方说它评估 LLM 准确调用 functions/tools 的能力，包含 real-world data，并持续更新；页面也给出 code/data、可复现实验 commit 和 `bfcl-eval` 安装版本。([Gorilla][12])

BFCL V4 已经扩展到 agentic evaluation，包括 web search、memory、format sensitivity；BFCL 历代还包括 AST-based 和 state-transition based verification。这给你做 repair benchmark、AST repair、multi-turn repair 都有现成基础。([Gorilla][13])

## 理由 3：现有 constrained decoding 只解决 syntax，不解决 semantic

DINGO 能强制满足 regex/fixed-schema JSON，但它本质是 formal constraint decoding。DLM tool calling 里更难的是 function selection 和 argument correctness。Analemma/FARS 那个报告虽然不是传统论文，但它的实验证据非常贴合你的论点：CFG 提高 parse rate，却几乎不提高 BFCL success，因为 semantic errors 占主导。([arXiv][9])

## 理由 4：DLM 的局部修复机制确实比 AR full regeneration 更自然

AR 模型常见 self-correction 框架，比如 CRITIC，是“生成初稿 → 调工具检查 → 根据反馈修订”。CRITIC 证明外部工具反馈能帮助 LLM 修正输出。([OpenReview][14])

但 AR 的修订通常是整段 regenerate。DLM 可以更自然地做：

```text
正确字段冻结 + 错误字段 remask + schema/execution feedback 条件化 infill
```

这正是你的方法空间。CDC 在代码上已经证明了这个思路有工程价值；你要把它转成 **tool-call object / API invocation** 场景。([arXiv][11])

---

# 6. 最小可发版本应该长这样

## 论文贡献

我建议设计成三部分，而不是单纯方法 paper。

### Contribution 1：DLM tool-call repair benchmark

从 BFCL 中收集 LLaDA/Dream 失败输出，构造 **DLM-ToolRepairBench**。

每个样本包含：

```json
{
  "user_query": "...",
  "tool_schema": "...",
  "dlm_initial_output": "...",
  "validator_report": {
    "parse_error": "...",
    "schema_error": "...",
    "wrong_function": "...",
    "wrong_argument": "...",
    "execution_error": "..."
  },
  "gold_tool_call": "...",
  "repair_target": "..."
}
```

注意：不是重新造一个完整 benchmark，而是做 **repair setting**。主 benchmark 仍然是 BFCL，你的 subset 是为了分析 repair。

### Contribution 2：training-free ToolRemask

流程：

```text
1. DLM 生成初始 tool call y0
2. parser / schema validator / AST evaluator / execution environment 给出 report
3. report -> span localizer
4. freeze correct spans
5. remask wrong spans
6. DLM infill / denoise masked positions
7. repeat K rounds or stop if valid
```

核心不是“retry”，而是 **span-localized repair**。

### Contribution 3：destructive edit / locality analysis

这个指标很关键。你要证明 full regeneration 的问题是：

> 修了一个错字段，但把原来对的 function name / argument / value 又改坏了。

定义：

```text
destructive_edit_rate =
# originally-correct fields changed to incorrect after repair
/ # originally-correct fields
```

再加：

```text
edit_locality = changed_tokens / total_output_tokens
field_preservation = preserved_correct_fields / originally_correct_fields
repair_success = failed_initial_outputs repaired_to_correct / failed_initial_outputs
```

这个会让论文比普通 benchmark 更有方法味。

---

# 7. 方法细节：span localizer 应该怎么做

你的 span selection 不能只靠 confidence，因为 CORE/RemeDi 已经做过 confidence/remasking。你要靠 **tool-call validator feedback**。

| 错误类型                           | 反馈来源                                  | remask 策略                                      |
| ------------------------------ | ------------------------------------- | ---------------------------------------------- |
| JSON / Python-call parse error | parser                                | remask 最小结构区域；或者先用 DINGO/CFG 保底                |
| schema key 不存在                 | schema validator                      | remask invalid key + attached value            |
| value type 错误                  | schema validator                      | freeze key，remask value                        |
| missing required arg           | schema validator                      | 插入 `[MASK]` slots，补 key/value                  |
| wrong function                 | BFCL AST / function catalog           | remask function name + incompatible args       |
| wrong argument value           | AST / execution / gold-free validator | remask value span，不动 function/key              |
| execution exception            | runtime feedback                      | remask exception trace 指向的 value               |
| irrelevance error              | hallucination evaluator               | remask whole call into no-call / abstain token |

其中，**wrong argument value** 是最关键也最难的部分。因为它不是语法问题，而是 grounding 问题。你可以加一个简单但有效的机制：

```text
candidate span score =
α * validator_error_alignment
+ β * denoising_trace_instability
+ γ * token_entropy
+ δ * schema_slot_importance
```

其中 denoising_trace_instability 可以是某个 token 在采样过程中 flip 的次数、late-stage entropy、或者最后 N 步置信度下降。

---

# 8. Baselines 必须这样设，不然容易被审稿人打

至少要有这些：

| Baseline                     | 为什么必须有                             |
| ---------------------------- | ---------------------------------- |
| Vanilla DLM                  | 原始 LLaDA/Dream                     |
| Full regeneration            | 证明 local repair 比整段重写好             |
| CRITIC-style retry           | 外部反馈 + 全量重试，AR self-correction 风格  |
| Random remask                | 排除“只要 remask 就有效”                  |
| Confidence-only remask       | 对标 LLaDA/CORE/RemeDi 思路            |
| DINGO / CFG / LAVE           | 对标 structured output / JSON syntax |
| DiffuAgent-style JSON editor | 对标 post-hoc schema editor          |
| Oracle span remask           | 上界：如果错误 span 定位完美，能修多少             |

如果算力有限，第一版至少做：

1. Vanilla DLM
2. Full regeneration with error message
3. JSON/CFG constrained repair
4. Random remask
5. Confidence remask
6. ToolRemask-parser/schema
7. ToolRemask-parser/schema/execution

---

# 9. 预期结果要达到什么才有论文价值

我建议你设定 stop/go gate。

## 值得继续的结果

只要满足下面任意两条，就能写：

| 指标                       | 可接受信号                               |
| ------------------------ | ----------------------------------- |
| repair success rate      | 比 full regeneration 高 5–10 个百分点     |
| destructive edit rate    | 比 full regeneration 低 30% 以上        |
| schema validity          | 接近 DINGO/CFG，但 semantic accuracy 更高 |
| wrong-argument repair    | 有明显提升                               |
| field preservation       | 明显优于 full regeneration              |
| edit locality            | changed tokens 明显更少                 |
| latency / forward passes | 不一定赢 AR，但要赢多轮 full regeneration     |

最理想故事：

> ToolRemask does not merely improve syntactic validity; it improves executable tool-call accuracy by preserving correct fields and selectively repairing semantically erroneous spans.

## 应该停止或 pivot 的结果

如果你发现：

1. LLaDA/Dream 的初始 tool call 基本全错，几乎没有“局部正确字段”；
2. 局部 remask 后模型经常无法保持冻结字段一致；
3. DINGO/CFG 已经吃掉几乎所有提升；
4. semantic argument 修复没有任何提升；

那就别硬做方法 paper，pivot 成：

> **A Failure Taxonomy and Repair Benchmark for Diffusion-LM Tool Calling**

但这个方向已经有 DiffuAgent 和 Analemma/FARS 的雏形，所以你必须扩展到 **BFCL V4 + 多模型 + repair setting + destructive edit metrics**，否则太薄。([arXiv][7])

---

# 10. 快速启动路线

我会这样做，目标是 2–3 周内判断有没有成果。

## 第 1 阶段：3 天内跑出 failure pool

模型：

* LLaDA-8B-Instruct
* Dream-7B
* 有余力再加 DVar/FdLLM 或 RemeDi/CORE 作为 remasking-heavy baseline

数据：

* BFCL v3 Non-Live subset
* BFCL v4 format sensitivity subset
* 可选 multi-turn subset

先跑 200–500 个样本，不要一开始全量。

产出：

```text
initial_accuracy
parse_validity
schema_validity
wrong_function_rate
wrong_argument_rate
partial_correct_field_rate
```

最关键是 **partial_correct_field_rate**。如果失败样本里很多字段是局部正确的，ToolRemask 才有用。

## 第 2 阶段：4–5 天实现 ToolRemask-v0

先别搞复杂模型。用规则 localizer：

```text
parse/schema report -> field span
AST mismatch -> function/arg span
execution error -> value span
```

然后只做 1 轮 repair。先不要 RL，不要 SFT，不要复杂 verifier。

## 第 3 阶段：3–5 天补 baseline

最小 baseline：

* full regeneration with feedback
* random remask same length
* low-confidence remask same length
* DINGO/CFG 或简单 grammar/jsonrepair baseline
* oracle span upper bound

## 第 4 阶段：决定投稿形态

如果 ToolRemask 效果强：方法 paper。

如果效果中等：benchmark + analysis + simple method。

如果效果一般但分析清楚：workshop / Findings 风格 paper。

---

# 11. 论文里必须主动承认的 related work

你不能假装没人做 remasking。Related work 里要主动分层：

## 第一层：generic remasking

LLaDA low-confidence remasking、ReMDM、RemeDi、CORE、R3、Prism。

你的区别：

> They revise generic text/code/reasoning trajectories using confidence, context perturbation, PRM, or generic refinement. We target structured tool-call repair using explicit parser/schema/execution feedback.

## 第二层：structured/constrained DLM decoding

DINGO、CFG/LAVE。

你的区别：

> They enforce formal syntax. Tool calling requires semantic correctness: selecting the right function and grounded arguments.

## 第三层：DLM agents

DiffuAgent、DLLM-Searcher。

你的区别：

> They evaluate or train dLLMs for agentic/tool-use workflows. We focus on post-generation/local repair of failed tool-call objects under validator feedback.

## 第四层：constraint-guided code diffusion

CDC。

你的区别：

> CDC repairs program bodies using program-analysis and execution/security constraints. We repair API invocation objects under BFCL-style schema/AST/state-transition/execution constraints, where units are function names, argument keys, argument values, abstention, and multi-turn tool state.

这四层写清楚，审稿人会觉得你知道边界。

---

# 12. 最终判断

我会给这个 idea：

| 维度      |     评分 | 判断                                                       |
| ------- | -----: | -------------------------------------------------------- |
| 快速出结果   |   8/10 | 不需要预训练，主要是 inference + benchmark                         |
| Novelty | 6.5/10 | generic remasking 已卷，但 tool-call repair intersection 还可以 |
| 风险      |   5/10 | CDC、RemeDi、CORE、DINGO 是强相邻工作                             |
| 论文潜力    |   7/10 | workshop/Findings 很现实；主会需要强实验                            |
| 工程成本    |   4/10 | BFCL + LLaDA/Dream + validator 即可起步                      |
| 继续价值    |   7/10 | 值得做，但必须精准定位                                              |

我的结论：

**可以开始。**
但不要做“DLM local remasking”这个泛题；直接做：

> **ToolRemask: Execution- and Schema-Guided Local Remasking for Diffusion-LM Tool-Call Repair**

最小目标不是证明 DLM 比 AR 强，而是证明：

1. DLM tool-call failures 不是纯 syntax 问题；
2. DLM 的 masked denoising 机制可以做比 full regeneration 更局部、更少破坏的 repair；
3. 在 BFCL repair setting 下，ToolRemask 能提升 executable accuracy / repair success，并降低 destructive edits；
4. DINGO/CFG 解决 syntax，ToolRemask 解决 semantic repair，两者互补。

这个 positioning 是目前最稳的。

[1]: https://arxiv.org/html/2502.09992 "Large Language Diffusion Models"
[2]: https://arxiv.org/abs/2503.00307 "[2503.00307] Remasking Discrete Diffusion Models with Inference-Time Scaling"
[3]: https://arxiv.org/html/2509.23653v1 "Don’t Settle Too Early: Self-Reflective Remasking for Diffusion Language Models"
[4]: https://arxiv.org/abs/2602.04096 "[2602.04096] CORE: Context-Robust Remasking for Diffusion Language Models"
[5]: https://arxiv.org/abs/2507.08018 "[2507.08018] Review, Remask, Refine (R3): Process-Guided Block Diffusion for Text Generation"
[6]: https://arxiv.org/html/2605.09603v1 "Edit-Based Refinement for Parallel Masked Diffusion Language Models"
[7]: https://arxiv.org/html/2601.12979v1 "The Bitter Lesson of Diffusion Language Models for Agentic Workflows: A Comprehensive Reality Check"
[8]: https://arxiv.org/pdf/2602.07035 "DLLM-Searcher: Adapting Diffusion Large Language Model for Search Agents"
[9]: https://arxiv.org/abs/2505.23061 "[2505.23061] DINGO: Constrained Inference for Diffusion LLMs"
[10]: https://analemma.ai/papers/1fe9fdc1-ec5a-499c-9df7-8ccd54ee4314/ "Syntax Constraints Are Not Enough: Semantic Errors Dominate Diffusion LM Tool-Calling Failures | Analemma Research"
[11]: https://arxiv.org/html/2605.16829v1 "Constrained Code Generation with Discrete Diffusion"
[12]: https://gorilla.cs.berkeley.edu/leaderboard.html "
        Berkeley Function Calling Leaderboard (BFCL) V4
    "
[13]: https://gorilla.cs.berkeley.edu/blogs/15_bfcl_v4_web_search.html "BFCL V4 • Web Search"
[14]: https://openreview.net/forum?id=Sx038qxjek "CRITIC: Large Language Models Can Self-Correct with Tool-Interactive Critiquing | OpenReview"
