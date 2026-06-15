from __future__ import annotations

import re
import time
from typing import Any

from .call_list_parser import parse_call_list_field_table
from .call_list_prompt import build_call_list_argument_prompt, build_call_list_generation_prompt
from .call_list_state import (
    CallListState,
    initialize_call_list_state,
    masked_call_list_field_paths,
    serialize_call_list_state,
)
from .call_list_validation import normalize_gold_calls, validate_call_list
from .field_state import FieldValue
from .model_adapters import ModelAdapter
from .types import RepairResult


CALL_LIST_METHODS = {
    "call_list_full_regen",
    "call_list_fielddiff_validator",
    "call_list_fielddiff_lite",
}


def run_call_list_fielddiff_repair(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    gold: dict[str, Any] | list[dict[str, Any]] | None,
    method: str,
    max_rounds: int,
    initial_text: str | None = None,
    use_gold_feedback: bool = True,
) -> RepairResult:
    started = time.perf_counter()
    if initial_text is None:
        first = adapter.complete(build_call_list_generation_prompt(prompt, schema))
        current = first.text
        latency = first.latency_s
    else:
        current = initial_text
        latency = 0.0

    if method == "call_list_full_regen":
        feedback_report = validate_call_list(current, schema, gold=gold if use_gold_feedback else None)
        regenerated = adapter.complete(
            build_call_list_generation_prompt(prompt, schema, feedback=feedback_report.feedback, previous=current)
        )
        latency += regenerated.latency_s
        final_report = validate_call_list(regenerated.text, schema, gold=gold)
        return RepairResult(method, current, regenerated.text, final_report, 1, _elapsed(started, latency), [])

    gold_calls = normalize_gold_calls(gold)
    target_call_count = len(gold_calls) if use_gold_feedback and gold_calls is not None else None
    internal_gold = gold if use_gold_feedback else None
    report = validate_call_list(current, schema, gold=internal_gold)
    state = initialize_call_list_state(
        schema,
        current,
        target_call_count=target_call_count,
        feedback=report.feedback,
    )
    history: list[dict[str, Any]] = [
        {
            "round": 0,
            "text": current,
            "error_type": report.error_type.value,
            "cached_initial": initial_text is not None,
        }
    ]
    pending_no_gold_selected: list[str] = []
    if report.success:
        no_gold_selected = _select_no_gold_fields(prompt, state) if method == "call_list_fielddiff_lite" and not use_gold_feedback else []
        if not no_gold_selected:
            final_report = validate_call_list(current, schema, gold=gold)
            return RepairResult(method, current, current, final_report, 0, _elapsed(started, latency), history)
        _mask_fields(state, no_gold_selected)
        pending_no_gold_selected = no_gold_selected
    else:
        _apply_validation_feedback(state, report)

    rounds_used = 0
    for round_index in range(1, max_rounds + 1):
        rounds_used = round_index
        if method == "call_list_fielddiff_lite" and not use_gold_feedback:
            selected = pending_no_gold_selected or _select_no_gold_fields(prompt, state)
            pending_no_gold_selected = []
            if selected:
                _mask_fields(state, selected)
        else:
            selected = list(masked_call_list_field_paths(state))
        completion = adapter.complete(build_call_list_argument_prompt(prompt, schema, state))
        latency += completion.latency_s
        parsed, errors, metadata = parse_call_list_field_table(completion.text, state)
        for path, value in parsed.items():
            if path.endswith(".name"):
                _set_call_name(state, path, value)
            elif path in state.fields:
                state.fields[path].value = value
                state.fields[path].status = "frozen"
                state.fields[path].source = "model"
        candidate_text = serialize_call_list_state(state)
        report = validate_call_list(candidate_text, schema, gold=internal_gold)
        history.append(
            {
                "round": round_index,
                "text": candidate_text,
                "latency_s": completion.latency_s,
                "error_type": report.error_type.value,
                "raw_completion": completion.text,
                "parsed_fields": sorted(parsed),
                "parse_errors": errors,
                "parse_mode": metadata.get("parse_mode"),
                "risk_selected_fields": selected if method == "call_list_fielddiff_lite" and not use_gold_feedback else [],
                "masked_fields": masked_call_list_field_paths(state),
            }
        )
        if report.success:
            final_report = validate_call_list(candidate_text, schema, gold=gold)
            return RepairResult(method, current, candidate_text, final_report, rounds_used, _elapsed(started, latency), history)
        _apply_validation_feedback(state, report)

    final_text = serialize_call_list_state(state)
    final_report = validate_call_list(final_text, schema, gold=gold)
    return RepairResult(method, current, final_text, final_report, rounds_used, _elapsed(started, latency), history)


def _apply_validation_feedback(state: CallListState, report) -> None:
    paths = list(report.missing_paths) + list(report.invalid_paths) + list(report.mismatched_paths)
    if not paths:
        paths = masked_call_list_field_paths(state)
    _mask_fields(state, paths)


def _mask_fields(state: CallListState, paths: list[str]) -> None:
    for path in paths:
        if path in state.fields:
            state.fields[path].status = "masked"


def _set_call_name(state: CallListState, path: str, value: Any) -> None:
    match = re.match(r"calls\[(\d+)\]\.name$", path)
    if not match:
        return
    index = int(match.group(1))
    if index >= len(state.call_names):
        return
    name = str(value)
    state.call_names[index] = name
    state.fields[path].value = name
    state.fields[path].status = "frozen"
    state.fields[path].source = "model"
    _ensure_argument_fields_for_call(state, index)


def _ensure_argument_fields_for_call(state: CallListState, call_index: int) -> None:
    if call_index >= len(state.call_names):
        return
    call_name = state.call_names[call_index]
    for arg_path in state.specs.arguments_for(call_name):
        path = f"calls[{call_index}].{arg_path}"
        if path not in state.fields:
            state.fields[path] = FieldValue(path=path, status="masked", source="controller")


def _select_no_gold_fields(prompt: str, state: CallListState) -> list[str]:
    prompt_tokens = _tokens(prompt)
    selected: list[str] = []
    for path, field in state.fields.items():
        if field.status != "frozen" or ".arguments." not in path or field.value in (None, ""):
            continue
        value_tokens = _tokens(str(field.value))
        if value_tokens and value_tokens.isdisjoint(prompt_tokens):
            selected.append(path)
    return selected[:2]


def _tokens(text: str) -> set[str]:
    return {token.lower() for token in re.findall(r"[A-Za-z0-9_]+", text)}


def _elapsed(started: float, model_latency: float) -> float:
    return round(max(time.perf_counter() - started, model_latency), 6)
