结论：**planv2 是一个很有价值的结果，但它推翻了原来的正向方法 claim。现在不能再写“local remask beats full regeneration”。应该 pivot 成 diagnostic / failure-analysis paper，或者先修方法质量再冲 method paper。**

最关键一句话：

> **题目没死，但当前 ToolRemask-v0 方法没有赢。真正有价值的是：你已经证明 DLM tool-call failure 主要不是 JSON syntax，而是 function/argument semantic failure；同时也证明当前 training-free local remask 还没真正做到“局部、有效、execution-guided”。**

---

## 1. planv2 比上一版可信很多

上一版只有 15 个 mixed cases，LLaDA 的提升本质是 **10/15 → 11/15**。这版是 200-case vanilla pool，然后在 failure-only pool 上评估 repair，LLaDA 有 121 个 initial failures，Dream 有 144 个 initial failures。这个规模已经能看出方法趋势。你的新总结里也明确写到，LLaDA 和 Dream 都完成了 200-case vanilla pool、failure-only repair pool、主要 baseline 和指标。

这一步是对的。**以后主实验就应该用 failure-only repair pool，不要再用小随机 subset。**

---

## 2. 原始强 claim 现在不成立

主指标是 `repair_success_failed_only`。结果很清楚：

| Model |      full_regen | parser/execution remask | 结论                               |
| ----- | --------------: | ----------------------: | -------------------------------- |
| LLaDA | 21.49% = 26/121 |         10.74% = 13/121 | full_regen 约是 local remask 的 2 倍 |
| Dream | 27.78% = 40/144 |          6.94% = 10/144 | full_regen 约是 local remask 的 4 倍 |

所以现在不能写：

> ToolRemask improves over full regeneration.

应该写：

> Current training-free schema-guided local remasking underperforms full regeneration, despite preserving some originally correct fields.

文件里也直接总结：结果不支持“现有 local remask 方法已经优于 full regeneration”的强 claim，full regeneration 仍是最强 repair baseline。

---

## 3. 但这个结果不是坏结果，它证明了一个更稳的论文方向

你的结果最有价值的地方是 **failure taxonomy**。

LLaDA vanilla pool：

* executable accuracy：39.5%
* JSON validity：99.5%
* schema validity：88.0%
* failures：121/200
* json_syntax 只有 1 个
* function_selection_error 51 个
* semantic_mismatch 46 个

也就是说，LLaDA 的失败里，**function selection + semantic mismatch = 97/121 ≈ 80.2%**。Dream 也是类似趋势，function_selection_error 50 个，semantic_mismatch 44 个，json_syntax 24 个；语义/函数错误仍然是主体。

这非常重要，因为它支持你的核心问题设定：

> **DLM tool calling 的主要瓶颈不是能不能输出合法 JSON，而是能不能选对函数、填对参数、维护符号语义。**

这和 BFCL 的定位是吻合的。BFCL 本身就是为了评估真实函数调用能力，包含 serial / parallel function calls，并使用 AST evaluation 来评估函数调用是否正确。([OpenReview][1]) DiffuAgent 也指出，当前 dLLM 在 tool-calling setting 中容易无法维持 strict JSON schema 这类 symbolic precision，并需要更强的 causal、precise、logically grounded reasoning mechanism 才能成为可靠 agent backbone。([arXiv][2])

所以，这篇论文现在最稳的价值不是“提出一个赢的 repair 方法”，而是：

> **系统证明 DLM tool-call failure 是 semantic-dominant，而不是 syntax-dominant；现有 local remasking 机制并不能自动解决这个问题。**

这个是可以写的。

---

## 4. JSON repair baseline 的结果很好：它支持你的叙事

`json_repair` 在 LLaDA 和 Dream failure-only pool 上 repair success 都是 0。也就是说，哪怕修 JSON，完全正确率也不提升。

这正好可以和 DINGO/CFG 类工作区分。DINGO 这类 constrained inference 能强制满足 regex / fixed-schema JSON 等 formal constraints，并在 JSON generation 上显著提升格式正确性。([arXiv][3]) 但你的结果说明：**BFCL tool calling 不是纯 structured-output 问题**。合法 JSON 只是必要条件，不是充分条件。

这条线很适合写进 introduction：

> Prior constrained decoding methods address formal validity; our failure-only study shows that tool-call repair for dLLMs is dominated by semantic errors such as wrong functions and wrong arguments.

这个 claim 是站得住的。

---

## 5. 当前 local remask 的三个硬伤

