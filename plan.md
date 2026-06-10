你这个判断是对的。**“程序控制结构，DLM 只生成语义 slot”确实不够像一个 DLM 论文的核心创新**，更像一个工程修补系统。它可能能把分数拉高，但论文贡献会被审稿人质疑：

> 这不就是 schema-guided slot filling / constrained decoding / post-processing 吗？DLM 的独特性在哪里？

尤其现在已有 DINGO 这类工作专门做 diffusion LLM 的 constrained inference，能让输出严格满足 regex / fixed-schema JSON，并在 JSON generation 上大幅提升格式正确性。([OpenReview][1]) 所以如果你只讲“结构由程序保证，DLM 生成 value”，确实容易显得不新。

我建议你不要继续 ToolPatch 这个方向作为主贡献。更好的方法应该换成：

# **FieldDiff: Tool Calling as Slot-Level Diffusion over a Schema Graph**

核心想法：

> 不要在 JSON token 上做 diffusion，也不要只做普通 slot filling。
> 把一个 tool call 看成一个 **schema graph / field state**，DLM 每一步并行提出函数和参数字段的候选值，validator/executor 给每个字段打分，然后把不一致的字段重新 mask，继续 denoise。

这比 ToolPatch 更像 DLM-native 方法。

---

## 1. 为什么原来的方向不够好

你现在 v3 已经证明了三件事：

第一，**纯 local remask 不行**。LLaDA 的 `parser_remask_v2` 只有 6.61%，Dream 是 9.72%，明显低于 full regeneration。第二，**oracle remask 都不强**，LLaDA 的 `oracle_remask_v2` 只有 4.13%，Dream 9.72%，说明问题不只是 span 定位，而是 DLM 在局部 JSON infill 上本身不稳。第三，**hybrid 有信号但不够创新**，LLaDA hybrid 是 24/121，接近 full_regen 的 26/121，但本质上借用了 full regeneration。

所以继续沿着“JSON 里 mask 一段，然后补回来”优化，论文味会越来越弱。

---

## 2. 新方法：FieldDiff

### 直觉

传统 JSON tool call 是这样的：

```json
{
  "name": "get_weather",
  "arguments": {
    "location": "Tokyo",
    "date": "tomorrow"
  }
}
```

FieldDiff 不把它看成一串 token，而是看成一个 **字段图**：

```text
function: [MASK]
location: [MASK]
date: [MASK]
```

然后 DLM 不是左到右生成 JSON，而是每一轮并行填字段：

```text
Step 1:
function: get_weather
location: Tokyo
date: tomorrow
```

validator 检查后，如果发现 date 不对，就只把 date 重新 mask：

```text
Step 2:
function: get_weather   frozen
location: Tokyo         frozen
date: [MASK]            remasked
```

DLM 再补：

```text
Step 3:
function: get_weather
location: Tokyo
date: 2026-06-10
```

这个才真正利用了 DLM 的特点：**并行生成、任意顺序修复、反复 denoise**。LLaDA 这类模型本身就是用 masking process 和 reverse masked-token prediction 来建模文本，而不是严格左到右生成。([arXiv][2])

---

## 3. 它和 ToolPatch 的区别

ToolPatch 是：

> 程序修结构，DLM 只生成某个 value。

FieldDiff 是：

> tool call 本身变成一个 diffusion state；每一步 DLM 生成或修正多个 field，validator/executor 决定哪些 field 保留、哪些 field 重新 mask。

区别很大：

| 方法            | 状态空间               | DLM 做什么     | 创新性                  |
| ------------- | ------------------ | ----------- | -------------------- |
| ToolPatch     | JSON object        | 生成单个 value  | 偏工程                  |
| Local Remask  | JSON token string  | 补局部 token   | 已经被很多 remasking 工作覆盖 |
| **FieldDiff** | schema field graph | 并行生成/修复字段状态 | 更 DLM-native         |

已有 ReMDM、RemeDi 都在做 generic remasking / iterative refinement，所以“remask token”本身不新。ReMDM 明确把 remasking sampler 用来让 masked diffusion model 获得 iterative refinement 和 inference-time scaling；RemeDi 也通过 self-reflective remasking 让模型识别低质量 token 并重新 mask。([arXiv][3])

你的新意应该避开 token-level remasking，转向：

> **structured field-level diffusion state for tool calls**

这才是比较干净的创新点。

---

## 4. FieldDiff 具体怎么做

### Step 1：构造 schema graph

对每个工具，构造字段节点：

```text
Tool: get_weather
Nodes:
- function
- arguments.location
- arguments.date

Edges:
- function -> location
- function -> date
- location <-> date
```

如果有多个工具：

```text
candidate function:
- get_weather(location, date)
- book_flight(origin, destination, date)
- search_hotel(city, checkin_date)
```

一开始状态是：

```text
function: [MASK]
arg1: [MASK]
arg2: [MASK]
...
```

---

### Step 2：DLM 并行填字段

Prompt 不是让它输出 JSON，而是输出一个 field table：

```text
User query:
帮我查 Tokyo 明天的天气。

Available tools:
1. get_weather(location: string, date: string)
2. book_flight(origin: string, destination: string, date: string)
3. search_hotel(city: string, checkin_date: string)

Current field state:
function: [MASK]
location: [MASK]
date: [MASK]

Fill all [MASK] fields. Output field values only:
function =
location =
date =
```

