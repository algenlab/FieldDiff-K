# FieldDiff-Lite Design

日期：2026-06-10

状态：待确认设计，尚未实现。

## 目标

FieldDiff-Lite 的目标是把当前 no-gold grounded proxy 升级成一个通用的
self-localized field denoising 方法：

```text
tool call state
-> field risk localizer
-> mask high-risk fields
-> DLM field refill
-> schema/controller serialization
-> repeat
```

它不依赖 gold answer，不写 BFCL 专用规则。它只使用 tool calling 中通用可得的
信息：

- user prompt
- tool schema and descriptions
- current function name
- current argument fields
- model field completions
- schema/parser/proxy validation signals

论文定位应从当前的 `grounded no-gold proxy` 调整为：

> FieldDiff-Lite replaces oracle-localized feedback with a training-free field
> risk estimator that drives no-gold field remasking.

## 当前基础

现有代码已经提供了可复用基础：

- `src/toolremask/fielddiff.py`
  - 已有 function selection 和 argument repair 两阶段。
  - 已有 `use_gold_feedback=false` 运行路径。
  - 已有 no-gold function/value grounding proxy。
  - 已有 field process metrics。
- `src/toolremask/grounding.py`
  - 已有 function candidate ranking。
  - 已有 ungrounded argument value 选择。
  - 已有 no-gold candidate score。
- `src/toolremask/field_parser.py`
  - 已有 field table parser。
  - 已有基础 value coercion。
- `src/toolremask/field_state.py`
  - 已有 schema -> field spec 映射。
  - 已有 field state serialization。

现有 no-gold 结果说明方向有信号，但还不是完整算法：

| model | current grounded no-gold full pool |
| --- | ---: |
| LLaDA | 20/121 |
| Dream | 54/144 |

主要缺口：

- LLaDA field parse success 低，常输出 full JSON/tool call 而不是 field table。
- no-gold proxy 是分散逻辑，不是统一的 risk score。
- function compatibility 和 value grounding 没有统一 tie-breaking。
- `fielddiff_k` 目前没有提供有效搜索收益。

## 非目标

FieldDiff-Lite v1 不做以下事情：

- 不训练 learned localizer。
- 不使用 gold answer 或 gold-localized field labels。
- 不写 `get_weather`、`location`、BFCL category 等数据集特判。
- 不接真实外部工具执行环境。
- 不把 K-state search 作为主贡献。
- 不改变当前 gold-feedback FieldDiff-validator 主实验语义。

v1 会加入一个轻量 DLM-native signal：single-field re-proposal instability。
它只对初步风险最高的 1-2 个字段做两次受控 re-proposal，不对所有字段做大规模
采样。这样成本可控，同时避免 FieldDiff-Lite 看起来只是 schema/grounding 规则
系统。

## 推荐方案

推荐实现一个新增方法：

```text
fielddiff_lite
```

而不是修改已有方法：

- `fielddiff_validator_remask` 保持原行为，用于 gold-feedback 和现有 no-gold 对照。
- `fielddiff_no_remask` 保持原行为。
- `fielddiff_k` 暂不主打。
- `fielddiff_lite` 使用 risk localizer 选择 remask fields。

这样实验区分清楚，避免新算法污染已有结果。

## 模块设计

### 1. Parser Fallback

文件：`src/toolremask/field_parser.py`

新增或扩展函数：

```python
parse_argument_table(text, state) -> (parsed, errors)
```

在保持当前 field table parser 的基础上，增加 fallback 顺序：

1. 解析标准 field table：

```text
arguments.location = Tokyo
date = 2026-06-10
```

2. 如果 field table 没有解析到请求字段，尝试抽取 fenced code block：

````text
```json
{"name":"get_weather","arguments":{"location":"Tokyo"}}
```
````

3. 如果仍失败，尝试从完整 JSON/tool call 中抽取 requested fields：

```json
{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}
```

4. 对 value 做宽松 coercion：

- string：去掉外层引号、末尾分号。
- integer/number：允许 `"3"` 转为 `3` 或 `3.0`。
- boolean：允许 `"true"` / `"false"` 转为布尔值。
- array/object：优先 JSON parse，不做危险字符串 eval。

约束：

