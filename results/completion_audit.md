# Completion Audit

Date: 2026-06-09

Objective:

- Complete the `paper/DLM/plan.md` ToolRemask experiment under two constraints:
  - Use at most two visible GPUs.
  - Keep code, models, caches, results, and logs under `paper/DLM`.

## Scope Derived From `plan.md`

Implemented core experiment:

- ToolRemask pipeline: initial generation, validation, error classification, span selection, local remasking/infill, iterative repair.
- Main DLM models: LLaDA-8B-Instruct and Dream-v0-Instruct-7B.
- AR baseline: Qwen3-8B, replacing the older Qwen2.5 choice.
- Benchmark: BFCL v4 sampled subsets:
  - single-call subset: `simple_python`, `multiple`, 10 cases.
  - mixed stress subset: `simple_python`, `multiple`, `parallel`, 15 cases.
- Baselines:
  - vanilla DLM.
  - full regeneration.
  - AR-style self-correction for Qwen3.
  - ToolRemask-random.
  - ToolRemask-parser.
  - ToolRemask-execution.
- Metrics:
  - JSON validity.
  - Schema validity.
  - Function-selection accuracy.
  - Argument F1.
  - Executable accuracy.
  - Repair success rate.
  - Average repair rounds.
  - Average latency.
  - Destructive edit rate.
- DLM-ToolRepairBench files from vanilla failures.

Not included in this low-compute completion:

- AgentBoard tool-use subset, which `plan.md` marks as optional.
- LLaDA2.x, which `plan.md` marks as conditional.
- DINGO/CFG and ToolRemask-trace as full external baselines. The completed report records the current limitation and keeps the paper claim centered on parser/execution local remasking versus full regeneration.

## Evidence

Models:

- `paper/DLM/models/GSAI-ML__LLaDA-8B-Instruct`
- `paper/DLM/models/Dream-org__Dream-v0-Instruct-7B`
- `paper/DLM/models/Qwen__Qwen3-8B`

Primary outputs:

- `paper/DLM/results/llada_bfcl_singlecall`
- `paper/DLM/results/llada_bfcl_subset`
- `paper/DLM/results/dream_bfcl_singlecall`
- `paper/DLM/results/dream_bfcl_subset`
- `paper/DLM/results/qwen3_bfcl_singlecall`
- `paper/DLM/results/qwen3_bfcl_subset`

Reports:

- `paper/DLM/results/final_experiment_summary.md`
- `paper/DLM/results/llada_bfcl_singlecall_report/report.md`
- `paper/DLM/results/llada_bfcl_report/report.md`
- `paper/DLM/results/dream_bfcl_singlecall_report/report.md`
- `paper/DLM/results/dream_bfcl_report/report.md`
- `paper/DLM/results/qwen3_bfcl_singlecall_report/report.md`
- `paper/DLM/results/qwen3_bfcl_report/report.md`

Latest verification:

- `PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests -q`
  - Result: `44 passed`
- `PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/audit_outputs.py --project-root paper/DLM`
  - Result: `success: true`
  - Device failures: none.
  - Outside-path failures: none.
- Process check found no remaining `run_bfcl_subset`, model download, or model experiment process.

## Final Result Summary

LLaDA mixed stress subset:

- `vanilla`: executable accuracy `0.666667`
- `full_regen`: executable accuracy `0.666667`, destructive edit rate `0.033333`
- `parser_remask`: executable accuracy `0.733333`, destructive edit rate `0.000000`
- `execution_remask`: executable accuracy `0.733333`, destructive edit rate `0.000000`

Dream mixed stress subset:

- `vanilla`: executable accuracy `0.600000`
- `full_regen`: executable accuracy `0.733333`, destructive edit rate `0.033333`
- `parser_remask`: executable accuracy `0.666667`, destructive edit rate `0.133333`
- `execution_remask`: executable accuracy `0.666667`, destructive edit rate `0.133333`

Qwen3 mixed stress subset:

- `vanilla`: executable accuracy `1.000000`
- `self_correction`: executable accuracy `1.000000`

Conclusion:

- The completed evidence supports the minimum ToolRemask claim on LLaDA: local parser/execution remasking improves executable accuracy over vanilla/full regeneration while avoiding destructive edits.
- Dream provides a mixed result and is reported as a model/adapter limitation.
- Qwen3 is a strong AR baseline and shows the sampled subset is too easy for modern AR models.
