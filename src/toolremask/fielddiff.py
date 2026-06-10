from __future__ import annotations

import copy
import json
import random
import time
from typing import Any

from .field_parser import parse_argument_table, parse_function_candidates
from .field_prompt import build_argument_prompt, build_function_prompt
from .field_state import FieldPhase, FieldState, FieldValue, initialize_field_state, masked_field_paths, serialize_field_state, state_dedup_key
from .grounding import grounding_score_for_call, rank_function_candidates, select_grounding_repair_fields
from .model_adapters import ModelAdapter
from .metrics import argument_f1
from .types import ErrorType, RepairResult, ValidationReport
from .validation import validate_tool_call


FIELDDIFF_METHODS = {
    "fielddiff_no_remask",
    "fielddiff_validator_remask",
    "fielddiff_random_remask",
    "fielddiff_exec_remask",
    "fielddiff_k",
}

NOGOLD_GROUNDING_MODES = {"off", "function", "value", "both"}


def run_fielddiff_repair(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    gold: dict[str, Any] | None,
    method: str,
    max_rounds: int,
    execution_error: str | None = None,
    initial_text: str | None = None,
    use_gold_feedback: bool = True,
    nogold_grounding_mode: str = "both",
) -> RepairResult:
    nogold_grounding_mode = _normalize_grounding_mode(nogold_grounding_mode)
    started = time.perf_counter()
    if initial_text is None:
        first = adapter.generate(prompt, schema)
        current = first.text
        latency = first.latency_s
    else:
        current = initial_text
        latency = 0.0
    validation_gold = gold if use_gold_feedback else None
    scoring_gold = gold if use_gold_feedback else None
    report = validate_tool_call(current, schema, gold=validation_gold, execution_error=execution_error)
    state = initialize_field_state(schema, current, feedback=report.feedback)
    history: list[dict[str, Any]] = [
        {
            "round": 0,
            "text": current,
            "error_type": report.error_type.value,
            "cached_initial": initial_text is not None,
        }
    ]
    tracker = _MetricTracker()
    if report.success and (
        use_gold_feedback or not _apply_no_gold_proxy_feedback(state, prompt, schema, report, nogold_grounding_mode)
    ):
        metrics = tracker.summary(successful_round_index=0)
        history.append({"round": 0, "field_metrics": metrics})
        return RepairResult(method, current, current, report, 0, _elapsed(started, latency), history)

    best_text = current
    best_report = report
    rounds_used = 0
    beam = [state]

    for round_index in range(1, max_rounds + 1):
        rounds_used = round_index
        if method == "fielddiff_k":
            beam, result_latency, records = _advance_beam(
                adapter,
                prompt,
                schema,
                beam,
                report,
                top_k=3,
                use_gold_feedback=use_gold_feedback,
                nogold_grounding_mode=nogold_grounding_mode,
            )
            latency += result_latency
            tracker.add_records(records)
            state = beam[0]
        else:
            state, result_latency, record = _advance_state(
                adapter,
                prompt,
                schema,
                state,
                report,
                method,
                round_index,
                use_gold_feedback=use_gold_feedback,
                nogold_grounding_mode=nogold_grounding_mode,
            )
            latency += result_latency
            tracker.add_records([record])
        candidate_text = serialize_field_state(state)
        candidate_report = validate_tool_call(candidate_text, schema, gold=validation_gold, execution_error=execution_error)
        state.feedback = candidate_report.feedback
        history.append(
            _history_round_entry(
                round_index=round_index,
                phase=state.phase.value,
                text=candidate_text,
                latency_s=result_latency,
                error_type=candidate_report.error_type.value,
                field_state=_state_debug(state),
                record_or_records=record if method != "fielddiff_k" else records,
            )
        )
        if _score_candidate(candidate_report, candidate_text, scoring_gold, prompt, schema, use_gold_feedback) >= _score_candidate(
            best_report, best_text, scoring_gold, prompt, schema, use_gold_feedback
        ):
            best_text = candidate_text
            best_report = candidate_report
        if candidate_report.success:
            if not use_gold_feedback and _apply_no_gold_proxy_feedback(
                state, prompt, schema, candidate_report, nogold_grounding_mode
            ):
                report = candidate_report
                continue
            metrics = tracker.summary(successful_round_index=round_index)
            history.append({"round": round_index, "field_metrics": metrics})
            return RepairResult(method, current, candidate_text, candidate_report, round_index, _elapsed(started, latency), history)
        if method == "fielddiff_no_remask":
            break
        _apply_validation_feedback(state, candidate_report)
        report = candidate_report

    metrics = tracker.summary(successful_round_index=None)
    history.append({"round": rounds_used, "field_metrics": metrics})
    return RepairResult(method, current, best_text, best_report, rounds_used, _elapsed(started, latency), history)


