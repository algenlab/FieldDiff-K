# ToolRemask DLM Experiment Summary

Date: 2026-06-09

## Scope

This run implements the `paper/DLM/plan.md` ToolRemask experiment harness under the constraint that all artifacts stay in `paper/DLM` and model execution uses at most two visible GPUs.

Models:

- `paper/DLM/models/GSAI-ML__LLaDA-8B-Instruct`
- `paper/DLM/models/Dream-org__Dream-v0-Instruct-7B`
- `paper/DLM/models/Qwen__Qwen3-8B`
- Loaded locally with `trust_remote_code=True`
- Dream runs use a fixed Torch seed in the adapter because Dream's `origin` sampler randomly chooses mask transfer positions even at `temperature=0`.
- Qwen3 runs use `enable_thinking=False` in the chat template so the AR baseline is evaluated on JSON tool calls rather than long `<think>` traces.
- Main GPU runs used `CUDA_VISIBLE_DEVICES=2`, so only one card was visible to the process.

Implemented methods:

- `vanilla`
- DLM repair methods: `full_regen`, `random_remask`, `parser_remask`, `execution_remask`
- AR baseline method: `self_correction`

Implemented metrics:

- JSON validity
- Schema validity
- Function-selection accuracy
- Argument F1
- Executable accuracy
- Repair success rate
- Average repair rounds
- Average latency
- Destructive edit rate

## Main Single-Call BFCL Subset

Dataset:

- `paper/DLM/data/bfcl_v4_singlecall_subset.jsonl`
- 10 BFCL v4 cases
- Categories: `simple_python`, `multiple`
- Output: `paper/DLM/results/llada_bfcl_singlecall`
- Report: `paper/DLM/results/llada_bfcl_singlecall_report/report.md`

Result:

| method | cases | executable_accuracy | repair_success_rate | argument_f1 | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| vanilla | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| full_regen | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| random_remask | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| parser_remask | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| execution_remask | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |

Interpretation:

- The selected simple/multiple single-call cases are too easy for LLaDA-8B-Instruct under this prompt.
- They validate the harness and model path but do not stress ToolRemask because vanilla already succeeds on all cases.

## Mixed BFCL Stress Subset

Dataset:

- `paper/DLM/data/bfcl_v4_real_subset.jsonl`
- 15 BFCL v4 cases
- Categories: `simple_python`, `multiple`, `parallel`
- Output: `paper/DLM/results/llada_bfcl_subset`
- Report: `paper/DLM/results/llada_bfcl_report/report.md`
- Repair bench: `paper/DLM/results/llada_bfcl_subset/dlm_tool_repair_bench.jsonl`

Result:

| method | cases | executable_accuracy | repair_success_rate | argument_f1 | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| vanilla | 15 | 0.666667 | 0.666667 | 0.764444 | 0.000000 |
| full_regen | 15 | 0.666667 | 0.666667 | 0.744444 | 0.033333 |
| random_remask | 15 | 0.666667 | 0.666667 | 0.764444 | 0.000000 |
| parser_remask | 15 | 0.733333 | 0.733333 | 0.820000 | 0.000000 |
| execution_remask | 15 | 0.733333 | 0.733333 | 0.820000 | 0.000000 |

Interpretation:

- Parser/execution-guided local remasking improves executable accuracy from `0.666667` to `0.733333`.
- Full regeneration does not improve executable accuracy and shows a nonzero destructive edit rate.
- The repair bench contains 5 vanilla failures.

Important limitation:

- The current harness validates one JSON tool-call object. BFCL parallel cases are included here as stress cases after normalization to one expected call, not as official multi-call BFCL parallel evaluation.

## Qwen3 AR Baseline

Model:

- `paper/DLM/models/Qwen__Qwen3-8B`
- Configs: `paper/DLM/configs/experiment_qwen_singlecall_subset.json`, `paper/DLM/configs/experiment_qwen_mixed_subset.json`
- Outputs: `paper/DLM/results/qwen3_bfcl_singlecall`, `paper/DLM/results/qwen3_bfcl_subset`
- Reports: `paper/DLM/results/qwen3_bfcl_singlecall_report/report.md`, `paper/DLM/results/qwen3_bfcl_report/report.md`

Single-call result:

| method | cases | executable_accuracy | repair_success_rate | argument_f1 | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| vanilla | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| self_correction | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |

Mixed stress result:

