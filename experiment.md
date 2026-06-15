我的判断
  现在最危险的问题不是结果弱，而是审稿人会抓这三点：

  1. 主结果是不是用了 oracle/gold feedback？
  2. failure-pool repair setting 是否 cherry-pick？
  3. FieldDiff 赢 full_regen 是不是只是因为调用更多、反馈更强？

  所以补实验要围绕这三个风险，不要再优先搞 K。

  P0：必须补

  1. full-pool no-gold full_regen baseline

  现在只有 50-case no-gold full_regen：

  - LLaDA：4/50 vs grounded FieldDiff 5/50
  - Dream：5/50 vs grounded FieldDiff 20/50

  但 full pool grounded 是：

  - LLaDA：20/121
  - Dream：54/144

  缺对应的 full-pool no-gold full_regen。这个必须补，否则 full-pool no-gold 表会被质疑 baseline 不对齐。

  要跑：

   model    baseline              cases
  ━━━━━━━  ━━━━━━━━━━━━━━━━━━━━  ━━━━━━━
   LLaDA    no-gold full_regen      121
  ───────  ────────────────────  ───────
   Dream    no-gold full_regen      144

  然后做 paired analysis：full_regen vs grounded FieldDiff-validator。

  2. LLaDA parser fallback + rerun no-gold

  LLaDA 诊断已经很明确：34 个 parse-failed record 里 25 个是 JSON/full tool call 输出，9 个是 value format error。这是低成本高收益点。

  要补：

  - full JSON / tool-call fallback parser
  - fenced code block 解析
  - trailing semicolon 容错
  - 非字符串 value 宽松 coercion
  - rerun LLaDA grounded no-gold full pool
  - 最好 Dream 也 sanity rerun，确认没有副作用

  报告要写成：

   setting                       LLaDA strict parser    LLaDA tolerant parser
  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━━━━━━━━━
   grounded no-gold full pool                 20/121                    ?/121

  如果能涨到 25–30/121，AAAI 可信度会明显提升。

  3. cost-matched full_regen baseline

  审稿人会问：FieldDiff 是不是多轮、多调用才赢？

  你需要一个预算匹配 baseline：

  - full_regen-1：当前 baseline
  - full_regen-3 / retry-3：给 full_regen 同样最多 3 轮、同样 feedback、同样 stopping rule
  - FieldDiff-validator：当前方法

  如果已有 planv3 full_regen 本身就是 multi-round，要在文档里明确它的 rounds/calls/latency；如果不是，就补跑。

  主表最好加：

   method    success    avg_rounds    avg_latency    json_validity    destructive_edit
  ━━━━━━━━  ━━━━━━━━━  ━━━━━━━━━━━━  ━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━━━━

  这样可以挡住“只是花更多 compute”的质疑。

  4. end-to-end BFCL-derived subset accuracy

  现在是 failure-pool repair setting，不能只报 failure pool。需要补一个 end-to-end 视角：

  - 原始 eval subset 总数 N
  - vanilla 成功数 S
  - failure pool 数 F
  - repair 成功数 R
  - final success = S + R

  例如写成：

   model    original cases    vanilla success    failure pool    repair success    final success
  ━━━━━━━  ━━━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━━  ━━━━━━━━━━━━━━━

  这能防止审稿人说你只在失败样本上做局部分析，不知道整体收益。

  P1：强烈建议补
  5. 更真实的 non-oracle feedback setting

  当前 gold-feedback 主结果很强，但会被叫 oracle。no-gold grounded 是防线，但还可以再补一个中间设置：

  - schema-only validator
  - schema + grounding proxy
  - schema + execution proxy，如果有可执行 case
  - schema + heuristic argument consistency

  目的不是必须超过 gold，而是展示 feedback realism 梯度：

   feedback type              LLaDA      Dream
  ━━━━━━━━━━━━━━━━━━━━━━━━  ━━━━━━━━  ━━━━━━━━━
   oracle/gold localized     42/121    102/144
  ────────────────────────  ────────  ─────────
   schema-only                    ?          ?
  ────────────────────────  ────────  ─────────
   grounded proxy            20/121     54/144
  ────────────────────────  ────────  ─────────
   no repair / full_regen         ?          ?

  这张表对 AAAI 很重要，因为它把“oracle upper bound”和“realistic proxy”边界讲清楚。

  6. case study

  至少 3 个 qualitative examples：

  - full_regen 改坏原本正确字段，FieldDiff freeze 后只修错字段；
  - token/local JSON remask 破坏 JSON，FieldDiff 保持 JSON validity；
  - Dream no-gold grounded 发现 schema-valid 但语义不 grounded 的 value，并修正。

  这不是装饰，AAAI 审稿人会用它判断方法是不是“真有机制”。

  P2：有时间再补

  7. FieldDiff 设计 ablation

  可以补小规模 50-case：

  - two-stage name -> arguments vs joint name+arguments
  - freeze validated fields vs remask all fields
  - validator remask vs random remask

  这能进一步证明不是普通 slot filling。但已有 no-remask/validator 对比已经能说明一部分，所以优先级低于 full-pool baseline 和 parser fix。

  不建议现在投入的方向

  - 不要继续主攻 FieldDiff-K。当前 K 和 validator 完全一样，短期很难变成主贡献。
  - 不要直接跑完整 BFCL 官方全量 leaderboard，成本大，而且和 repair paper 的问题定义不完全一致。
  - 不要把 no-gold 包装成主线。Dream 可作为正结果，LLaDA 要写 limitation + diagnosis。

  最小 AAAI 补强包
  我建议按这个顺序做：

  1. full-pool no-gold full_regen baseline。
  2. LLaDA tolerant parser + grounded no-gold full-pool rerun。
  3. cost-matched full_regen retry baseline 或明确现有 full_regen 的调用预算。
  4. end-to-end BFCL-derived subset accuracy 表。
  5. 写 3 个 case study。

  补完这五项，故事会从“有趣但 oracle 风险高”变成“问题定义清楚、主结果强、现实边界诚实、失败诊断充分”的 AAAI 主会可投版本。