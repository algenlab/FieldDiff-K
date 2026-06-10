# FieldDiff Experiments Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement and run the FieldDiff experiment described in `docs/superpowers/specs/2026-06-09-fielddiff-experiment-detail.md`.

**Architecture:** Add a structured field-state repair path beside the existing token/span repair path. The new path uses two phases: function candidate selection, then argument repair conditioned on the chosen function. It integrates through `repair_loop.py`, reuses existing adapters through a new `complete()` method, and writes the same prediction/metrics/report artifacts as planv3 plus FieldDiff process metrics.

**Tech Stack:** Python 3.10 via `/ssd1/liaokunpeng/agent-py310-cu/bin/python3`, pytest, existing PyTorch/Transformers adapters, JSONL configs/results under `paper/DLM`.

---

## File Structure

- Create `src/toolremask/field_state.py`: schema function/argument specs, two-phase field state, JSON serialization, state dedup keys.
- Create `src/toolremask/field_parser.py`: parse function ranked lists and argument field tables, schema-aware value coercion.
- Create `src/toolremask/field_prompt.py`: build function-selection and argument-repair prompts.
- Create `src/toolremask/fielddiff.py`: FieldDiff loop, K-state search, field schedules, process metric extraction.
- Create `tests/test_field_state.py`: schema extraction, state initialization, serialization.
- Create `tests/test_field_parser.py`: function list parsing and typed argument parsing.
- Create `tests/test_fielddiff.py`: fake-adapter FieldDiff behavior and history/process metrics.
- Modify `src/toolremask/model_adapters.py`: add abstract `complete(prompt)`.
- Modify `src/toolremask/llada_adapter.py`, `dream_adapter.py`, `causal_adapter.py`, `offline_adapter.py`: implement `complete`.
- Modify `src/toolremask/repair_loop.py`: dispatch `fielddiff_*` methods.
- Modify `src/toolremask/metrics.py`: aggregate FieldDiff process metrics from rows/history.
- Modify `scripts/run_bfcl_subset.py`: pass FieldDiff row process metrics into prediction rows.
- Create `configs/experiment_llada_fielddiff_repair_pool.json`.
- Create `configs/experiment_dream_fielddiff_repair_pool.json`.
- Create `configs/experiment_llada_fielddiff_nogold_light.json`.
- Create `configs/experiment_dream_fielddiff_nogold_light.json`.

## Task 1: Field State Core

**Files:**
- Create: `paper/DLM/tests/test_field_state.py`
- Create: `paper/DLM/src/toolremask/field_state.py`

- [ ] **Step 1: Write failing tests**

```python
from toolremask.field_state import (
    FieldPhase,
    build_field_specs,
    initialize_field_state,
    serialize_field_state,
    state_dedup_key,
)

SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {
                    "location": {"type": "string", "description": "city"},
                    "date": {"type": "string"},
                    "units": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "book_flight",
            "parameters": {
                "type": "object",
                "required": ["origin", "destination"],
                "properties": {
                    "origin": {"type": "string"},
                    "destination": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    ]
}

def test_build_field_specs_extracts_function_and_argument_specs():
    specs = build_field_specs(SCHEMA)
    assert [spec.name for spec in specs.functions] == ["get_weather", "book_flight"]
    assert specs.arguments_for("get_weather")["arguments.location"].required is True
    assert specs.arguments_for("get_weather")["arguments.units"].required is False

def test_initialize_wrong_function_enters_function_selection_phase():
    state = initialize_field_state(
        schema=SCHEMA,
        initial_text='{"name":"bad_weather","arguments":{"location":"Tokyo"}}',
        feedback="Predicted function `bad_weather` does not match gold `get_weather`",
    )
    assert state.phase == FieldPhase.FUNCTION_SELECTION
    assert state.function_name is None
    assert state.initial_arguments == {"location": "Tokyo"}

def test_initialize_known_function_enters_argument_repair_phase():
    state = initialize_field_state(
        schema=SCHEMA,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
        feedback="Missing required arguments: date",
    )
    assert state.phase == FieldPhase.ARGUMENT_REPAIR
    assert state.function_name == "get_weather"
    assert "arguments.date" in state.fields

def test_serialize_field_state_uses_programmatic_json_shape():
    state = initialize_field_state(
        schema=SCHEMA,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
        feedback="Missing required arguments: date",
    )
    state.fields["arguments.date"].value = "2026-06-10"
    state.fields["arguments.date"].status = "proposed"
    assert serialize_field_state(state) == '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}'

def test_state_dedup_key_normalizes_equivalent_states():
    first = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo","date":"2026-06-10"}}', "ok")
    second = initialize_field_state(SCHEMA, '{"arguments":{"date":"2026-06-10","location":"Tokyo"},"name":"get_weather"}', "ok")
    assert state_dedup_key(first) == state_dedup_key(second)
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests/test_field_state.py -q
```

