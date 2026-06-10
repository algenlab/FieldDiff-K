# FieldDiff Experiment Detail

日期：2026-06-09

## 当前结论

本设计基于 `paper/DLM/plan.md`，目标是把现有 ToolRemask 从 token/span 级局部 JSON 修补，切换到更符合 DLM 特性的字段级 diffusion repair：FieldDiff。

本阶段只写设计文档，不运行新实验，不修改训练或推理代码。用户确认后再进入实现和实验。

## 项目现状

`paper/DLM` 当前已经有一个完整的 inference-time repair 实验框架：

- 数据入口：`scripts/run_bfcl_subset.py`
- repair 主循环：`src/toolremask/repair_loop.py`
- 工具调用校验：`src/toolremask/validation.py`
- token/span 级 remask：`src/toolremask/span_selection.py` 和 `src/toolremask/text_repair.py`
- 模型适配器：`src/toolremask/llada_adapter.py`、`src/toolremask/dream_adapter.py`、`src/toolremask/causal_adapter.py`
- 指标汇总：`src/toolremask/metrics.py`
- failure pool：
  - LLaDA：`data/llada_planv2_failure_pool.jsonl`，121 条
  - Dream：`data/dream_planv2_failure_pool.jsonl`，144 条

Planv3 已验证旧方向的主要瓶颈：

- LLaDA `hybrid_remask_v2` 为 24/121，接近 `full_regen` 的 26/121。
- Dream `hybrid_remask_v2` 为 25/144，低于 `full_regen` 的 40/144。
- `parser_remask_v2` 和 `oracle_remask_v2` 都偏弱，说明问题不只是 span 定位，而是 DLM 在完整 JSON 局部 infill 上不稳定。
- v2 local repair 的 field preservation 较高，但修错字段能力不足。

因此新实验不应继续优化 raw JSON token remask，而应把 tool call 表示为字段状态，由 DLM 生成字段值，再由 controller 序列化为 JSON。

## 设计目标

1. 把 tool call 从 JSON token sequence 转成 schema field state。
2. 让 DLM 每轮只为 masked fields 生成字段值，而不是补完整 JSON 片段。
3. 用 validator/executor feedback 决定哪些字段冻结、哪些字段重新 mask。
4. 保留当前 failure-only repair pool、指标和报告体系，确保新结果能和 planv3 直接对比。
5. 输出可复现实验矩阵，包括 FieldDiff-1、FieldDiff-K 和关键消融。

## 非目标

- 不改模型权重，不训练或微调。
- 不重做 BFCL 数据采样，先复用现有 121/144 failure pools。
- 不把当前单 tool-call harness 扩展成完整 BFCL parallel/multi-call 官方评测。
- 不在第一版实现真实外部工具执行器。`execution_remask` 先预留接口，后续如有可执行环境再接入。

## 备选方案

### 方案 A：Prompt-only FieldDiff

只改 `repair_loop.py`，把当前 JSON 输出转换成一个 field table prompt，然后仍调用现有 `adapter.full_regenerate` 或 `adapter.infill`。

优点：

- 改动小，最快能跑 smoke。
- 不需要新建很多模块。

缺点：

- prompt 与 adapter 语义混在一起，后续很难做 K-state search 和字段级指标。
- 容易继续被现有 JSON tool prompt 约束，FieldDiff 的贡献不清晰。

### 方案 B：结构化 FieldDiff 模块

新增独立的 field state、field prompt、field parser 和 field diffusion loop。`repair_loop.py` 只负责根据 method 名分派。

优点：

- 论文贡献更清楚：schema graph state、validator-guided field remasking、structured diffusion search。
- 单元测试可以覆盖字段状态、parser、remask schedule，不依赖 GPU。
- 后续可扩展到 execution score 和 K-state search。

缺点：

- 需要小幅重构 adapter，让 DLM 可以接收普通 field prompt，而不总是套 JSON tool-call prompt。

### 方案 C：Executor-heavy FieldDiff

先构造工具模拟器或真实 execution evaluator，再做 execution-guided field remask。

优点：

- 论文 claim 更强，能减少 gold feedback 依赖。

缺点：

- 当前数据和 schema 未提供统一工具实现，落地成本高。
- 容易把本轮目标扩大成 benchmark/tool simulation 工程。

### 推荐

采用方案 B。先实现结构化 FieldDiff，并保留 execution scorer 接口但不强依赖真实 executor。这样能在当前项目范围内快速验证 FieldDiff 是否真的优于 `hybrid_remask_v2` 和 `full_regen`。

