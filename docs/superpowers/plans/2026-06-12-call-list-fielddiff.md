# Call-List FieldDiff Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a call-list FieldDiff path for parallel/multi-call tool-call repair and run full experiments on BFCL call-list failure pools.

**Architecture:** Keep the existing single-call FieldDiff path unchanged. Add focused call-list modules that represent outputs as `{"calls":[{"name":..., "arguments":...}]}`, validate order-insensitive parallel calls with bipartite matching, and repair fields such as `calls[0].name` and `calls[0].arguments.x`.

**Tech Stack:** Python dataclasses, existing `ModelAdapter` interface, JSON Schema-style tool schemas, pytest, existing BFCL local data.

---

### Task 1: Call-list validation and metrics

**Files:**
- Create: `src/toolremask/call_list_types.py`
- Create: `src/toolremask/call_list_validation.py`
- Create: `src/toolremask/call_list_metrics.py`
- Test: `tests/test_call_list_validation.py`

- [ ] **Step 1: Write failing tests**

Cover valid order-insensitive parallel calls, missing call, wrong argument, duplicate same-function alignment, and malformed JSON.

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests/test_call_list_validation.py -q
```

- [ ] **Step 3: Implement minimal validation**

Support input shapes:

```json
{"calls":[{"name":"fn","arguments":{}}]}
```

and fallback single object:

```json
{"name":"fn","arguments":{}}
```

- [ ] **Step 4: Run tests and verify pass**

### Task 2: Call-list field state and parser

**Files:**
- Create: `src/toolremask/call_list_state.py`
- Create: `src/toolremask/call_list_prompt.py`
- Create: `src/toolremask/call_list_parser.py`
- Test: `tests/test_call_list_state.py`

- [ ] **Step 1: Write failing tests**

Cover initialization from initial call list, serialization, masked/frozen paths, parsing assignment lines, and full JSON fallback.

- [ ] **Step 2: Run tests and verify they fail**

- [ ] **Step 3: Implement state/prompt/parser**

Use paths:

```text
calls[0].name
calls[0].arguments.location
calls[1].name
calls[1].arguments.date
```

- [ ] **Step 4: Run tests and verify pass**

### Task 3: Call-list repair loop

**Files:**
- Create: `src/toolremask/call_list_fielddiff.py`
- Modify: `src/toolremask/repair_loop.py`
- Test: `tests/test_call_list_fielddiff.py`

- [ ] **Step 1: Write failing tests**

Cover validator-localized repair of one argument and no-gold grounding repair on one wrong call field.

- [ ] **Step 2: Run tests and verify they fail**

- [ ] **Step 3: Implement minimal repair loop**

Methods:

```text
call_list_full_regen
call_list_fielddiff_validator
call_list_fielddiff_lite
```

- [ ] **Step 4: Run tests and verify pass**

### Task 4: Dataset builder and runner

**Files:**
- Create: `scripts/prepare_call_list_bfcl_pool.py`
- Create: `scripts/run_call_list_experiment.py`
- Create: `configs/experiment_call_list_bfcl_llada.json`
- Create: `configs/experiment_call_list_bfcl_dream.json`
- Test: `tests/test_call_list_runner_utils.py`

- [ ] **Step 1: Write failing tests**

Cover BFCL parallel answer normalization and case loading.

- [ ] **Step 2: Run tests and verify they fail**

- [ ] **Step 3: Implement builder and runner**

Create BFCL call-list pool from `parallel` and `parallel_multiple`, run methods, write `predictions.jsonl` and `metrics.json`.

- [ ] **Step 4: Run tests and verify pass**

### Task 5: Experiments and summary

**Files:**
- Modify: `results/fielddiff_experiment_summary.md`

- [ ] **Step 1: Run unit tests**

```bash
PYTHONPATH=/ssd1/liaokunpeng:/ssd1/liaokunpeng/paper/DLM/src /ssd1/liaokunpeng/agent-py310-cu/bin/python3 -m pytest tests -q
```

- [ ] **Step 2: Run smoke experiments**

Run 5-case LLaDA and Dream smoke first.

- [ ] **Step 3: Run full BFCL call-list experiments**

Run BFCL parallel + parallel_multiple call-list pool for LLaDA and Dream.

- [ ] **Step 4: Write summary**

Append a clearly separated CallList-FieldDiff section to `results/fielddiff_experiment_summary.md`.
