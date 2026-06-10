我建议你直接做这个：

# **ToolRemask: Execution-Guided Local Remasking for Reliable Tool Calling in Diffusion Language Models**

一句话：**把 LLM 里的 tool-feedback / self-correction / retry 思路搬到 DLM，但不是简单重新生成，而是利用 DLM 的 masked denoising 特性，只 remask 出错的工具调用片段，再局部修复。**

这比“再做一个 DLM 加速”或“把 GRPO 搬到 DLM”更适合快速出成果。原因是：DLM 的推理加速、RL reasoning、AR→DLM 转换都已经很卷了；LLaDA2.0 已经把 AR 模型系统转换到 100B dLLM，并做了 SFT/DPO；d1、DiSPO、AGRPO 这类工作已经把 SFT/RL/reasoning 往 DLM 搬了。([arXiv][1]) 但 **DLM tool calling 可靠性**刚被指出是明显短板，而且现成 benchmark、代码、评测器都有，最适合低算力快速切。

---

## 1. 为什么这个 idea 值得做

现在有一个很清晰的缺口：**DLM 在 agent / tool calling 里表现不好，尤其是严格 JSON、API 参数、schema 精度。**

2026 年的 DiffuAgent / Bitter Lesson 论文系统评测了 LLaDA、Dream 等 dLLM 在 AgentBoard 和 BFCL 上的表现，结论很直接：当前 dLLM 还不能作为可靠 agent backbone；在 tool-calling 场景中，它们容易违反 JSON schema、幻觉 API 参数、难以维持符号精度。作者还指出 dLLM 在非因果角色，比如 memory summarization、tool selection 上可以有用，但在“精确、因果、逻辑约束”的 tool execution 里还不行。([arXiv][2])

这正好给你一个可写论文的切口：**既然 DLM 的弱点是 tool-call editing，那我们就专门做一个 diffusion-native tool-call repair 方法。**

BFCL 是最方便的评测平台。它是 ICML 2025 的函数调用 benchmark，覆盖 serial / parallel function calls、多语言、AST evaluation、stateful multi-step agentic setting；官方 leaderboard V4 也在持续更新，并提供 `bfcl-eval` 复现实验。([Proceedings of Machine Learning Research][3]) 这意味着你不需要自己从零搭 benchmark；你可以直接拿 BFCL 做主实验，再补一个小的 DLM-specific repair subset。

---

## 2. 论文主张怎么写

论文标题可以是：

**Can Diffusion Language Models Repair Their Tool Calls? Execution-Guided Local Remasking for dLLM Tool Use**

或者更方法型：

**ToolRemask: Execution-Guided Local Remasking for Reliable Tool Calling in Diffusion Language Models**

核心 thesis：

> Autoregressive LLMs typically self-correct tool calls by regenerating the whole response from left to right. Diffusion Language Models offer a more natural alternative: identify erroneous spans in a structured tool call, remask only those spans, and denoise under parser/schema/execution feedback.

中文就是：**AR 模型修错一般是“整段重写”；DLM 可以“局部打码、局部重填”。这就是 DLM 原生优势。**

这个比“把 self-correction prompt 搬到 DLM 上评测”强很多。单纯 prompt 搬运容易太薄；但你加上 **local remasking、error-aware mask policy、execution-guided feedback、BFCL error taxonomy**，就有方法、有 benchmark、有分析。

---

## 3. 方法设计

### 3.1 基本 pipeline

给定用户 query、工具列表和 schema：

1. 用 DLM 生成初始 tool call。
2. 用 parser / schema validator / BFCL evaluator / execution environment 检查结果。
3. 把错误分类。
4. 根据错误类型选择要 remask 的 span。
5. DLM 只重填 masked span，其他 token 固定。
6. 重复 1–3 轮，或者直到通过验证。

伪代码：

```text
Input: prompt x, tool schema S, max repair rounds K
y0 = DLM.generate(x, S)

for k in 1..K:
    report = validate_and_execute(yk-1, S)

    if report.success:
        return yk-1

    spans = select_spans_to_remask(yk-1, report, denoising_trace)
    yk = DLM.infill(
        prompt = x + S + report.feedback,
        partial_output = mask(yk-1, spans),
        frozen_spans = complement(spans)
    )

return best_valid_or_last(yk)
```

关键不是“让模型再试一次”，而是 **validator 定位错误区域，然后 DLM 做局部 infilling**。

---

## 4. 错误分类和 remask 策略