## 推荐设计

### 核心表示

新增字段状态，而不是复用 `RepairSpan`。

建议数据结构：

```python
FieldPath = str  # "name" 或 "arguments.location"

FieldSpec:
    path: FieldPath
    kind: "function" | "argument"
    json_type: str
    required: bool
    enum_values: list[Any] | None
    description: str | None

FieldValue:
    path: FieldPath
    value: Any | None
    status: "masked" | "proposed" | "frozen" | "invalid"
    score: float
    source: "initial" | "dlm" | "controller"
    errors: list[str]

FieldState:
    phase: "function_selection" | "argument_repair"
    function_name: str | None
    function_candidates: list[tuple[str, float]]
    fields: dict[FieldPath, FieldValue]
    round_index: int
    history: list[dict[str, Any]]
```

`name` 是高层 function field，`arguments.*` 是在 function 已确定后才展开的条件变量。controller 负责把 `FieldState` 序列化成：

```json
{"name":"...","arguments":{...}}
```

这样最终 JSON 结构由程序保证，DLM 只生成函数候选或字段值。FieldDiff 不把 `name` 和 `arguments` 在同一轮一视同仁处理，而是明确分成 function selection 和 argument repair 两个阶段。

### Schema graph 构造

从当前 schema 中抽取：

- function candidate 节点：所有 `schema["functions"][].name`
- argument 节点：每个 function 的 `parameters.properties`
- required 标记：来自 `parameters.required`
- 类型信息：string、integer、number、boolean、array、object
- 可选描述：来自 property description

第一版不需要显式存边矩阵，但需要显式维护两层依赖：

- Stage 1：`name` masked 时，只让 DLM 提出 top-K function candidates，不要求它填写 arguments。
- Stage 2：`name` 确定后，按该 function 的 schema 展开 arguments，再进行字段级 proposal/remask。
- 如果 Stage 1 产生多个高分函数，`fielddiff_k` 为每个 function candidate 建立一个独立 state；每个 state 再进入自己的 argument repair。

这比“同时填 name 和所有 arguments”更符合 schema graph：function 是父节点，arguments 是以 function 为条件展开的子节点。后续如要做论文图，可以把这些依赖描述为两层 schema graph。

### 初始状态

对于 failure-only repair，优先从 metadata 的 `vanilla_output` 初始化：

1. 如果 `vanilla_output` 可解析为 tool-call JSON：
   - `name` 和已有 arguments 进入 state。
   - controller 用 `validate_tool_call` 生成错误类型。
   - 明显未受错误影响的字段先设为 `frozen`。
   - 错误字段设为 `masked`。
2. 如果 JSON 不可解析：
   - `name` 设为 `masked`。
   - arguments 暂不展开，等 function proposal 后按 schema 展开。
3. 如果 function 选择错误：
   - 第一版推荐 mask `name`，并保留可映射 argument 值作为 candidate context，但不直接冻结。
   - 当新 function 选定后，只迁移同名且类型匹配的 arguments。
4. 如果 `name` masked：
   - 进入 `function_selection` phase。
   - prompt 只请求 function top-K candidates。
   - 选定 function 后再进入 `argument_repair` phase。
5. 如果 `name` 已知且 schema-valid：
   - 直接进入 `argument_repair` phase。
   - 只 mask missing、invalid、mismatched 或 extra-related argument fields。

这避免旧 v1 中 wrong-function 直接抹掉整个 arguments，也避免旧 v2 中只修 function 后参数仍不匹配。

### Field prompt

DLM 不输出完整 tool-call JSON。Prompt 分成两类：function candidate prompt 和 argument field prompt。

Function prompt 模板：

```text
User request:
{prompt}

Available tools:
1. get_weather(location: string, date: string)
2. book_flight(origin: string, destination: string, date: string)

Previous invalid tool call:
{vanilla_output}

Validator feedback:
Predicted function `bad_weather` does not match gold `get_weather`

Select the top 3 tool names only.
Output exactly one ranked list:
1. function = ...
2. function = ...
3. function = ...
```

Argument prompt 模板：

```text
User request:
{prompt}

Selected tool:
get_weather(location: string, date: string)

Current field state:
arguments.location = Tokyo
arguments.date = [MASK]

Validator feedback:
Arguments do not match gold call: date

Fill only [MASK] fields.
Use JSON literals for non-string values.
Output exactly one field table:
arguments.date = ...
```

