# ToolRemask Experiments Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the experiments described in `paper/DLM/plan.md` inside `paper/DLM`, using no more than two GPUs.

**Architecture:** Build a self-contained experiment harness under `paper/DLM`. The harness separates tool-call validation, error taxonomy, span selection, repair metrics, dataset preparation, model adapters, experiment runners, and report generation so that local unit tests cover the non-model logic and GPU runs cover the end-to-end BFCL subset.

**Tech Stack:** Python 3.10 via `/ssd1/liaokunpeng/agent-py310-cu/bin/python3`, PyTorch/Transformers for model execution, `bfcl-eval` or BFCL data exports for benchmark data, `jsonschema` for schema validation, shell wrappers with `CUDA_VISIBLE_DEVICES=0,1` for the two-GPU limit.

---

## Hard Requirements

- All created files, downloaded repositories, caches, generated data, logs, and reports must live under `paper/DLM`.
- Python files must be run with `/ssd1/liaokunpeng/agent-py310-cu/bin/python3`.
- GPU commands must set `CUDA_VISIBLE_DEVICES` to at most two IDs, defaulting to `0,1`.
- Experiments must include ToolRemask local repair and at least these baselines: vanilla DLM output, full regeneration/self-correction, random remask, parser/schema remask, and execution-guided remask.
- Results must report JSON validity, schema validity, function-selection accuracy, argument accuracy or F1, executable accuracy, repair success rate, average repair rounds, latency, and destructive edit rate.

## File Structure

- `paper/DLM/src/toolremask/types.py`: dataclasses for tool schemas, tool calls, validation reports, repair spans, and metric summaries.
- `paper/DLM/src/toolremask/validation.py`: JSON parsing, schema checking, gold comparison, execution-feedback classification.
- `paper/DLM/src/toolremask/span_selection.py`: error-aware span policies for parser/schema/function/missing-arg/execution/semantic errors plus random-span baseline.
- `paper/DLM/src/toolremask/metrics.py`: metric accumulation and destructive-edit computation.
- `paper/DLM/src/toolremask/datasets.py`: BFCL subset loader and DLM-ToolRepairBench record writer.
- `paper/DLM/src/toolremask/model_adapters.py`: adapters for offline replay, LLaDA/Dream generation, full regeneration, and local remask infilling.
- `paper/DLM/src/toolremask/repair_loop.py`: repair orchestration shared by all model adapters.
- `paper/DLM/scripts/setup_env.sh`: dependency and cache setup with all caches inside `paper/DLM/cache`.
- `paper/DLM/scripts/fetch_external.sh`: clone or update external BFCL/LLaDA/Dream sources inside `paper/DLM/external`.
- `paper/DLM/scripts/run_unit_tests.sh`: run unit tests with the required Python interpreter.
- `paper/DLM/scripts/run_bfcl_subset.py`: run selected experiments and write JSONL predictions/logs.
- `paper/DLM/scripts/build_report.py`: aggregate metrics and write Markdown/CSV/JSON reports.
- `paper/DLM/configs/experiment_small.json`: two-GPU smoke experiment config.
- `paper/DLM/results/`: all generated experiment outputs.
- `paper/DLM/tests/`: pytest tests for validation, span selection, metrics, dataset conversion, and repair loop behavior.

## Tasks

### Task 1: Baseline Environment and Plan Artifacts

- [ ] Confirm `paper/DLM` only contains project artifacts.
- [ ] Create this implementation plan under `paper/DLM/docs/superpowers/plans`.
- [ ] Add setup scripts that pin cache paths to `paper/DLM/cache`.
- [ ] Verify the scripts do not use `python` or `python3` directly.

### Task 2: Core Data Types and Validation, TDD First

- [ ] Write tests for valid JSON tool calls, malformed JSON, wrong function name, missing required argument, invalid argument type, and semantic/gold mismatch.
- [ ] Run the tests and verify they fail because implementation is missing.
- [ ] Implement `types.py` and `validation.py`.
- [ ] Re-run tests and verify they pass.

### Task 3: Span Selection Policies, TDD First

- [ ] Write tests showing each error type maps to the intended remask span.
- [ ] Write a deterministic random-remask test with a fixed seed.
- [ ] Run the tests and verify they fail because implementation is missing.
- [ ] Implement `span_selection.py`.
- [ ] Re-run tests and verify they pass.

### Task 4: Metrics and Repair Loop, TDD First

- [ ] Write tests for JSON validity, schema validity, function accuracy, argument F1, executable accuracy, repair success rate, average repair rounds, latency aggregation, and destructive edit rate.
- [ ] Write an offline repair-loop test using a fake adapter that repairs a missing argument through local remasking.
- [ ] Run the tests and verify they fail because implementation is missing.
- [ ] Implement `metrics.py`, `model_adapters.py`, and `repair_loop.py`.
- [ ] Re-run tests and verify they pass.

### Task 5: BFCL Subset and Experiment Runner

- [ ] Add BFCL subset loader with a small checked-in fixture so unit tests do not require network access.
- [ ] Add `run_bfcl_subset.py` with modes for `vanilla`, `full_regen`, `random_remask`, `parser_remask`, and `execution_remask`.
- [ ] Ensure every runner sets or validates `CUDA_VISIBLE_DEVICES` has no more than two comma-separated IDs.
- [ ] Run the runner in offline replay mode and write outputs to `paper/DLM/results/smoke`.

### Task 6: External Model/BFCL Integration

- [ ] Fetch external repositories into `paper/DLM/external`.
- [ ] Install or configure dependencies with caches under `paper/DLM/cache`.
- [ ] Run a one-case LLaDA/Dream smoke generation or document the exact blocker with logs in `paper/DLM/results`.
- [ ] Run the BFCL subset experiments for the available DLM model under the two-GPU limit.

### Task 7: Reporting and Completion Audit

- [ ] Aggregate prediction logs into `paper/DLM/results/report/metrics.csv`, `metrics.json`, and `report.md`.
- [ ] Include a method/baseline comparison table and error-type breakdown.
- [ ] Verify no generated artifact is outside `paper/DLM`.
- [ ] Verify all Python commands used the required interpreter.
- [ ] Verify all GPU commands used at most two visible GPUs.