你可以把 BFCL / tool-calling 失败拆成 6 类，每一类对应一个 mask policy。

| 错误类型                     | 例子                               | ToolRemask 策略                               |
| ------------------------ | -------------------------------- | ------------------------------------------- |
| JSON syntax error        | 少括号、引号错、逗号错                      | remask 局部结构 token；或作为 DINGO/CFG baseline 对比 |
| Schema error             | 参数名不存在、类型错误                      | remask invalid key/value                    |
| Function selection error | 选错函数、函数名 hallucination           | remask function name + 相关参数                 |
| Missing required args    | 缺少 `location` / `date`           | 插入 mask slot，让 DLM 补参数                      |
| Execution error          | API 返回 invalid date / unknown ID | remask exception trace 涉及的 value            |
| Semantic mismatch        | JSON 合法但调用意图错                    | remask function name、关键 argument、低置信 span   |

这里要注意已有 DINGO 做了 DLM constrained decoding，可以严格满足 regex / JSON 这类 formal constraints，并在 JSON generation 等任务上明显提升 unconstrained inference。([arXiv][4]) 所以你的论文不能只说“让 DLM 生成合法 JSON”。这个点已经有人做了。你要把 novelty 放在：

**DINGO / CFG 解决 syntax validity；ToolRemask 解决 execution-aware semantic repair。**

也就是：合法 JSON 不等于正确 tool call。BFCL 里真正难的是 function selection、argument grounding、multi-step state update、abstention、parallel calls，而不是只补括号。BFCL 论文也强调它评估 serial/parallel calls、AST、stateful multi-step agentic setting。([Proceedings of Machine Learning Research][3])

---

## 5. 为什么这是 DLM-native，而不是普通 LLM trick

LLM 里的 CRITIC / tool-interactive self-correction 是“先生成、用工具检查、再根据反馈修改”的大思路。CRITIC 这类工作已经证明外部工具反馈能帮助 LLM 自我修正。([OpenReview][5])

但 AR LLM 做修正时，通常只能：

```text
old answer + error message -> regenerate new answer
```

它很难自然地“冻结已经正确的 token，只重写错误 span”。DLM 的 masked denoising 刚好适合：

```text
correct spans fixed + wrong spans masked -> infill repaired spans
```

这就是你的论文贡献点。可以写成：

1. **Execution-guided remasking**：不是随机 remask，而是根据 parser/schema/execution feedback 选择 span。
2. **Local repair instead of full regeneration**：避免全量重写导致正确字段被破坏。
3. **DLM trace-aware uncertainty**：利用 denoising 过程中的 token flip、entropy、confidence 选择可疑 span。
4. **Tool-call-specific benchmark analysis**：把 DLM 在 tool calling 中的失败拆成 syntax / schema / semantic / execution / multi-turn 几类。

---

## 6. 实验怎么做

### 6.1 模型

主模型：

* **LLaDA-8B-Instruct**
* **Dream-7B**
* 有条件加 **LLaDA2.0-mini / LLaDA2.X**，但不要一开始依赖它

AR baseline：

* Qwen 2.5 / Qwen 3 7B 或 8B
* Llama 3.1 8B / Llama 3.2 3B
* 也可以加一个强 API 模型作为上界，但不是必须

### 6.2 Benchmark

主 benchmark：

* **BFCL v2 / v3 / v4 subset**
  BFCL V4 官方说明它评估 LLM 准确调用 function/tool 的能力，包含 real-world data，并记录 cost、latency、overall accuracy、format sensitivity 等指标。([Gorilla][6])

辅助 benchmark：

* **AgentBoard tool-use subset**，可选。AgentBoard 是 multi-turn LLM agent benchmark 和开源评测框架，可以给你的“agentic workflow”叙事加分。([arXiv][2])
* 自建一个小的 **DLM-ToolRepairBench**，只收集初始 DLM 失败样本，专门评测 repair success rate。

### 6.3 Baselines

你的 baseline 要设计得审稿人挑不出大问题：

| Baseline                         | 含义                                              |
| -------------------------------- | ----------------------------------------------- |
| Vanilla DLM                      | 原始 LLaDA / Dream 直接输出 tool call                 |
| Full Regeneration                | 带错误反馈，让 DLM 整段重新生成                              |
| AR-style Self-Correction         | 模仿 CRITIC：把 validator error append 到 prompt，再重试 |
| DINGO / CFG constrained decoding | 只保证 syntax / formal constraints                 |
| ToolRemask-random                | 随机 mask 同等长度 span                               |
| ToolRemask-parser                | 只用 parser/schema 定位                             |
| ToolRemask-execution             | 加 execution feedback                            |
| ToolRemask-trace                 | 加 denoising trace uncertainty                   |