def _advance_state(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    method: str,
    round_index: int,
    use_gold_feedback: bool = True,
    nogold_grounding_mode: str = "both",
) -> tuple[FieldState, float, dict[str, Any]]:
    if state.phase == FieldPhase.FUNCTION_SELECTION:
        llm_prompt = build_function_prompt(prompt, schema, state, top_k=3)
        result = adapter.complete(llm_prompt)
        candidates = parse_function_candidates(result.text, schema, top_k=3)
        if not use_gold_feedback and _grounding_allows_function(nogold_grounding_mode):
            candidates = rank_function_candidates(prompt, schema, candidates, top_k=3)
        selected = candidates[0] if candidates else (state.specs.function_names()[0] if state.specs.function_names() else "")
        next_state = _expand_for_function(state, selected)
        next_state.function_candidates = [(name, 1.0 / (index + 1)) for index, name in enumerate(candidates)]
        record = {
            "phase": state.phase.value,
            "raw_completion": result.text,
            "requested_fields": ["name"],
            "parsed_fields": ["name"] if candidates else [],
            "parse_errors": {} if candidates else {"name": "no schema function candidate parsed"},
            "masked_fields": ["name"],
            "frozen_fields": [],
            "function_candidates": candidates,
            "duplicate_of": None,
        }
        return next_state, result.latency_s, record

    requested = _requested_argument_fields(
        state, report, method, round_index, prompt, use_gold_feedback, nogold_grounding_mode
    )
    _mask_only(state, requested)
    llm_prompt = build_argument_prompt(prompt, schema, state)
    result = adapter.complete(llm_prompt)
    parsed, errors = parse_argument_table(result.text, state)
    next_state = copy.deepcopy(state)
    for path, value in parsed.items():
        next_state.fields[path].value = value
        next_state.fields[path].status = "proposed"
        next_state.fields[path].source = "dlm"
        next_state.fields[path].score = 1.0
    record = {
        "phase": state.phase.value,
        "raw_completion": result.text,
        "requested_fields": requested,
        "parsed_fields": sorted(parsed),
        "parse_errors": errors,
        "masked_fields": requested,
        "frozen_fields": [path for path, item in next_state.fields.items() if item.status == "frozen"],
        "function_candidates": [],
        "duplicate_of": None,
    }
    return next_state, result.latency_s, record


def _advance_beam(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    beam: list[FieldState],
    report: ValidationReport,
    top_k: int,
    use_gold_feedback: bool = True,
    nogold_grounding_mode: str = "both",
) -> tuple[list[FieldState], float, list[dict[str, Any]]]:
    children: list[FieldState] = []
    records: list[dict[str, Any]] = []
    latency = 0.0
    seen: dict[str, int] = {}
    for state in beam:
        child, child_latency, record = _advance_state(
            adapter,
            prompt,
            schema,
            state,
            report,
            "fielddiff_k",
            state.round_index + 1,
            use_gold_feedback=use_gold_feedback,
            nogold_grounding_mode=nogold_grounding_mode,
        )
        latency += child_latency
        key = state_dedup_key(child)
        duplicate_of = seen.get(key)
        if duplicate_of is None:
            seen[key] = len(children)
            children.append(child)
        record["duplicate_of"] = duplicate_of
        records.append(record)
    children.sort(key=lambda item: state_dedup_key(item))
    return children[:top_k] or beam, latency, records


