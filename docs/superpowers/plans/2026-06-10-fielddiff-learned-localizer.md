# FieldDiff Learned Localizer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a no-gold learned field localizer that predicts suspicious tool-call fields and drives FieldDiff remasking without using gold feedback at test time.

**Architecture:** Build an offline field-level training set from existing failure pools by comparing initial calls with gold calls. Train a small interpretable logistic localizer over generic prompt/schema/call features, load it from JSON at inference, and expose a new `fielddiff_learned` method that shares the existing FieldDiff repair loop and metrics.

**Tech Stack:** Python standard library only for the model, existing `toolremask` modules, JSONL/JSON artifacts, pytest.

---

### Task 1: Learned Localizer Module

**Files:**
- Create: `paper/DLM/src/toolremask/learned_localizer.py`
- Test: `paper/DLM/tests/test_learned_localizer.py`

- [ ] Define `FieldTrainingExample`, feature extraction, logistic scoring, JSON save/load.
- [ ] Features must be dataset-generic: field path tokens, function/schema text overlap, prompt/value overlap, schema validity hints, required/missing/type/enum indicators, current function rank hint, and Lite risk scores.
- [ ] Labels come from `wrong_field_paths(initial_call, gold_call)` only during training/evaluation, never during repair inference.
- [ ] Unit tests cover feature extraction, model training, save/load, and top-k field selection.

### Task 2: Training Data Script

**Files:**
- Create: `paper/DLM/scripts/train_field_localizer.py`

- [ ] Load one or more JSONL case files.
- [ ] Read initial calls from metadata key such as `vanilla_output`.
- [ ] Parse initial calls, validate against schema without gold for schema hints, compare with gold for labels.
- [ ] Support category/tool held-out split:
  - `--holdout-mod N`
  - `--holdout-rem R`
  - group key is gold function name by default.
- [ ] Write:
  - `model.json`
  - `train_metrics.json`
  - `eval_predictions.jsonl`

### Task 3: FieldDiff Integration

**Files:**
- Modify: `paper/DLM/src/toolremask/fielddiff.py`
- Modify: `paper/DLM/src/toolremask/report.py`
- Modify: `paper/DLM/scripts/run_bfcl_subset.py`
- Add configs under `paper/DLM/configs/`

- [ ] Add method name `fielddiff_learned`.
- [ ] Add config block `fielddiff_learned` with `model_path`, `max_risk_fields`, and optional `lite_fallback`.
- [ ] In no-gold argument repair, select risky fields with the learned model. If no model score is available and fallback is enabled, use existing Lite localizer.
- [ ] Record `learned_risk_breakdown`, `risk_selected_fields`, and aggregate metrics through existing history path.
- [ ] Add report columns for learned localization metrics only if present.

### Task 4: Tests and Verification

**Files:**
- Modify existing tests as needed.

- [ ] Run targeted tests:
  - `PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests/test_learned_localizer.py tests/test_fielddiff.py tests/test_report.py -q`
- [ ] Run full tests:
  - `PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q`

### Task 5: Experiments and Documentation

**Files:**
- Create result directories under `paper/DLM/results/fielddiff_learned_*`
- Create/update: `paper/DLM/results/fielddiff_learned_experiment_summary.md`

- [ ] Train separate localizers for LLaDA and Dream BFCL failure pools.
- [ ] Run BFCL full failure-pool repair:
  - LLaDA `fielddiff_learned` on 121 cases.
  - Dream `fielddiff_learned` on 144 cases.
- [ ] Run NexusRaven smoke using the best BFCL-trained localizer.
- [ ] Compare against no-gold full_regen, FieldDiff-Lite, grounded validator, and validator upper bound where available.
- [ ] Report repair success, localization precision/recall/top1, parse success, risk process metrics, and paired McNemar against FieldDiff-Lite.