最重要的对比是：

**local remask repair vs full regeneration repair。**

如果 local remask 在 accuracy 相近的情况下 latency 更低，或者在同样 repair rounds 下成功率更高，就很有说服力。

### 6.4 Metrics

主指标：

* BFCL overall accuracy
* AST match accuracy
* executable accuracy
* JSON parse validity
* schema validity
* function selection accuracy
* argument exact match / argument F1
* repair success rate
* average repair rounds
* latency / number of forward passes
* regression rate：原来正确的字段被修坏的比例

最后一个很关键。你要证明 DLM local repair 的价值：

> Full regeneration often fixes one error while breaking previously correct fields; local remasking reduces destructive edits.

这就是一个很自然的 DLM 优势。

---

## 7. 最小可行论文版本

最小版本不要太贪。可以这样做：

### Paper contribution 1：系统评测

复现并扩展 DLM 在 BFCL 上的 tool-calling failure analysis。DiffuAgent 已经做过 AgentBoard / BFCL，但它的限制里明确提到 coverage 有限，BFCL 主要覆盖 v1–v3，且没有 task-specific fine-tuning 或 architectural adaptation。([arXiv][2]) 你可以切 BFCL v4 / format sensitivity / repair setting，这样不是简单重复。

### Paper contribution 2：训练无关方法

提出 ToolRemask，不训练模型，只改 inference / repair procedure。

这会很快，因为你不需要大规模 SFT/RL。DLM 领域现在 RL/post-training 很热，Awesome-DLMs 里 2025–2026 已经列了大量 RL、alignment、inference、decoding 工作；低算力下硬碰 RL 不划算。([GitHub][7])

### Paper contribution 3：error-aware benchmark subset

从 BFCL 中抽出所有 vanilla DLM 失败样本，构造：

**DLM-ToolRepairBench**

每个样本包含：

```json
{
  "prompt": "...",
  "tool_schema": "...",
  "vanilla_dlm_output": "...",
  "error_type": "schema_error | wrong_function | missing_arg | execution_error | semantic_mismatch",
  "gold_tool_call": "...",
  "validator_feedback": "..."
}
```

这可以作为论文资产开源。即使方法提升一般，benchmark + taxonomy 也能撑住一篇 workshop / Findings 风格论文。

---

## 8. 你要避免的坑

### 坑 1：不要只做“DLM 生成 JSON 更合法”

这个方向已有 DINGO 和 CFG constrained decoding。DINGO 明确针对 regex / fixed-schema JSON generation，并且报告了相对 unconstrained inference 的大幅提升。([arXiv][4]) 你只做 JSON validity，很容易被打成 incremental。

你的定位必须是：

**syntax validity is necessary but insufficient for tool calling。**

### 坑 2：不要主打“DLM 更快”

DLM 的效率叙事现在很敏感。已有工作指出，虽然 DLM 有 parallel decoding 潜力，但当前开源 DLM 在真实速度上经常落后 AR，dual cache / parallel decoding 的收益在 batch 扩大时会下降。([arXiv][8]) ParallelBench 也指出 dLLM 的 parallel decoding 会因为 token dependency 被忽略而显著损害质量，标准 math/code benchmark 不足以暴露这种问题。([arXiv][9])

所以你的主张不要写成“ToolRemask makes DLM faster than AR”。更稳的说法是：

**ToolRemask improves reliability and reduces destructive regeneration under a fixed repair budget。**

### 坑 3：不要说“把 GRPO 搬到 DLM”

这个已经太拥挤。d1 做了 masked SFT + diffu-GRPO；DiSPO 做了 diffusion-state credit assignment；AGRPO/SPG 也在做 DLM policy gradient。([arXiv][10]) 低算力情况下，你不应该和这些正面撞。

---

## 9. 论文结构可以直接这样写

**Abstract**
DLMs promise parallel generation but struggle in precision-critical tool calling. We propose ToolRemask, a training-free execution-guided local remasking method that repairs only erroneous spans of tool calls using parser, schema, and execution feedback. On BFCL, ToolRemask improves executable tool-call accuracy over full regeneration and reduces destructive edits.