Expected: fail with `ModuleNotFoundError: No module named 'toolremask.field_state'`.

- [ ] **Step 3: Implement minimal field state core**

Implement dataclasses `FieldPhase`, `ArgumentSpec`, `FunctionSpec`, `SchemaFieldSpecs`, `FieldValue`, `FieldState`, plus `build_field_specs`, `initialize_field_state`, `serialize_field_state`, and `state_dedup_key`.

- [ ] **Step 4: Run tests and verify GREEN**

Run the same pytest command. Expected: 5 passed.

## Task 2: Field Parser and Prompt Builder

**Files:**
- Create: `paper/DLM/tests/test_field_parser.py`
- Create: `paper/DLM/src/toolremask/field_parser.py`
- Create: `paper/DLM/src/toolremask/field_prompt.py`

- [ ] **Step 1: Write failing tests**

```python
from toolremask.field_parser import parse_argument_table, parse_function_candidates
from toolremask.field_prompt import build_argument_prompt, build_function_prompt
from toolremask.field_state import initialize_field_state

SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date", "days"],
                "properties": {
                    "location": {"type": "string"},
                    "date": {"type": "string"},
                    "days": {"type": "integer"},
                    "alerts": {"type": "boolean"},
                    "coords": {"type": "array"},
                },
            },
        },
        {"name": "book_flight", "parameters": {"type": "object", "properties": {}}},
    ]
}

def test_parse_function_candidates_keeps_schema_names_only():
    names = parse_function_candidates("1. function = bad\n2. function = get_weather\n3. book_flight", SCHEMA, top_k=3)
    assert names == ["get_weather", "book_flight"]

def test_parse_argument_table_coerces_typed_values():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    parsed, errors = parse_argument_table(
        "arguments.date = 2026-06-10\narguments.days = 3\narguments.alerts = true\narguments.coords = [35.6, 139.7]",
        state,
    )
    assert parsed["arguments.date"] == "2026-06-10"
    assert parsed["arguments.days"] == 3
    assert parsed["arguments.alerts"] is True
    assert parsed["arguments.coords"] == [35.6, 139.7]
    assert errors == {}

def test_parse_argument_table_ignores_unrequested_fields():
    state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing")
    parsed, errors = parse_argument_table("arguments.location = Paris\narguments.date = 2026-06-10", state)
    assert parsed == {"arguments.date": "2026-06-10"}
    assert errors == {}

def test_prompt_builders_separate_function_and_argument_phases():
    function_state = initialize_field_state(SCHEMA, '{"name":"bad","arguments":{"location":"Tokyo"}}', "wrong function")
    function_prompt = build_function_prompt("weather in Tokyo", SCHEMA, function_state, top_k=3)
    assert "Select the top 3 tool names only" in function_prompt
    assert "arguments.location =" not in function_prompt

    argument_state = initialize_field_state(SCHEMA, '{"name":"get_weather","arguments":{"location":"Tokyo"}}', "missing date")
    argument_prompt = build_argument_prompt("weather in Tokyo", SCHEMA, argument_state)
    assert "Selected tool:" in argument_prompt
    assert "arguments.date = ..." in argument_prompt
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests/test_field_parser.py -q
```

Expected: fail because parser/prompt modules are missing.

- [ ] **Step 3: Implement parser and prompt builder**

Implement `parse_function_candidates`, `parse_argument_table`, `build_function_prompt`, and `build_argument_prompt`.

- [ ] **Step 4: Run tests and verify GREEN**

Run the same pytest command. Expected: 4 passed.

## Task 3: Adapter `complete()` Interface

**Files:**
- Modify: `paper/DLM/src/toolremask/model_adapters.py`
- Modify: `paper/DLM/src/toolremask/llada_adapter.py`
- Modify: `paper/DLM/src/toolremask/dream_adapter.py`
- Modify: `paper/DLM/src/toolremask/causal_adapter.py`
- Modify: `paper/DLM/src/toolremask/offline_adapter.py`
- Test: existing tests plus `paper/DLM/tests/test_fielddiff.py`

- [ ] **Step 1: Write failing fake-adapter test in `tests/test_fielddiff.py`**