### 硬伤一：oracle_remask 没有形成 upper bound

这个最严重。

LLaDA：

* parser/execution：10.74%
* oracle_remask：7.44%
* full_regen：21.49%

Dream：

* parser/execution：6.94%
* oracle_remask：9.03%
* full_regen：27.78%

理论上，oracle mask 了 gold mismatch 的最小字段之后，应该是 local remask 的上界。现在 oracle 反而弱，说明问题不只是 span localizer，而是：

1. infill prompt / adapter 不会稳定利用上下文；
2. mask replacement 机制可能破坏结构；
3. DLM 在局部 JSON/tool-call slot infilling 上能力不足；
4. oracle 定义可能不是“最小字段级 oracle”，而是 mask 范围过大或错位。

这个必须先修。**如果 oracle 都打不过 full_regen，方法 paper 没法写。**

### 硬伤二：parser_remask 和 execution_remask 完全一样

LLaDA 上 parser 和 execution 的所有主要指标完全一致；Dream 也完全一致。

这意味着现在的 execution feedback 没有真正提供增量信息。论文标题里如果写 execution-guided，审稿人会直接问：

> execution guidance 在哪里起作用？

所以现阶段不要主打 execution-guided。可以暂时叫：

> **schema-/validator-guided local remasking**

等你真正区分 parser/schema/execution 三类定位策略后，再改成 execution-guided。

### 硬伤三：local remask 现在并不 local

LLaDA 的 edit_locality：

* full_regen：0.126
* parser/execution：0.421

Dream：

* full_regen：0.325
* parser/execution：0.520

这非常反直觉。你本来要讲“局部修复比整段重写更少改动”，但当前 token-level edit locality 反而比 full_regen 更大。文件里也指出，当前 parser/execution remask 的 locality 不理想，甚至高于 full_regen，说明 span selection / infill 实现还没有做到真正窄的字段级编辑。

这也是必须修的。不然“local remasking”这个名字会被反驳。

---

## 6. 这篇现在怎么定位最稳

我建议不要继续叫：

> ToolRemask: Execution-Guided Local Remasking for Reliable Tool Calling

现在这个标题太正向，结果撑不住。

更稳的标题：

> **Can Diffusion Language Models Repair Tool Calls? A Failure-Only Study of Schema-Guided Local Remasking**

或者：

> **When Local Remasking Fails: A Diagnostic Study of Diffusion-LM Tool-Call Repair**

这个方向反而更有论文味。因为 generic remasking 已经有人做，比如 ReMDM 已经提出了面向 masked diffusion models 的 remasking sampler 和 inference-time compute scaling。([arXiv][4]) 你不能再把“remask”本身当 novelty；你真正的贡献应该是 **tool-call repair setting + failure-only protocol + semantic failure analysis + negative result**。

可写贡献变成：

1. **DLM tool-call failure taxonomy**：证明 failure 主要是 function/argument semantic error，不是 JSON syntax。
2. **Failure-only repair benchmark**：在 vanilla failed cases 上评估 repair，而不是混在 easy cases 里看 overall accuracy。
3. **Local remasking diagnostic**：training-free local remask 能保护部分字段，但当前无法超越 full regeneration。
4. **Design lessons**：oracle/infill/locality/execution feedback 是未来 DLM tool-use repair 的关键瓶颈。

这比硬吹方法强很多。

---

## 7. 下一步别扩大样本，先修方法

文件里的建议是对的：**优先修 method quality，而不是继续扩大样本。**

我建议按这个顺序做。

### Step 1：重做 oracle upper bound

这是最高优先级。

Oracle 必须满足：

* 只 mask gold mismatch 的最小 JSON field；
* 如果 function name 错，只 mask function name；
* 如果 argument value 错，只 mask value，不 mask key；
* 如果 missing arg，使用结构化 slot insertion；
* 如果 extra arg，直接删除或 mask 该 arg；
* 不要 mask 整个 object，不要 mask 无关上下文。

然后你要看到：

```text
oracle_remask >> parser_remask
oracle_remask ≈ or > full_regen
```

如果 oracle 仍然弱，那说明 DLM local infill 在 tool-call repair 上天然不行，论文就应该转成 negative finding。

### Step 2：把“局部”改成 JSON path-level repair

现在不要用 raw text span 做 remask。应该把 tool call parse 成结构对象：

```json
{
  "function": "...",
  "arguments": {
    "city": "...",
    "date": "..."
  }
}
```

然后 repair unit 是：