DLM 输出：

```text
function = get_weather
location = Tokyo
date = tomorrow
```

controller 再 serialize 成 JSON。这一步看起来有 controller，但核心不是 controller，而是 **field-state denoising**。

---

### Step 3：validator/executor 给字段打分

每个 field 有一个 score：

```text
function_score
schema_score
argument_grounding_score
execution_score
consistency_score
```

比如输出：

```text
function = get_weather
location = Osaka
date = tomorrow
```

validator 发现 location 和用户 query 不一致，于是：

```text
location score low → remask
```

下一轮状态：

```text
function = get_weather   frozen
location = [MASK]        remask
date = tomorrow          frozen
```

---

### Step 4：反复 denoise

FieldDiff 的核心算法：

```text
Initialize all fields as [MASK]

for t in 1..T:
    DLM proposes values for masked fields in parallel
    Validator scores each field and field-pair
    Freeze high-confidence valid fields
    Remask low-score or inconsistent fields
    Optionally branch K candidate states

Return best executable state
```

这个和 AR full regeneration 的区别是：

| AR full regeneration | FieldDiff                 |
| -------------------- | ------------------------- |
| 整段重写                 | 字段级保留/重采样                 |
| 左到右                  | 任意顺序 / 并行                 |
| 反馈在 prompt 里         | 反馈作用到 field mask schedule |
| 一条生成轨迹               | 可做多状态 diffusion search    |
| 错了通常全重来              | 只重采样低分字段                  |

这就是 DLM 论文的味道。

---

## 5. 进一步增强：FieldDiff-K，多轨迹 field diffusion search

你还可以做一个更强版本：

每一轮保留 K 个 field states：

```text
State 1:
function = get_weather
location = Tokyo
date = tomorrow

State 2:
function = get_forecast
location = Tokyo
date = 2026-06-10

State 3:
function = search_weather
query = Tokyo tomorrow weather
```

validator / executor 给状态打分，保留 top-k，再 remask 低分字段。

这类似：

> diffusion-style beam search over structured tool-call fields

这个比普通 best-of-n 更有创新，因为它不是生成 N 个完整答案，而是在 **field graph state** 上迭代修复和重采样。

---

## 6. 这个方法为什么比 ToolPatch 更有创新点

它的贡献可以写成三点：

### Contribution 1：Schema graph diffusion state

把 tool call 从 token sequence 转成 field graph diffusion state。

这不是普通 JSON repair，也不是 constrained decoding。

### Contribution 2：Validator-guided field remasking schedule

validator/executor 不只是给 prompt 加错误信息，而是决定 diffusion 过程中哪些字段保留、哪些字段重新 mask。

### Contribution 3：Parallel field proposal and resampling

DLM 每一步可以并行生成多个 field，而不是 AR 那样左到右生成完整 JSON。

这个是 DLM 的结构优势。DiffuAgent 这类工作已经指出当前 dLLM 在 tool-calling workflow 中不可靠，尤其 strict JSON schema 和 symbolic precision 存在问题；它也认为 dLLM 需要更 causal、precise、logically grounded 的机制才能胜任 agentic tasks。([arXiv][4]) FieldDiff 就可以说是在 tool-call 状态空间里引入这种 grounded repair mechanism。

---

## 7. 实验怎么做

你可以直接用现有 planv3 failure pool，不需要重新准备大数据。

### Baselines

保留：

| Baseline              | 用途                   |
| --------------------- | -------------------- |
| vanilla               | 原始 DLM               |
| json_repair           | syntax-only baseline |
| full_regen            | 最强 repair baseline   |
| random_remask         | 排除随机 mask            |
| confidence_remask     | 对比 generic remasking |
| parser_remask_v2      | 对比旧 local remask     |
| hybrid_remask_v2      | 对比当前最强方法             |
| Qwen3 self-correction | AR upper bound       |

### Ours

新增：

| 方法                         | 含义                            |
| -------------------------- | ----------------------------- |
| FieldDiff-1                | 单条 field diffusion trajectory |
| FieldDiff-K                | 多状态 field diffusion search    |
| FieldDiff-no-remask        | 只填一次，不迭代                      |
| FieldDiff-random-remask    | 随机 remask field               |
| FieldDiff-validator-remask | 用 validator 分数 remask         |
| FieldDiff-exec-remask      | 加 execution score             |

---

## 8. 预期结果

你现在 v3 是：

| Model | full_regen | hybrid_v2 |
| ----- | ---------: | --------: |
| LLaDA |     26/121 |    24/121 |
| Dream |     40/144 |    25/144 |

FieldDiff 的目标应该是：

| Model             |       目标 |
| ----------------- | -------: |
| LLaDA FieldDiff-1 | ≥ 26/121 |
| LLaDA FieldDiff-K | ≥ 30/121 |
| Dream FieldDiff-1 | ≥ 30/144 |
| Dream FieldDiff-K | ≥ 35/144 |

不一定非要 Dream 超过 full_regen，但至少要显著超过 hybrid_v2。

最关键的是 LLaDA，因为 v3 的 hybrid 已经只差 full_regen 2 个 case。FieldDiff 只要多修 3 个 case，就能形成正向 claim。

---