def _expand_for_function(state: FieldState, function_name: str) -> FieldState:
    function = state.specs.function_for(function_name)
    fields = {}
    if function is not None:
        for path, spec in function.arguments.items():
            has_value = spec.name in state.initial_arguments
            fields[path] = FieldValue(
                path=path,
                value=state.initial_arguments.get(spec.name),
                status="frozen" if has_value else "masked",
                score=1.0 if has_value else 0.0,
                source="initial" if has_value else "controller",
            )
    return FieldState(
        schema=state.schema,
        specs=state.specs,
        phase=FieldPhase.ARGUMENT_REPAIR,
        function_name=function_name,
        fields=fields,
        initial_arguments=state.initial_arguments,
        feedback=state.feedback,
        round_index=state.round_index + 1,
        history=list(state.history),
    )


def _requested_argument_fields(
    state: FieldState,
    report: ValidationReport,
    method: str,
    round_index: int,
    prompt: str = "",
    use_gold_feedback: bool = True,
    nogold_grounding_mode: str = "both",
) -> list[str]:
    masked = masked_field_paths(state)
    if method == "fielddiff_random_remask" and state.fields:
        rng = random.Random(round_index)
        return [rng.choice(sorted(state.fields))]
    if report.error_type == ErrorType.MISSING_REQUIRED_ARG:
        requested = [f"arguments.{name}" for name in report.missing_args if f"arguments.{name}" in state.fields]
        return requested or masked
    if report.error_type in {ErrorType.SCHEMA, ErrorType.SEMANTIC_MISMATCH}:
        names = list(report.invalid_args) + list(report.mismatched_args)
        requested = [f"arguments.{name}" for name in names if f"arguments.{name}" in state.fields]
        for extra in report.extra_args:
            path = f"arguments.{extra}"
            if path in state.fields:
                state.fields[path].value = None
                state.fields[path].status = "invalid"
        return requested or masked
    if not use_gold_feedback and _grounding_allows_value(nogold_grounding_mode):
        requested = select_grounding_repair_fields(prompt, state, report)
        return requested or masked
    return masked


def _mask_only(state: FieldState, requested: list[str]) -> None:
    requested_set = set(requested)
    for path, field_value in state.fields.items():
        if path in requested_set:
            field_value.status = "masked"
        elif field_value.value is not None:
            field_value.status = "frozen"
        else:
            field_value.status = "omitted"


def _apply_validation_feedback(state: FieldState, report: ValidationReport) -> None:
    if report.error_type == ErrorType.FUNCTION_SELECTION:
        state.phase = FieldPhase.FUNCTION_SELECTION
        state.function_name = None
        state.fields = {}
        return
    for path, field_value in state.fields.items():
        arg_name = path.removeprefix("arguments.")
        if arg_name in set(report.missing_args + report.invalid_args + report.mismatched_args):
            field_value.status = "masked"
        elif field_value.value is not None and field_value.status != "invalid":
            field_value.status = "frozen"


def _score_report(report: ValidationReport, text: str, gold: dict[str, Any] | None) -> float:
    score = 4.0 if report.success else 0.0
    score += 1.0 if report.error_type != ErrorType.JSON_SYNTAX else 0.0
    score += 1.0 if report.error_type not in {ErrorType.JSON_SYNTAX, ErrorType.SCHEMA, ErrorType.MISSING_REQUIRED_ARG} else 0.0
    if gold and report.parsed_call:
        score += 1.0 if report.parsed_call.name == gold.get("name") else 0.0
        score += argument_f1(report.parsed_call.arguments, gold.get("arguments", {}))
    return score


def _score_candidate(
    report: ValidationReport,
    text: str,
    gold: dict[str, Any] | None,
    prompt: str,
    schema: dict[str, Any],
    use_gold_feedback: bool,
) -> float:
    score = _score_report(report, text, gold)
    if use_gold_feedback or report.parsed_call is None:
        return score
    return score + grounding_score_for_call(prompt, schema, report.parsed_call.name, report.parsed_call.arguments)