解析规则：

- function prompt 每行必须能解析出一个 schema 内的 function name。
- argument prompt 每行必须是 `path = value`。
- `path` 必须存在于当前 masked argument fields。
- string 字段允许裸字符串，也允许 JSON string。
- number/integer/boolean/array/object 字段优先 `json.loads`，失败则该字段保持 masked。
- 未请求字段一律忽略，避免 DLM 破坏 frozen fields。

### Adapter 调整

当前 `ModelAdapter` 只有 `generate`、`full_regenerate`、`infill`，都会套 tool-call JSON prompt。FieldDiff 需要普通 prompt completion。

建议给 `ModelAdapter` 增加：

```python
def complete(self, prompt: str) -> GenerationResult:
    ...
```

然后：

- `LLaDAAdapter.complete` 调用当前 `_complete(prompt)`。
- `DreamAdapter.complete` 调用当前 `_complete(prompt)`。
- `CausalLMAdapter.complete` 调用当前 `_complete(prompt)`。
- `OfflineReplayAdapter.complete` 从 offline outputs 取当前 method 对应文本。

原有 `generate/full_regenerate/infill` 保持兼容，只是在内部复用 `complete`。

### Field scoring 与 remask schedule

每轮 proposal 后，controller 按 phase 处理：

- `function_selection` phase：解析 function top-K，按 schema membership、validator feedback、prompt-grounding heuristic 给 function candidate 打分。只有选出 function 后，才展开 arguments。
- `argument_repair` phase：解析 argument field table，序列化 state，并调用当前 `validate_tool_call`。

根据 `ValidationReport` 更新字段：

| error_type | phase | remask 字段 | freeze 字段 |
| --- | --- | --- | --- |
| `none` | `argument_repair` | 无 | 全部 |
| `json_syntax` | `function_selection` 或 `argument_repair` | function unknown 时 remask `name`；function known 时 remask required args | 无 |
| `function_selection_error` | `function_selection` | `name` | 无 |
| `missing_required_arg` | `argument_repair` | missing args | 其他有效字段 |
| `schema_error` | `argument_repair` | invalid args、extra args | schema-valid 字段 |
| `semantic_mismatch` | `argument_repair` | mismatched args、extra args | 未被反馈点名的字段 |
| `execution_error` | `argument_repair` | feedback 中命中的字段 | 其他字段 |

注意：当前 harness 在 repair 阶段会把 gold 传给 `validate_tool_call`，因此 `semantic_mismatch` 的字段名来自 gold comparison。为了和 planv3 公平对比，第一版 FieldDiff 允许使用同样的 validator feedback，但文档和报告里必须明确这是 failure-pool repair setting，不是无 gold 的生产工具调用设置。

### FieldDiff 方法

新增 methods：

- `fielddiff_no_remask`：从初始 masked state 填一次字段，不迭代。
- `fielddiff_validator_remask`：单状态迭代，按 validator feedback remask。
- `fielddiff_random_remask`：字段级随机 remask 消融。
- `fielddiff_exec_remask`：预留 execution score；第一版若没有真实 execution feedback，则报告为 validator+execution-interface。
- `fielddiff_k`：保留 top-K field states 的 structured diffusion search。

主算法：

```text
Initialize FieldState from vanilla_output and schema.

for t in 1..T:
    if state.phase == function_selection:
        Build function candidate prompt.
        DLM proposes top-K function names.
        Score function candidates.
        Choose or branch function states.
        Expand argument fields for chosen function.
        Continue.

    Build argument prompt from masked argument fields.
    DLM proposes values for masked argument fields.
    Parse and coerce argument values.
    Serialize FieldState to JSON tool call.
    Validate serialized call.
    If success, return.
    Score fields from validation report.
    Freeze high-score argument fields.
    Remask low-score argument fields.

Return best valid or highest-score state.
```

`fielddiff_k`：

```text
Initialize beam with one FieldState.

for t in 1..T:
    For each function_selection state, ask DLM for top-K function candidates.
    For each argument_repair state, ask DLM for top-K values for masked arguments.
    Also create children from multiple structured branch policies:
        - validator-strict remask schedule
        - conservative remask schedule that changes the fewest fields
        - exploratory remask schedule that also remasks one low-confidence neighbor
        - schema-order prompt
        - feedback-first prompt
        - evidence-first prompt
    Parse each candidate into a child state.
    Validate and score each child.
    Deduplicate normalized states.
    Keep top K states.
    Remask low-score fields in kept states.

Return first successful state, else top-scoring state.
```