**Introduction**
讲 DLM 的潜力，然后引用 DiffuAgent 的 bitter lesson：DLM 在 BFCL / AgentBoard 上作为 agent backbone 不可靠，tool calling 里 JSON/schema/API 参数容易错。([arXiv][2])

**Related Work**
DLM、BFCL、self-correction、constrained decoding。强调 DINGO 解决 formal constraints，但你的方法解决 execution-aware semantic repair。([arXiv][4])

**Method**
ToolRemask: validator → error taxonomy → span selector → local remasking → constrained denoising。

**Experiments**
BFCL v3/v4 subset，LLaDA/Dream，AR baselines，DINGO/CFG/full-regeneration baselines。

**Analysis**
按错误类型分析提升：syntax、schema、wrong function、missing args、semantic mismatch、multi-turn state error。

**Conclusion**
DLM agent 不应该照搬 AR agent pipeline；需要 diffusion-native repair mechanism。

---

## 10. 预期结果长什么样才够发

理想结果：

| 指标                       | 期望现象                             |
| ------------------------ | -------------------------------- |
| JSON validity            | ToolRemask 明显高于 vanilla DLM      |
| Schema validity          | 高于 full regeneration             |
| BFCL executable accuracy | 有稳定提升                            |
| Wrong-function repair    | 比 full regeneration 更稳           |
| Destructive edit rate    | 显著低于 full regeneration           |
| Repair rounds            | 1–2 轮内大部分可修                      |
| Latency                  | 不一定低于 AR，但低于多轮 full regeneration |

最强的故事不是“我们全面超过 AR LLM”，而是：

> DLMs are weak tool callers out of the box, but their masked iterative generation enables a repair mechanism that AR-style regeneration does not naturally provide.

这句话很像一篇论文的中心贡献。

---

## 最终建议

就做 **ToolRemask**。

它满足你说的几个要求：**不用预训练、不强依赖大算力、可以用现成 BFCL 评测、可以说是把 LLM 的 tool-feedback/self-correction 搬到 DLM，但又有 DLM-native 的 local remasking 创新。**

最小 paper claim 可以写成：

> We show that tool-call failures in diffusion language models are not merely formatting errors. We propose a training-free execution-guided local remasking method that leverages the masked denoising nature of DLMs to repair erroneous tool-call spans while preserving correct fields. Experiments on BFCL show improved executable accuracy and lower destructive edit rates compared with full regeneration and AR-style self-correction.

这个 idea 的胜率比“再做一个 DLM benchmark”高，因为它既有 benchmark，又有方法。

[1]: https://arxiv.org/abs/2512.15745 "[2512.15745] LLaDA2.0: Scaling Up Diffusion Language Models to 100B"
[2]: https://arxiv.org/html/2601.12979v2 "The Bitter Lesson of Diffusion Language Models for Agentic Workflows: A Comprehensive Reality Check"
[3]: https://proceedings.mlr.press/v267/patil25a.html "The Berkeley Function Calling Leaderboard (BFCL): From Tool Use to Agentic Evaluation of Large Language Models"
[4]: https://arxiv.org/abs/2505.23061 "[2505.23061] DINGO: Constrained Inference for Diffusion LLMs"
[5]: https://openreview.net/forum?id=Sx038qxjek "CRITIC: Large Language Models Can Self-Correct with Tool-Interactive Critiquing | OpenReview"
[6]: https://gorilla.cs.berkeley.edu/leaderboard.html "
        Berkeley Function Calling Leaderboard (BFCL) V4
    "
[7]: https://github.com/VILA-Lab/Awesome-DLMs "GitHub - VILA-Lab/Awesome-DLMs: The official GitHub repo for the survey paper \"A Survey on Diffusion Language Models\". · GitHub"
[8]: https://arxiv.org/abs/2510.18480 "[2510.18480] How Efficient Are Diffusion Language Models? A Critical Examination of Efficiency Evaluation Practices"
[9]: https://arxiv.org/abs/2510.04767 "[2510.04767] ParallelBench: Understanding the Trade-offs of Parallel Decoding in Diffusion LLMs"
[10]: https://arxiv.org/abs/2504.12216 "[2504.12216] d1: Scaling Reasoning in Diffusion Large Language Models via Reinforcement Learning"
[11]: https://arxiv.org/html/2602.08048v1?utm_source=chatgpt.com "TDGNet: Hallucination Detection in Diffusion Language ..."