- fallback 只写入 requested fields，不接受模型主动改 frozen fields。
- full JSON fallback 只读取 `arguments.<requested_name>`。
- 如果 full JSON 中 function name 和当前 state 不一致，v1 不自动切换 function，
  只记录 parse warning；function 切换由 localizer 的 function risk 控制。
- parser 返回或在 record 中记录 parse mode：
  `field_table`、`fenced_json`、`full_json_fallback`、`failed`。

预期收益：

- 提升 LLaDA no-gold 的 `field_parse_success_rate`。
- 降低 “模型会修但 parser 没读出来” 的假失败。

### 2. Field Risk Localizer

新增文件：`src/toolremask/field_localizer.py`

核心接口：

```python
@dataclass
class FieldRisk:
    path: str
    total: float
    schema: float = 0.0
    grounding: float = 0.0
    function: float = 0.0
    instability: float = 0.0
    proxy: float = 0.0
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FieldRiskWeights:
    schema: float = 1.0
    grounding: float = 1.0
    function: float = 0.8
    instability: float = 0.5
    proxy: float = 0.5


def localize_field_risks(
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    *,
    max_fields: int = 2,
    weights: FieldRiskWeights | None = None,
) -> list[FieldRisk]:
    ...
```

返回按 `total` 从高到低排序的 field risks。

默认选择：

```python
mask_fields = [risk.path for risk in risks[:max_fields] if risk.total > 0]
```

如果没有任何 field risk 大于 0，则回退到当前 masked fields。若当前 schema-valid
且风险为 0，则停止，不强行 repair。

权重使用固定默认值，不在 BFCL dev split 上细调。实验只做 signal on/off
ablation，避免被质疑 benchmark-specific weight tuning。

### 3. Risk Signals

#### Schema Risk

输入：

- `ValidationReport`
- `FieldState`
- JSON schema derived `ArgumentSpec`

规则是 schema-generic：

| condition | risk |
| --- | ---: |
| required field missing | 1.0 |
| field in `report.invalid_args` | 1.0 |
| current value type mismatches schema | 1.0 |
| enum value not in schema enum | 1.0 |
| optional field omitted | 0.0 |
| field has valid value | 0.0 |

这部分不是答案生成器，只负责选择 remask fields。

#### Query-Value Grounding Risk

输入：

- user prompt tokens
- current field value tokens
- argument name and description tokens

基础版本显式拆成两个通用 scorer：

```text
value_support(f) = support(value_tokens, user_prompt_tokens)
field_mention(f) = support(argument_name_tokens + description_tokens, user_prompt_tokens)

grounding_risk(f) =
  1.0 if field_mention >= mention_threshold and value_support == 0
  0.5 if required and value_support == 0
  0.0 otherwise
```

v1 使用现有 `grounding.py` 的 token normalization 逻辑，避免新依赖。

通用性边界：

- 不判断字段名是否叫 `location`、`date`、`id`。
- 不调用城市库、机场库、BFCL answer list。
- 只看 value 是否被 prompt 明确支持，或 field hint 是否被 prompt 支持。

#### Function Compatibility Risk

输入：

- user prompt
- tool names/descriptions/argument descriptions
- current function name

复用 `rank_function_candidates()`：

```text
if current function is not top ranked
and top_score - current_score > margin
and top function has at least one argument field grounded in prompt:
    function risk high
```

当 function risk 高时，不直接 mask all arguments。流程回到
`FieldPhase.FUNCTION_SELECTION`：

```text
if function is suspicious:
    ask DLM for top-k functions only
    expand arguments after function selected
```

这延续当前两阶段设计，避免 name 和 arguments 混在同一轮修。

Function risk 必须保守。若 query 很短、工具描述高度相似、或 top function 没有任何
argument hint 被 prompt 支持，则不触发 function relocalization。函数名是高层变量，
误切会破坏整个 field state，宁可少触发也不要过度切换。

#### Lightweight DLM Instability Risk

输入：

- 初步 risk localizer 选出的 top 1-2 suspicious fields
- 当前 frozen field state
- DLM 对单字段 mask 的两次 re-proposal

定义：

```text
proposal_a = DLM(fill arguments.x with prompt variant A)
proposal_b = DLM(fill arguments.x with prompt variant B)

instability(f) = 1.0 if normalize(proposal_a) != normalize(proposal_b)
                 0.0 otherwise
```

实现约束：