```text
$.function
$.arguments.city
$.arguments.date
$.arguments.<missing_key>
```

最后再 serialize 成 JSON。这样才能真正控制 edit locality。

### Step 3：区分错误类型的 policy

现在 parser/execution 一样，说明 policy 太粗。建议：

| Error type              | Repair policy                             |
| ----------------------- | ----------------------------------------- |
| json_syntax             | json_repair / constrained wrapper，不调用 DLM |
| schema_error: wrong key | remask key，保留 value 或同时 remask pair       |
| type_error              | freeze key，remask value                   |
| missing_required_arg    | 插入结构化 slot                                |
| wrong_function          | full_regen 或 function-only remask         |
| semantic_mismatch       | value-only remask + evidence from prompt  |
| execution_error         | value-only remask + exception message     |

特别注意：**wrong_function 不适合局部 value remask。** 你当前 local remask 在 function_selection_accuracy 上明显弱于 full_regen，LLaDA 是 0.512 vs 0.636，Dream 是 0.500 vs 0.736。 所以可以做一个 hybrid：

> wrong_function → full_regen
> wrong_argument / schema / missing_arg → local remask

这个 hybrid 很可能比纯 local remask 强，而且叙事更合理。

### Step 4：加入真正的 AR retry baseline

现在 Qwen3 在小 subset 上满分，但 planv2 failure-only pool 没有 Qwen3 retry 上界。下一轮应该在同一个 200-case pool 上跑：

* Qwen3 vanilla
* Qwen3 self-correction
* Qwen3 retry on DLM failure pool

不是为了证明 DLM 赢 AR，而是为了给 repair 难度一个上界。当前相关工作已经显示 dLLM 在 agentic/tool-calling workflow 中整体不可靠，和 AR backbone 比仍有明显差距。([arXiv][2]) 所以你的论文不用试图赢 Qwen3，只要把它作为 upper bound。

---

## 8. 现在能不能写论文？

**能写，但写法要变。**

不能写 method-positive paper：

> We propose ToolRemask and outperform full regeneration.

可以写 diagnostic paper：

> We conduct a failure-only study of DLM tool-call repair. We find that failures are predominantly semantic rather than syntactic; syntax repair does not recover failed calls; current local remasking preserves fields but underperforms full regeneration; oracle/locality analysis reveals that DLM infilling and field-level masking are the core bottlenecks.

这个其实挺有价值，因为 DLM agent/tool-use 正在变热。DiffuAgent 已经从 agentic workflow 角度指出 dLLM 的 tool-calling 问题，BFCL 又是公认的函数调用评测设置。你的结果如果做成 **repair setting**，是一个自然补充。([OpenReview][1])

---

## 9. 我的 Go / No-Go 判断

**Go，但 pivot。**

| 问题                    | 判断                                                                    |
| --------------------- | --------------------------------------------------------------------- |
| 原始 ToolRemask 方法是否成功？ | **没有**                                                                |
| 当前结果是否有研究价值？          | **有**                                                                 |
| 是否能继续写成论文？            | **可以，但偏 diagnostic / negative result**                                |
| 是否应该继续扩大样本？           | **暂时不要**                                                              |
| 是否应该先修方法？             | **必须**                                                                |
| 最关键修复点                | **oracle upper bound + JSON path-level local repair + hybrid policy** |

下一步最关键的实验不是再跑 1000 个 case，而是跑这个 sanity check：

```text
Minimal-field oracle remask on current failure pool
```

如果它能明显超过 full_regen，说明 local remask 方向还活着，只是你的 span localizer / policy 需要优化。

如果它还是打不过 full_regen，那这篇就不要硬做方法论文，直接写：

> **A diagnostic study showing why current diffusion local remasking fails for tool-call repair.**

这个方向仍然可以发，甚至可能比一个弱 positive result 更可信。

[1]: https://openreview.net/forum?id=2GmDdhBdDk&utm_source=chatgpt.com "The Berkeley Function Calling Leaderboard (BFCL): From ..."
[2]: https://arxiv.org/abs/2601.12979?utm_source=chatgpt.com "The Bitter Lesson of Diffusion Language Models for Agentic Workflows: A Comprehensive Reality Check"
[3]: https://arxiv.org/abs/2505.23061?utm_source=chatgpt.com "DINGO: Constrained Inference for Diffusion LLMs"
[4]: https://arxiv.org/abs/2503.00307?utm_source=chatgpt.com "Remasking Discrete Diffusion Models with Inference-Time ..."