```python
from toolremask.model_adapters import GenerationResult, ModelAdapter

class ScriptedCompleteAdapter(ModelAdapter):
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return GenerationResult(text=self.outputs.pop(0), latency_s=0.01)

    def generate(self, prompt, schema):
        return self.complete(prompt)

    def full_regenerate(self, prompt, schema, feedback, previous):
        return self.complete(prompt)

    def infill(self, prompt, schema, previous, spans, feedback):
        return self.complete(prompt)

def test_model_adapter_accepts_complete_implementation():
    adapter = ScriptedCompleteAdapter(["arguments.date = 2026-06-10"])
    assert adapter.complete("prompt").text == "arguments.date = 2026-06-10"
```

- [ ] **Step 2: Run test and verify RED**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests/test_fielddiff.py::test_model_adapter_accepts_complete_implementation -q
```

Expected: fail because `ModelAdapter` lacks abstract `complete`.

- [ ] **Step 3: Implement `complete()` in all adapters**

Add abstract `complete`. For LLaDA/Dream/Causal, route existing generation internals through `complete`. For offline replay, return scripted output from `outputs[self.method]`.

- [ ] **Step 4: Run test and adapter-related tests**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests/test_fielddiff.py::test_model_adapter_accepts_complete_implementation paper/DLM/tests/test_causal_adapter.py paper/DLM/tests/test_dream_adapter.py -q
```

Expected: all selected tests pass.

## Task 4: FieldDiff Loop and Repair Integration

**Files:**
- Create: `paper/DLM/src/toolremask/fielddiff.py`
- Modify: `paper/DLM/src/toolremask/repair_loop.py`
- Test: `paper/DLM/tests/test_fielddiff.py`

- [ ] **Step 1: Add failing FieldDiff behavior tests**

```python
from toolremask.fielddiff import run_fielddiff_repair
from toolremask.types import ErrorType

SCHEMA = {
    "functions": [
        {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "required": ["location", "date"],
                "properties": {"location": {"type": "string"}, "date": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        {
            "name": "book_flight",
            "parameters": {
                "type": "object",
                "required": ["origin", "destination"],
                "properties": {"origin": {"type": "string"}, "destination": {"type": "string"}},
                "additionalProperties": False,
            },
        },
    ]
}

def test_fielddiff_uses_function_phase_before_argument_repair():
    adapter = ScriptedCompleteAdapter(["1. function = get_weather", "arguments.date = 2026-06-10"])
    result = run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=3,
        initial_text='{"name":"bad","arguments":{"location":"Tokyo"}}',
    )
    assert result.final_report.success is True
    assert "Select the top" in adapter.prompts[0]
    assert "Selected tool:" in adapter.prompts[1]
    assert result.history[-1]["field_metrics"]["successful_round_index"] == 2

def test_fielddiff_process_metrics_record_parse_and_masks():
    adapter = ScriptedCompleteAdapter(["arguments.date = 2026-06-10"])
    result = run_fielddiff_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=2,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
    )
    metrics = result.history[-1]["field_metrics"]
    assert metrics["field_parse_success_rate"] == 1.0
    assert metrics["avg_masked_fields_per_round"] >= 1.0
    assert metrics["avg_frozen_fields_per_round"] >= 1.0
    assert metrics["duplicate_state_rate"] == 0.0

def test_repair_loop_dispatches_fielddiff_method():
    adapter = ScriptedCompleteAdapter(["arguments.date = 2026-06-10"])
    from toolremask.repair_loop import run_repair
    result = run_repair(
        adapter=adapter,
        prompt="weather in Tokyo on 2026-06-10",
        schema=SCHEMA,
        gold={"name": "get_weather", "arguments": {"location": "Tokyo", "date": "2026-06-10"}},
        method="fielddiff_validator_remask",
        max_rounds=2,
        initial_text='{"name":"get_weather","arguments":{"location":"Tokyo"}}',
    )
    assert result.final_report.error_type == ErrorType.NONE
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests/test_fielddiff.py -q
```

Expected: fail because `fielddiff.py` and dispatch are missing.

- [ ] **Step 3: Implement minimal FieldDiff loop**

Implement `run_fielddiff_repair`, two-phase loop, `fielddiff_no_remask`, `fielddiff_validator_remask`, `fielddiff_random_remask`, `fielddiff_k` with deterministic structured branching and dedup metric.

- [ ] **Step 4: Run tests and verify GREEN**

Run the same pytest command. Expected: all `test_fielddiff.py` tests pass.

## Task 5: Metrics, Configs, and Full Unit Verification