| method | cases | executable_accuracy | repair_success_rate | argument_f1 | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| vanilla | 15 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| self_correction | 15 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |

Interpretation:

- Qwen3-8B solves the current sampled BFCL subsets with the strict JSON prompt once thinking mode is disabled.
- This makes Qwen3 a strong AR baseline, but also shows these sampled subsets are not hard enough to compare modern AR models.
- The DLM-specific signal remains the LLaDA mixed subset: local remasking improves LLaDA over vanilla/full regeneration and avoids destructive edits.

## Dream DLM Baseline

Model:

- `paper/DLM/models/Dream-org__Dream-v0-Instruct-7B`
- Configs: `paper/DLM/configs/experiment_dream_singlecall_subset.json`, `paper/DLM/configs/experiment_dream_mixed_subset.json`
- Outputs: `paper/DLM/results/dream_bfcl_singlecall`, `paper/DLM/results/dream_bfcl_subset`
- Reports: `paper/DLM/results/dream_bfcl_singlecall_report/report.md`, `paper/DLM/results/dream_bfcl_report/report.md`

Single-call result:

| method | cases | executable_accuracy | repair_success_rate | argument_f1 | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| vanilla | 10 | 0.900000 | 0.900000 | 1.000000 | 0.000000 |
| full_regen | 10 | 1.000000 | 1.000000 | 1.000000 | 0.000000 |
| random_remask | 10 | 0.900000 | 0.900000 | 1.000000 | 0.000000 |
| parser_remask | 10 | 0.900000 | 0.900000 | 0.900000 | 0.100000 |
| execution_remask | 10 | 0.900000 | 0.900000 | 0.900000 | 0.100000 |

Mixed stress result:

| method | cases | executable_accuracy | repair_success_rate | argument_f1 | destructive_edit_rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| vanilla | 15 | 0.600000 | 0.600000 | 0.764444 | 0.000000 |
| full_regen | 15 | 0.733333 | 0.733333 | 0.777778 | 0.033333 |
| random_remask | 15 | 0.600000 | 0.600000 | 0.711111 | 0.066667 |
| parser_remask | 15 | 0.666667 | 0.666667 | 0.666667 | 0.133333 |
| execution_remask | 15 | 0.666667 | 0.666667 | 0.666667 | 0.133333 |

Interpretation:

- Dream is harder to repair with the current local infill adapter than LLaDA.
- Parser/execution remasking improves mixed executable accuracy over vanilla from `0.600000` to `0.666667`, but full regeneration reaches `0.733333`.
- Unlike LLaDA, Dream local remasking currently has a nonzero destructive edit rate. This should be reported as a model/adapter limitation rather than hidden.

## Reproduction Commands

Run tests:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests -q
```

Prepare BFCL subsets:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/prepare_bfcl_subset.py --project-root paper/DLM --categories simple_python,multiple --limit-per-category 5 --output data/bfcl_v4_singlecall_subset.jsonl
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/prepare_bfcl_subset.py --project-root paper/DLM --categories simple_python,multiple,parallel --limit-per-category 5 --output data/bfcl_v4_real_subset.jsonl
```

Run LLaDA experiments:

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_bfcl_singlecall_subset.json --output-dir results/llada_bfcl_singlecall
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_bfcl_real_subset.json --output-dir results/llada_bfcl_subset
```

Run Qwen3 AR baseline:

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_qwen_singlecall_subset.json --output-dir results/qwen3_bfcl_singlecall
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_qwen_mixed_subset.json --output-dir results/qwen3_bfcl_subset
```

Run Dream experiments:

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_dream_singlecall_subset.json --output-dir results/dream_bfcl_singlecall
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_dream_mixed_subset.json --output-dir results/dream_bfcl_subset
```

Build reports:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/llada_bfcl_singlecall/predictions.jsonl --output-dir results/llada_bfcl_singlecall_report
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/llada_bfcl_subset/predictions.jsonl --output-dir results/llada_bfcl_report
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/qwen3_bfcl_singlecall/predictions.jsonl --output-dir results/qwen3_bfcl_singlecall_report
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/qwen3_bfcl_subset/predictions.jsonl --output-dir results/qwen3_bfcl_report
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/dream_bfcl_singlecall/predictions.jsonl --output-dir results/dream_bfcl_singlecall_report
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/build_report.py --project-root paper/DLM --predictions results/dream_bfcl_subset/predictions.jsonl --output-dir results/dream_bfcl_report
```