- 只对初步风险最高的 1-2 个字段计算，避免成本膨胀。
- prompt variant 必须可复现，例如：
  - canonical field-table prompt；
  - same state with requested field shown first / shorter instruction variant。
- 如果 adapter 支持受控 sampler override，可以记录 `temperature` / `seed` variant；
  当前 LLaDA/Dream adapter 的 `complete()` 是固定 temperature/seed 接口，因此 v1
  默认先用 prompt variant，不依赖随机采样。
- 如果两次 proposal 都解析失败，`instability=0`，但 parser failure 进入
  `parse_mode` 和 parse-error diagnostics。
- instability 只提高 field risk，不直接把 proposal 写回 final state；真正写回仍由
  repair round 的正式 field refill 完成。

这个 signal 的意义不是让随机采样变强，而是把 DLM 在 field-level 条件生成下的
不稳定性纳入 localization。

#### Proxy Risk

v1 只做轻量通用 proxy：

- malformed JSON value 已由 parser/schema 处理。
- impossible primitive coercion 记为 field parse error。
- enum mismatch 走 schema risk。

不接 domain-specific execution。

### 4. Integration in FieldDiff

文件：`src/toolremask/fielddiff.py`

新增方法名：

```python
FIELDDIFF_METHODS.add("fielddiff_lite")
```

在 `_requested_argument_fields()` 中增加分支：

```python
if method == "fielddiff_lite" and not use_gold_feedback:
    preliminary_risks = localize_field_risks(..., include_instability=False)
    instability = estimate_top_field_instability(preliminary_risks[:2])
    risks = merge_instability(preliminary_risks, instability)
    requested = select_top_risky_fields(risks, max_fields=2)
    attach risks to record/history
    return requested or masked
```

在 `_apply_no_gold_proxy_feedback()` 中：

- `fielddiff_lite` 不再使用旧的 scattered grounding proxy 作为主要控制逻辑。
- schema-valid 但风险非零时继续 repair。
- function risk 高时进入 function selection phase。

候选评分：

- no-gold best-state scoring 使用：

```text
+ json_valid
+ schema_valid
+ function_compatibility
+ grounded_value_ratio
- residual_field_risk
- changed_frozen_field_count
```

保持不使用 gold。

### 5. Prompt Behavior

现有 prompt 可保留，但建议小幅增强：

文件：`src/toolremask/field_prompt.py`

Argument prompt 增加更严格输出约束：

```text
Output only requested fields.
Do not output a full JSON object unless asked.
Each line must be: arguments.<field> = <value>
```

Parser fallback 会接受 full JSON，但 prompt 仍要求 field table。这样能同时提升遵循度和鲁棒性。

Function prompt 保持：

```text
Select the top K tool names only.
```

不要在 name 不确定时要求填写 arguments。

## Metrics

现有 metrics 保留：

- `field_parse_success_rate`
- `avg_masked_fields_per_round`
- `avg_frozen_fields_per_round`
- `duplicate_state_rate`
- `successful_round_index`

新增 per-case/per-round history 字段：

```json
{
  "risk_breakdown": [
    {
      "path": "arguments.location",
      "total": 1.4,
      "schema": 0.0,
      "grounding": 1.0,
      "function": 0.4,
      "instability": 0.0,
      "proxy": 0.0,
      "reasons": ["value_not_grounded", "function_margin_low"]
    }
  ],
  "risk_selected_fields": ["arguments.location"],
  "parse_mode": "field_table"
}
```

新增 summary metrics：

- `avg_risk_selected_fields_per_round`
- `avg_top_field_risk`
- `risk_triggered_round_rate`
- `function_relocalized_rate`
- `instability_triggered_rate`
- `field_localization_top1_hit_rate`
- `field_localization_precision`
- `field_localization_recall`

这些指标用于证明 FieldDiff-Lite 是一个过程，而不是一次 prompt。

Localization quality metrics 只用于离线分析，允许用 gold 计算“哪些字段实际错误”。
repair 过程中仍然不能使用 gold。这样可以回答两个问题：

- FieldDiff-Lite 是否真的更会定位 wrong fields。
- 成功率提升是否只是 parser fallback 带来的格式改善。

## Configs

新增配置：

- `configs/experiment_llada_fielddiff_lite_full.json`
- `configs/experiment_dream_fielddiff_lite_full.json`