**Files:**
- Modify: `paper/DLM/src/toolremask/metrics.py`
- Modify: `paper/DLM/scripts/run_bfcl_subset.py`
- Create: four `configs/experiment_*fielddiff*.json`
- Test: `paper/DLM/tests/test_metrics_and_repair.py`, `paper/DLM/tests/test_fielddiff.py`

- [ ] **Step 1: Add process metrics test**

Append to `tests/test_metrics_and_repair.py`:

```python
def test_metrics_summary_includes_fielddiff_process_metrics():
    metrics = ExperimentMetrics()
    metrics.rows = [
        {
            "method": "fielddiff_validator_remask",
            "rounds": 1,
            "latency_s": 0.1,
            "json_valid": True,
            "schema_valid": True,
            "function_correct": True,
            "argument_f1": 1.0,
            "executable": True,
            "repair_success": True,
            "destructive_edit_rate": 0.0,
            "partial_correct_field_rate": 0.5,
            "field_preservation_rate": 1.0,
            "edit_locality": 0.1,
            "initial_executable": False,
            "error_type": "none",
            "field_parse_success_rate": 1.0,
            "avg_masked_fields_per_round": 1.0,
            "avg_frozen_fields_per_round": 1.0,
            "duplicate_state_rate": 0.0,
            "successful_round_index": 1,
        }
    ]
    summary = metrics.summary_by_method()["fielddiff_validator_remask"]
    assert summary["field_parse_success_rate"] == 1.0
    assert summary["successful_round_index"] == 1.0
```

- [ ] **Step 2: Run test and verify RED**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests/test_metrics_and_repair.py::test_metrics_summary_includes_fielddiff_process_metrics -q
```

Expected: fail because summary does not aggregate process metrics.

- [ ] **Step 3: Implement metrics and configs**

Aggregate process metrics when present. In `run_bfcl_subset.py`, copy `field_metrics` from the final history entry into each prediction row. Create configs with methods `vanilla`, `full_regen`, `hybrid_remask_v2`, `fielddiff_no_remask`, `fielddiff_validator_remask`, `fielddiff_random_remask`, `fielddiff_k`.

- [ ] **Step 4: Run all unit tests**

Run:

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests -q
```

Expected: all tests pass.

## Task 6: Smoke and Experiment Runs

**Files:**
- Write: `paper/DLM/results/fielddiff_llada_smoke/*`
- Write: `paper/DLM/results/fielddiff_dream_smoke/*`
- Write: full repair pool results if smoke is structurally valid.

- [ ] **Step 1: Run LLaDA smoke**

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_llada_fielddiff_repair_pool.json --output-dir results/fielddiff_llada_smoke --limit-cases 20
```

- [ ] **Step 2: Run Dream smoke**

```bash
cd /ssd1/liaokunpeng
CUDA_VISIBLE_DEVICES=2 HF_HOME=/ssd1/liaokunpeng/paper/DLM/cache/huggingface TMPDIR=/ssd1/liaokunpeng/paper/DLM/cache/tmp PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/run_bfcl_subset.py --project-root paper/DLM --config configs/experiment_dream_fielddiff_repair_pool.json --output-dir results/fielddiff_dream_smoke --limit-cases 20
```

- [ ] **Step 3: Inspect smoke metrics**

Run:

```bash
cd /ssd1/liaokunpeng/paper/DLM
sed -n '1,220p' results/fielddiff_llada_smoke/metrics.json
sed -n '1,220p' results/fielddiff_dream_smoke/metrics.json
```

Expected: results exist and include FieldDiff process metrics. If smoke has systematic parse failure, stop and diagnose before full runs.

- [ ] **Step 4: Run full repair pool if smoke is structurally valid**

Use the commands from the detail spec for LLaDA/Dream full repair pool and reports.

- [ ] **Step 5: Run no-gold lightweight setting**

Run the two `fielddiff_nogold_light` configs with `--limit-cases 50`.

## Task 7: Completion Verification

- [ ] **Step 1: Run full unit verification**

```bash
cd /ssd1/liaokunpeng
PYTHONPATH=paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest paper/DLM/tests -q
```

- [ ] **Step 2: Verify result artifacts**

Check that these files exist:

- `paper/DLM/results/fielddiff_llada_smoke/metrics.json`
- `paper/DLM/results/fielddiff_dream_smoke/metrics.json`
- full repair/report files if smoke advanced to full runs
- no-gold result files if full implementation reached that stage

- [ ] **Step 3: Summarize**

Report implemented files, verification command outputs, experiment outputs, and any blockers. Do not claim success for any run that did not complete.
