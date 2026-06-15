# FieldDiff-Lite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement `fielddiff_lite`, a no-gold risk-localized FieldDiff method with robust field parsing, schema/grounding/function/instability risk signals, and localized evaluation metrics.

**Architecture:** Keep existing `fielddiff_validator_remask` behavior unchanged. Add a focused `field_localizer.py` module, extend `field_parser.py` with fallback parse modes, wire `fielddiff_lite` into `fielddiff.py`, and surface risk/localization metrics through predictions and reports. The implementation uses fixed weights and generic schema/prompt signals only.

**Tech Stack:** Python 3.10, pytest, existing `toolremask` package, no new runtime dependencies.

---

## File Map

- Modify `src/toolremask/field_parser.py`: return parse metadata, support fenced/full JSON fallback, and loosen primitive coercion.
- Create `src/toolremask/field_localizer.py`: compute fixed-weight `FieldRisk` records and select risky fields.
- Modify `src/toolremask/fielddiff.py`: add `fielddiff_lite`, risk history, parse modes, and lightweight instability helper.
- Modify `src/toolremask/metrics.py`: add offline field-localization precision/recall/top-1 metrics.
- Modify `scripts/run_bfcl_subset.py`: pass optional `fielddiff_lite` config and preserve new row metrics.
- Add configs for FieldDiff-Lite and full-pool no-gold full regeneration.
- Extend tests in `tests/test_field_parser.py`, `tests/test_fielddiff.py`, `tests/test_metrics_and_repair.py`.
- Add `tests/test_field_localizer.py`.

## Task 1: Parser Fallback

- [ ] Add failing tests for fenced JSON, full JSON fallback, quoted numeric coercion, and parse mode.
- [ ] Run `PYTHONPATH=src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests/test_field_parser.py -q` and verify the new tests fail.
- [ ] Implement parser fallback and parse metadata in `field_parser.py`.
- [ ] Run the same parser tests and verify they pass.

## Task 2: Field Localizer

- [ ] Add failing tests in `tests/test_field_localizer.py` for schema risk, grounding risk, conservative function risk, and risk selection.
- [ ] Run `PYTHONPATH=src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests/test_field_localizer.py -q` and verify failure.
- [ ] Implement `src/toolremask/field_localizer.py`.
- [ ] Run localizer tests and verify they pass.

## Task 3: FieldDiff-Lite Integration

- [ ] Add failing integration tests for `fielddiff_lite` risk repair, function relocalization, parse mode history, and no-gold scoring.
- [ ] Run `PYTHONPATH=src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests/test_fielddiff.py -q` and verify failure.
- [ ] Wire `fielddiff_lite` into `fielddiff.py`, including risk breakdown and lightweight two-proposal instability using scripted `complete()` calls.
- [ ] Run fielddiff tests and verify they pass.

## Task 4: Metrics and Configs

- [ ] Add failing metrics tests for field-localization precision, recall, and top-1 hit rate.
- [ ] Run `PYTHONPATH=src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests/test_metrics_and_repair.py -q` and verify failure.
- [ ] Implement localization metrics and create the new configs.
- [ ] Run metrics tests and verify they pass.

## Task 5: Full Verification and Smoke

- [ ] Run all unit tests with `PYTHONPATH=src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q`.
- [ ] Run a 10-case LLaDA FieldDiff-Lite smoke.
- [ ] Run a 10-case Dream FieldDiff-Lite smoke if GPU memory permits.
- [ ] If smoke is clean, start full-pool no-gold full_regen baselines and FieldDiff-Lite experiments.
- [ ] Build reports and summarize results separately from prior experiments.

## Notes

- `paper/DLM` is not a git repository in this workspace, so commit steps are not applicable here.
- No BFCL-specific field, function, or category rules are allowed.
- Gold may only be used for final evaluation/localization analysis, never for `fielddiff_lite` repair-time localization or scoring.
