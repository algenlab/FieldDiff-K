• 我看完系统后，判断是：方法必须优化，而且不是小调参，是 repair 机制本身有几个结构性问题。 当前成功率低，不只是模型能力差，代码路径也在拖后腿。

  低了多少

   模型     我们当前 parser/execution_remask    full_regen    差距
  ━━━━━━━  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  ━━━━━━━━━━━━  ━━━━━━━━━━━
   LLaDA                              10.74%        21.49%    约低一半
  ───────  ──────────────────────────────────  ────────────  ───────────
   Dream                               6.94%        27.78%    约低 4 倍

  但现有结果里也有互补性：LLaDA 有 10 个 case 是 local 成功、full_regen 失败；Dream 有 6 个。这说明方向不是完全没信号。

  主要根因

  1. mask 长度机制不对
     当前 paper/DLM/src/toolremask/text_repair.py:51 按 len(original)//2 放 mask。
     例子：100 只给 1 个 mask，但目标可能是 0.0001；x^2 只给 1 个 mask，但目标是 x**2。这会让 oracle 也失败。

  2. extra arg 无法真正删除
     当前 paper/DLM/src/toolremask/span_selection.py:85 对 extra arg 只 mask value，key 还留着，所以结构上很难修干净。LLaDA failure pool 里有 81 次 extra arg 需要删除。

  3. missing arg 插入是错类型
     当前 paper/DLM/src/toolremask/text_repair.py:46 总是插 "arg":"<mask>"。但缺失参数可能是 number、array、object、boolean。结果 missing-required local repair 基本全挂。

  4. function selection 处理过于破坏性
     当前 paper/DLM/src/toolremask/span_selection.py:29 函数错时会 mask function name 加整个 arguments object。这样经常把本来有用的参数也抹掉。wrong-function 场景下 full_regen
     明显更强。

  5. infill 输出抽取会被 schema 污染
     LLaDA/Dream infill decode 整个 prompt，然后用 extract_last_json_object 找最后一个 JSON：paper/DLM/src/toolremask/llada_adapter.py:115。
     如果 partial 修坏，抽取器会拿到 schema 里的 JSON。统计上 parser_remask 产生 schema-like 输出：
      - LLaDA：32/121
      - Dream：51/144
        这是很大的硬伤。

  6. execution_remask 现在没有真正 execution 信号
     parser 和 execution 指标完全一样，因为现在没有真实 execution environment 反馈，基本还是 validator/gold mismatch feedback。

  7. 评测也有一个风险
     paper/DLM/src/toolremask/datasets.py:138 对 BFCL multi/parallel gold 只取第一个 call。很多 prompt 要多个调用，模型输出第二个合理调用会被算错。优化方法前，应该把 single-
     call repair 和 multi-call repair 分开。

  我建议的优化路线

  优先做 结构化 JSON-path repair，不要继续 raw text span 为主。

  第一阶段，先做 sanity fix：

  - infill 后只从 Partial tool call 区域重建输出，不从整段 prompt 抽最后 JSON。
  - extra arg 用确定性删除，不交给 DLM 猜。
  - missing arg 按 schema 插入 typed slot，例如 number 不加引号，array/object 用对应模板。
  - value mask 给足 budget，或者改成“单独生成 JSON value 后写回 path”。

  第二阶段，重做 oracle upper bound：

  - oracle_remask_v2 只操作最小 JSON path：
      - $.name
      - $.arguments.x
      - delete $.arguments.extra
      - insert $.arguments.missing

  - 如果这个 oracle 仍然打不过 full_regen，说明 DLM 局部 infill 本身不适合这个任务。
  - 如果 oracle 明显涨，说明当前失败主要是工程机制问题。

  第三阶段，做 hybrid policy：

  - json_syntax：formal repair + normalization
  - missing_arg/schema/type/extra：结构化 patch
  - semantic_mismatch：value-only local repair
  - wrong_function：优先 full_regen 或 function classifier，不强行 local remask
  - multi/parallel：先单独评测，不和 single-call 混在一个主表里

  我的建议

  不要现在继续扩大样本。先优化 repair 机制，目标是让：

  1. oracle_remask_v2 明显超过当前 oracle；
  2. parser/local 的 schema_like 输出接近 0；
  3. missing/extra arg 至少能被结构化修复；
  4. edit_locality 真正低于 full_regen；
  5. 再看能不能超过 full_regen。

  如果你同意，我下一步可以按这个路线先实现 oracle_v2 + JSON-path repair core，这是最关键的一步。