建议内容：

```json
{
  "name": "fielddiff_llada_lite_full",
  "mode": "llada",
  "case_file": "data/llada_planv2_failure_pool.jsonl",
  "repair_initial_source": "vanilla_output",
  "max_rounds": 3,
  "use_gold_feedback": false,
  "evaluate_with_gold": true,
  "nogold_grounding_mode": "both",
  "fielddiff_lite": {
    "max_risk_fields": 2,
    "enable_instability": true,
    "instability_top_fields": 2,
    "function_margin": 0.2
  },
  "methods": [
    "fielddiff_no_remask",
    "fielddiff_validator_remask",
    "fielddiff_lite"
  ],
  "model": {
    "name": "models/GSAI-ML__LLaDA-8B-Instruct",
    "gen_length": 128,
    "steps": 128,
    "block_length": 32,
    "temperature": 0.0
  }
}
```

Dream 配置同理，使用现有 Dream model settings。

## Experiments

### Primary no-gold comparison

在当前 failure pools 上跑：

| model | pool size | methods |
| --- | ---: | --- |
| LLaDA | 121 | no-remask, current grounded validator-remask, FieldDiff-Lite |
| Dream | 144 | no-remask, current grounded validator-remask, FieldDiff-Lite |

主比较：

```text
FieldDiff-Lite vs current grounded no-gold FieldDiff-validator
FieldDiff-Lite vs full-pool no-gold full_regen
```

成功标准：

- LLaDA：超过当前 20/121，目标 30/121 以上。
- Dream：超过当前 54/144，目标 70/144 以上。
- LLaDA `field_parse_success_rate` 明显高于当前 grounded no-gold 诊断结果。
- LLaDA/Dream full-pool no-gold full_regen baseline 补齐，并在 full pool 上比较。
- Field localization top-1 hit rate、precision、recall 明确报告。

### Ablation

如果主实验有提升，再跑轻量 ablation：

| method variant | enabled signals |
| --- | --- |
| schema-only | schema |
| grounding-only | query-value grounding |
| function-only | function compatibility |
| instability-only add-on | schema + grounding + function + instability vs without instability |
| lite-full | schema + grounding + function + instability |

目的：

- 证明收益不是单一硬规则。
- 解释 Dream 和 LLaDA 差异。

### External Smoke

外部数据集不在 v1 必做，但设计上预留：

- 首选 NexusRaven-V2，因为最接近 single-call function repair。
- 其次 WildToolBench 或 tau2-bench 小规模 smoke。
- ToolBench 当前本地数据不完整，只适合 partial mirror setting。

## Tests

新增或扩展单测：

### Parser tests

文件：`tests/test_field_parser.py`

- field table 正常解析。
- full JSON fallback 只提取 requested fields。
- fenced code block JSON 可解析。
- trailing semicolon 被容忍。
- quoted number 可转 integer/number。
- frozen fields 不会被 full JSON fallback 覆盖。

### Localizer tests

新增文件：`tests/test_field_localizer.py`

- missing required field risk 最高。
- invalid type field risk 最高。
- ungrounded value field 被选中。
- grounded value field 不被选中。
- current function 弱于其他 tool 且 margin/grounded-argument 条件满足时触发 function risk。
- current function 不是 top-1 但 margin 不足时不触发 function risk。
- two-proposal value 不一致时产生 instability risk。
- 没有 risk 时返回空选择。

### FieldDiff integration tests

文件：`tests/test_fielddiff.py`

- `fielddiff_lite` 在 schema-valid but ungrounded call 上继续 repair。
- `fielddiff_lite` 在 function risk 高时先进入 function selection。
- risk breakdown 写入 history。
- parser fallback 的 `parse_mode` 写入 history。
- no-gold scoring 不读取 gold。

### Localization analysis tests

新增或扩展 metrics/report 测试：

- 从 gold 和 predicted call 计算 wrong fields。
- 计算 `field_localization_precision`。
- 计算 `field_localization_recall`。
- 计算 `field_localization_top1_hit_rate`。
- localization metrics 只在 report/evaluation 阶段读取 gold，repair 阶段不读取。

## Implementation Order