第一版 K 建议为 3。K 的主要分叉来源不应是 temperature，而是结构化候选和结构化 schedule：

- function top-K candidate：wrong-function 或 unknown-function 时优先分叉 function。
- argument value top-K candidate：对每个 masked argument 请求 2 到 3 个候选值，组合后用 validator 排序。
- remask schedule variants：strict、conservative、exploratory。
- field order prompt variants：schema-order、feedback-first、evidence-first。
- validator score tie-breaking：同分时优先更少改动、更高 parse rate、更低 duplicate rate。

若 deterministic decoding 仍导致重复，先记录 `duplicate_state_rate`。只有结构化分叉仍无法产生有效候选时，才把低温采样作为附加消融，而不是主方法。

### State scoring

用于 `fielddiff_k` 排序：

```text
score =
  4.0 * success
  + 1.0 * function_correct_or_known
  + 1.0 * schema_valid
  + 1.0 * json_valid
  + argument_f1_proxy
  + 0.5 * field_parse_success_rate
  - 0.2 * remasked_field_count
  - 0.1 * changed_frozen_field_count
  - 0.1 * duplicate_state_penalty
```

在 gold-feedback setting 中，`argument_f1_proxy` 可以复用当前 metrics 中的 gold comparison。若改成无 gold setting，则替换为 schema/execution/grounding heuristic。

### FieldDiff 过程指标

FieldDiff 必须新增过程指标，否则 repair success 没提高时无法区分“模型不会修”和“field table 根本解析不了”。

建议每个 case/method 输出这些字段：

| 指标 | 定义 |
| --- | --- |
| `field_parse_success_rate` | 成功解析并写入的 requested masked fields 数量 / DLM 被要求生成的 masked fields 数量。function candidate 解析也按 requested function slots 计入。 |
| `avg_masked_fields_per_round` | 每轮进入 DLM prompt 的 masked field 数均值。 |
| `avg_frozen_fields_per_round` | 每轮被 controller 冻结的 field 数均值。 |
| `duplicate_state_rate` | `fielddiff_k` 中归一化后重复 state 数 / candidate state 总数。单状态方法记为 0。 |
| `successful_round_index` | 首次通过 validator 的轮次；失败时为 `null`，汇总时同时报告 successful cases 的均值。 |

同时建议在 `history` 中记录：

- `phase`
- `requested_fields`
- `parsed_fields`
- `parse_errors`
- `masked_fields`
- `frozen_fields`
- `function_candidates`
- `state_score`
- `duplicate_of`

## 需要新增或修改的文件

新增：

- `src/toolremask/field_state.py`：schema 到 field specs、初始 state、state serialization。
- `src/toolremask/field_prompt.py`：FieldDiff prompt 构造。
- `src/toolremask/field_parser.py`：field table 解析和 schema-aware value coercion。
- `src/toolremask/fielddiff.py`：FieldDiff-1、FieldDiff-K 和 remask schedule。
- `tests/test_field_state.py`
- `tests/test_field_parser.py`
- `tests/test_fielddiff.py`
- `configs/experiment_llada_fielddiff_repair_pool.json`
- `configs/experiment_dream_fielddiff_repair_pool.json`
- `configs/experiment_llada_fielddiff_nogold_light.json`
- `configs/experiment_dream_fielddiff_nogold_light.json`

修改：

- `src/toolremask/model_adapters.py`：增加 `complete` 接口。
- `src/toolremask/llada_adapter.py`：实现 `complete`，原有接口保持兼容。
- `src/toolremask/dream_adapter.py`：实现 `complete`，原有接口保持兼容。
- `src/toolremask/causal_adapter.py`：实现 `complete`，用于 Qwen/AR 诊断。
- `src/toolremask/offline_adapter.py`：实现 `complete`，用于单元测试和 offline replay。
- `src/toolremask/repair_loop.py`：识别 `fielddiff_*` methods 并分派到 `run_fielddiff_repair`。
- `src/toolremask/metrics.py`：必须增加 `field_parse_success_rate`、`avg_masked_fields_per_round`、`avg_frozen_fields_per_round`、`duplicate_state_rate`、`successful_round_index`。
- `scripts/build_report.py`：如新增指标，则自动带入 report。

## 实验矩阵

### 阶段 0：单元测试