def _apply_no_gold_proxy_feedback(
    state: FieldState,
    prompt: str,
    schema: dict[str, Any],
    report: ValidationReport,
    nogold_grounding_mode: str,
) -> bool:
    if nogold_grounding_mode == "off":
        return False
    if state.phase == FieldPhase.ARGUMENT_REPAIR:
        ranked_functions = (
            rank_function_candidates(prompt, schema, [state.function_name] if state.function_name else [], top_k=3)
            if _grounding_allows_function(nogold_grounding_mode)
            else []
        )
        if ranked_functions and state.function_name and ranked_functions[0] != state.function_name:
            state.phase = FieldPhase.FUNCTION_SELECTION
            state.function_name = None
            state.fields = {}
            state.feedback = "No-gold grounding proxy: selected tool is weakly grounded in the user request."
            return True
        requested = select_grounding_repair_fields(prompt, state, report) if _grounding_allows_value(nogold_grounding_mode) else []
        if requested:
            state.feedback = "No-gold grounding proxy: repair weakly grounded fields: " + ", ".join(requested)
            return True
    return False


def _normalize_grounding_mode(mode: str) -> str:
    normalized = str(mode or "off").strip().lower()
    if normalized not in NOGOLD_GROUNDING_MODES:
        raise ValueError(f"unsupported no-gold grounding mode: {mode}")
    return normalized


def _grounding_allows_function(mode: str) -> bool:
    return mode in {"function", "both"}


def _grounding_allows_value(mode: str) -> bool:
    return mode in {"value", "both"}


def _state_debug(state: FieldState) -> dict[str, Any]:
    return {
        "phase": state.phase.value,
        "function_name": state.function_name,
        "masked_fields": masked_field_paths(state),
        "frozen_fields": [path for path, item in state.fields.items() if item.status == "frozen"],
        "function_candidates": state.function_candidates,
    }


def record_or_records_requested(record_or_records: dict[str, Any] | list[dict[str, Any]]) -> list[str]:
    if isinstance(record_or_records, dict):
        return list(record_or_records.get("requested_fields", []))
    requested: list[str] = []
    for record in record_or_records:
        requested.extend(record.get("requested_fields", []))
    return requested


def _history_round_entry(
    *,
    round_index: int,
    phase: str,
    text: str,
    latency_s: float,
    error_type: str,
    field_state: dict[str, Any],
    record_or_records: dict[str, Any] | list[dict[str, Any]],
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "round": round_index,
        "phase": phase,
        "text": text,
        "latency_s": latency_s,
        "error_type": error_type,
        "requested_fields": record_or_records_requested(record_or_records),
        "field_state": field_state,
    }
    if isinstance(record_or_records, dict):
        entry["raw_completion"] = record_or_records.get("raw_completion", "")
        entry["parsed_fields"] = list(record_or_records.get("parsed_fields", []))
        entry["parse_errors"] = dict(record_or_records.get("parse_errors", {}))
    else:
        entry["records"] = [
            {
                "raw_completion": record.get("raw_completion", ""),
                "requested_fields": list(record.get("requested_fields", [])),
                "parsed_fields": list(record.get("parsed_fields", [])),
                "parse_errors": dict(record.get("parse_errors", {})),
                "duplicate_of": record.get("duplicate_of"),
            }
            for record in record_or_records
        ]
    return entry


class _MetricTracker:
    def __init__(self) -> None:
        self.requested = 0
        self.parsed = 0
        self.rounds = 0
        self.masked_counts: list[int] = []
        self.frozen_counts: list[int] = []
        self.duplicates = 0
        self.candidates = 0

    def add_records(self, records: list[dict[str, Any]]) -> None:
        for record in records:
            requested = len(record.get("requested_fields", []))
            parsed = len(record.get("parsed_fields", []))
            self.requested += requested
            self.parsed += parsed
            self.rounds += 1
            self.masked_counts.append(len(record.get("masked_fields", [])))
            self.frozen_counts.append(len(record.get("frozen_fields", [])))
            self.candidates += 1
            if record.get("duplicate_of") is not None:
                self.duplicates += 1

    def summary(self, successful_round_index: int | None) -> dict[str, Any]:
        return {
            "field_parse_success_rate": round(self.parsed / self.requested, 6) if self.requested else 0.0,
            "avg_masked_fields_per_round": _mean(self.masked_counts),
            "avg_frozen_fields_per_round": _mean(self.frozen_counts),
            "duplicate_state_rate": round(self.duplicates / self.candidates, 6) if self.candidates else 0.0,
            "successful_round_index": successful_round_index,
        }


def _mean(values: list[int]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 6)


def _elapsed(started: float, model_latency: float) -> float:
    wall = time.perf_counter() - started
    return round(max(model_latency, wall), 6)