1. 扩展 parser fallback，并跑 parser 单测。
2. 新增 `field_localizer.py` 和 localizer 单测。
3. 实现 preliminary risk scoring：schema、grounding、conservative function risk。
4. 实现 lightweight DLM instability helper，并用 scripted adapter 单测，不在单测中加载真实模型。
5. 接入 `fielddiff_lite` 方法分支。
6. 增加 risk history、parse mode 和 summary metrics。
7. 新增 full-pool no-gold full_regen configs 和 LLaDA/Dream FieldDiff-Lite configs。
8. 跑 unit tests。
9. 先跑 10-case smoke，再跑 full failure pools。
10. 生成 report、paired analysis 和 localization analysis。

## Risks and Mitigations

### Risk: lexical grounding 太弱

缓解：

- 把 claim 限定为 training-free lightweight localizer。
- 用 ablation 说明 value grounding 是主要 bottleneck。
- 后续 v1.5 可加 embedding/LLM judge，但不放入当前最小实现。

### Risk: parser fallback 把模型错误输出误读为正确字段

缓解：

- fallback 只接受 requested fields。
- frozen fields 永不由 fallback 更新。
- full JSON fallback 记录 parse mode，便于诊断。

### Risk: function ranker 错切 function

缓解：

- function risk 只触发 function selection phase，不直接改 arguments。
- function risk 必须同时满足 top-1 不同、score margin 足够、top function 至少一个
  argument hint 被 prompt 支持。
- 如果 DLM 没有输出可解析 candidate，保持原 state 或回退 schema top function。
- 在 history 记录 function candidates 和 function risk。

### Risk: instability 只是随机噪声

缓解：

- v1 默认用可复现 prompt variants，不依赖高温随机采样。
- instability 只作为 0.5 权重的辅助信号，不覆盖 schema/grounding。
- 单独报告 with/without instability ablation。
- 记录 proposal values 和 parse modes，便于诊断是语义分歧还是 parser failure。

### Risk: no-gold 指标仍然不够强

缓解：

- 论文中把 FieldDiff-Lite 写成 no-gold realism/localization analysis。
- 主 claim 仍放在 validator-localized FieldDiff。
- 如果 LLaDA 无明显提升，结合 parser metrics 和 case diagnosis 写 limitation。

## Acceptance Criteria

设计实现后，至少满足：

- 所有现有 unit tests 通过。
- 新增 parser/localizer/integration tests 通过。
- `fielddiff_lite` 不使用 gold feedback 做 localization 或 scoring。
- `fielddiff_lite` 和现有 `fielddiff_validator_remask` 结果目录分开。
- 输出 report 包含 risk breakdown 相关指标。
- 输出 report 包含 parse mode 分布。
- 输出 report 包含 field localization top-1 hit rate、precision、recall。
- LLaDA/Dream full-pool no-gold full_regen baseline 补齐。
- LLaDA/Dream full failure pool 至少完成一轮正式实验。

## Paper Claim Update

如果实验达到目标，论文可以新增一个方法小节：

> FieldDiff-Lite: Self-Localized Field Denoising.

建议 claim：

> FieldDiff-Lite replaces oracle-localized feedback with a no-gold field risk
> estimator combining schema consistency, query grounding, tool compatibility,
> and lightweight DLM field instability. The risk estimator controls the
> remasking schedule, while the DLM remains responsible for generating repaired
> field values.

中文表述：

> FieldDiff-Lite 不是规则系统生成答案，而是用通用风险信号和轻量 DLM 字段不稳定性
> 决定哪些字段需要重新 mask。最终字段值仍由 DLM denoising 生成，controller 只负责
> localization、freeze/remask 和 schema-safe serialization。

## Related-Work Positioning

FieldDiff-Lite 的论文定位应避免写成“规则修 JSON”。更准确的边界是：

- feedback-based self-correction 依赖外部反馈，但通常做 full regeneration 或自由文本
  retry；
- constrained decoding / DINGO 类方法强调形式约束和 JSON/schema 合法性；
- generic DLM remasking 强调 token/span 级低置信或迭代 refinement；
- FieldDiff-Lite 关注 no-gold field-level error localization，并用 localization 控制
  schema-field denoising schedule。

建议写法：

> Existing feedback-based correction relies on external feedback but often
> regenerates free-form text. Existing DLM constrained decoding enforces formal
> constraints. FieldDiff-Lite instead estimates field-level risk without gold
> feedback and uses it to drive schema-field denoising.