只跑非 GPU 测试：

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests -q
```

测试重点：

- schema graph 能正确抽取 function 和 arguments。
- state serialization 总能生成合法 JSON object。
- field parser 能解析 string、number、integer、boolean、array、object。
- frozen fields 不会被 DLM 输出覆盖。
- validator feedback 能 remask 正确字段。
- 过程指标能从 history 计算出 `field_parse_success_rate`、`avg_masked_fields_per_round`、`avg_frozen_fields_per_round`、`duplicate_state_rate` 和 `successful_round_index`。
- fake adapter 能在 1 到 2 轮内完成 FieldDiff repair。

### 阶段 1：小样本 smoke

确认用户同意后再执行。建议每个模型先跑 10 到 20 条：

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_llada_fielddiff_repair_pool.json --output-dir results/fielddiff_llada_smoke --limit-cases 20
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_dream_fielddiff_repair_pool.json --output-dir results/fielddiff_dream_smoke --limit-cases 20
```

Smoke methods：

- `vanilla`
- `full_regen`
- `hybrid_remask_v2`
- `fielddiff_no_remask`
- `fielddiff_validator_remask`
- `fielddiff_k`

### 阶段 2：全量 failure pool

确认 smoke 正常后再执行：

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_llada_fielddiff_repair_pool.json --output-dir results/fielddiff_llada_repair_pool
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_dream_fielddiff_repair_pool.json --output-dir results/fielddiff_dream_repair_pool
```

报告：

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/fielddiff_llada_repair_pool/predictions.jsonl --output-dir results/fielddiff_llada_repair_report
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/fielddiff_dream_repair_pool/predictions.jsonl --output-dir results/fielddiff_dream_repair_report
```

### 阶段 3：No-gold lightweight setting

主结果为了和 planv3 对齐，仍使用 failure-pool gold-feedback repair setting。但需要增加一个 30 到 50 case 的 no-gold lightweight setting 来保护论文可信度，证明 FieldDiff 不只是读取 gold mismatch 字段。

建议新增配置：

- `configs/experiment_llada_fielddiff_nogold_light.json`
- `configs/experiment_dream_fielddiff_nogold_light.json`

配置要点：

- `case_file` 仍可复用现有 failure pool。
- `repair_initial_source` 仍使用 `vanilla_output`。
- 新增 `validator_mode: "no_gold"` 或 `use_gold_feedback: false`。
- `validate_tool_call` 在 repair loop 中不接收 gold，只做 JSON/schema/function-known 校验。
- 最终评估仍可离线使用 gold 计算 metrics，但 repair 过程中不能把 gold mismatch feedback 注入 prompt 或 remask schedule。

No-gold scorer：

| scorer | 作用 |
| --- | --- |
| schema-only validator | 保证 JSON object、known function、required args、type、additionalProperties |
| function candidate scorer | 根据 tool name、parameter descriptions 和 user prompt 做轻量 token overlap/description overlap |
| argument grounding heuristic | 检查字符串/数字/日期/枚举值是否能在 user prompt 或 schema defaults 中找到弱证据 |
| execution proxy | 没有真实工具时只使用 type/range/enum/default proxy；有 execution_error metadata 时才启用 feedback |

建议先抽每个模型 30 到 50 条：

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_llada_fielddiff_nogold_light.json --output-dir results/fielddiff_llada_nogold_light --limit-cases 50
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_dream_fielddiff_nogold_light.json --output-dir results/fielddiff_dream_nogold_light --limit-cases 50
```

No-gold 结果不要求超过 gold-feedback 主结果。验收重点是：

- `field_parse_success_rate` 是否仍稳定。
- JSON/schema validity 是否明显高于 token/span local remask。
- function candidate scorer 是否能减少 unknown/wrong function。
- repair success 若不高，报告原因应能落到 schema-only scorer 或 argument grounding heuristic 的不足上。

## 主要对比表

保留 planv3 baselines：

- `vanilla`
- `json_repair`
- `full_regen`
- `parser_remask_v2`
- `execution_remask_v2`
- `hybrid_remask_v2`

新增 ours：

- `fielddiff_no_remask`
- `fielddiff_random_remask`
- `fielddiff_validator_remask`
- `fielddiff_exec_remask`
- `fielddiff_k`

最重要的主表：

| Model | full_regen | hybrid_remask_v2 | FieldDiff-1 | FieldDiff-K |
| --- | ---: | ---: | ---: | ---: |
| LLaDA | 26/121 | 24/121 | 确认后运行后生成 | 确认后运行后生成 |
| Dream | 40/144 | 25/144 | 确认后运行后生成 | 确认后运行后生成 |

关键消融：

| Ablation | 目的 |
| --- | --- |
| `fielddiff_no_remask` | 证明迭代 remask 是否必要 |
| `fielddiff_random_remask` | 排除随机字段重采样收益 |
| `fielddiff_validator_remask` | 验证 validator-guided schedule |
| `fielddiff_k` | 验证 structured state search |

过程指标表必须单独报告：

| method | field_parse_success_rate | avg_masked_fields_per_round | avg_frozen_fields_per_round | duplicate_state_rate | successful_round_index |
| --- | ---: | ---: | ---: | ---: | ---: |
| `fielddiff_no_remask` | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 |
| `fielddiff_validator_remask` | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 |
| `fielddiff_k` | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 | 确认后运行后生成 |

## 验收标准

最低工程验收：

- 单元测试全部通过。
- FieldDiff 输出不再出现 schema-like JSON 污染。
- `fielddiff_validator_remask` 的 JSON validity 明显高于 `parser_remask_v2`。
- history 中能看到每轮 phase、masked/frozen fields、parse errors、function candidates 和 validator/scorer feedback。
- 过程指标表必须包含 `field_parse_success_rate`、`avg_masked_fields_per_round`、`avg_frozen_fields_per_round`、`duplicate_state_rate`、`successful_round_index`。

实验正向标准：

- LLaDA：`fielddiff_validator_remask` 不低于 `hybrid_remask_v2`，`fielddiff_k` 目标超过 `full_regen`。
- Dream：`fielddiff_validator_remask` 明显超过 `parser_remask_v2`，`fielddiff_k` 至少接近 `full_regen`。
- field preservation rate 不低于 `hybrid_remask_v2`。
- destructive edit rate 不高于 `full_regen`。
- no-gold lightweight setting 不要求超过主结果，但应能证明 FieldDiff 的 field table parse 和 schema-valid structured repair 在无 gold feedback 下仍可运行。

论文 claim 标准：

- 强 claim：FieldDiff-K 在 LLaDA 和 Dream 都达到或超过 full regeneration。
- 中等 claim：FieldDiff-K 在 LLaDA 超过 full regeneration，并在 Dream 显著超过 hybrid/local remask。
- 弱 claim：FieldDiff 显著改善 JSON validity 和 field preservation，但 repair success 不超过 full regeneration。此时更适合写 diagnostic/negative finding。

## 风险与应对

### 风险 1：字段表输出仍不稳定

应对：

- field parser 只接受 requested masked paths。
- 无法解析的字段保持 masked，不写坏 JSON。
- controller 始终负责 JSON serialization。

### 风险 2：function 选错后 argument 迁移不可靠

应对：

- 只迁移同名且 schema type 匹配的字段。
- wrong-function 场景在 FieldDiff-K 中保留多个 function candidate。

### 风险 3：K-state search 只是 best-of-n

应对：

- 每轮只重采样 low-score fields，而不是生成完整 tool call。
- history 记录每个 state 的 frozen/remasked fields，证明搜索发生在 field graph state 上。

### 风险 4：gold feedback 影响论文可信度

应对：

- 第一版为了和 planv3 对比，沿用现有 validator feedback。
- 报告里单独标注 gold-feedback repair setting。
- 同时补 30 到 50 case 的 no-gold lightweight setting：repair 过程中不传 gold，只使用 schema-only、function candidate scorer、argument grounding heuristic 和 execution proxy。
- no-gold 结果单独报告，不用来替代主表，但用于支撑方法不是 gold-field oracle。

### 风险 5：当前 harness 不是完整 BFCL multi-call

应对：

- 当前实验只声明 single-object tool-call repair。
- 不把结果写成 BFCL parallel/multi-call 官方分数。
- 后续如需要，再单独设计 multi-call FieldDiff。

## 确认后执行顺序

1. 写单元测试：field state、field parser、FieldDiff loop。
2. 实现 `complete` adapter 接口，确保旧 methods 不受影响。
3. 实现 FieldDiff-1 和 validator remask。
4. 加 configs，先跑 20-case smoke。
5. 根据 smoke 结果决定是否实现/开启 FieldDiff-K。
6. 跑 LLaDA/Dream 全量 failure pool。
7. 生成报告并和 planv3 summary 对比。

## 待用户确认

请确认是否按“方案 B：结构化 FieldDiff 模块”实现。确认前不执行实验、不修改代码逻辑。
