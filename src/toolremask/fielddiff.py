from __future__ import annotations

import copy
import json
import random
import time
from typing import Any

from .field_localizer import FieldRisk, FieldRiskWeights, localize_field_risks, merge_instability_risks, select_top_risky_fields
from .field_parser import parse_argument_table_with_metadata, parse_function_candidates
from .field_prompt import build_argument_prompt, build_function_prompt
from .field_state import FieldPhase, FieldState, FieldValue, initialize_field_state, masked_field_paths, serialize_field_state, state_dedup_key
from .fielddiff_vr import generate_structured_mask_sets, rerank_vr_candidates, update_state_with_candidate
from .grounding import grounding_score_for_call, rank_function_candidates, select_grounding_repair_fields
from .learned_localizer import LearnedFieldLocalizer, select_learned_fields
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
    "fielddiff_lite",
    "fielddiff_learned",
    "fielddiff_vr",
    "fielddiff_vr_csa",
    "fielddiff_vr_ar",
}

NOGOLD_GROUNDING_MODES = {"off", "function", "value", "both"}
_LEARNED_MODEL_CACHE: dict[str, LearnedFieldLocalizer] = {}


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
    fielddiff_lite_config: dict[str, Any] | None = None,
    fielddiff_learned_config: dict[str, Any] | None = None,
    fielddiff_vr_config: dict[str, Any] | None = None,
    fielddiff_vr_verifier_adapter: ModelAdapter | None = None,
) -> RepairResult:
    nogold_grounding_mode = _normalize_grounding_mode(nogold_grounding_mode)
    lite_config = _normalize_fielddiff_lite_config(fielddiff_lite_config)
    learned_config = _normalize_fielddiff_learned_config(fielddiff_learned_config)
    vr_config = _normalize_fielddiff_vr_config(fielddiff_vr_config)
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
                use_gold_feedback
                or not _apply_no_gold_feedback(
                    state,
                    prompt,
                    schema,
                    report,
                    nogold_grounding_mode,
                    method=method,
                    fielddiff_lite_config=lite_config,
                    fielddiff_learned_config=learned_config,
                    fielddiff_vr_config=vr_config,
                )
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
                fielddiff_lite_config=lite_config,
                fielddiff_learned_config=learned_config,
                fielddiff_vr_config=vr_config,
                fielddiff_vr_verifier_adapter=fielddiff_vr_verifier_adapter,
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
                fielddiff_lite_config=lite_config,
                fielddiff_learned_config=learned_config,
                fielddiff_vr_config=vr_config,
                fielddiff_vr_verifier_adapter=fielddiff_vr_verifier_adapter,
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
            if not use_gold_feedback and _apply_no_gold_feedback(
                state,
                prompt,
                schema,
                candidate_report,
                nogold_grounding_mode,
                method=method,
                fielddiff_lite_config=lite_config,
                fielddiff_learned_config=learned_config,
                fielddiff_vr_config=vr_config,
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
    fielddiff_lite_config: dict[str, Any] | None = None,
    fielddiff_learned_config: dict[str, Any] | None = None,
    fielddiff_vr_config: dict[str, Any] | None = None,
    fielddiff_vr_verifier_adapter: ModelAdapter | None = None,
) -> tuple[FieldState, float, dict[str, Any]]:
    if state.phase == FieldPhase.FUNCTION_SELECTION:
        return _advance_function_selection(adapter, prompt, schema, state, use_gold_feedback, nogold_grounding_mode)

    risk_breakdown: list[dict[str, Any]] = []
    instability_proposals: dict[str, Any] = {}
    learned_scores: list[dict[str, Any]] = []
    vr_candidates: list[dict[str, Any]] = []
    vr_mask_sets: list[list[str]] = []
    if method == "fielddiff_lite" and not use_gold_feedback:
        requested, risk_breakdown, instability_proposals = _fielddiff_lite_requested_argument_fields(
            adapter,
            prompt,
            schema,
            state,
            report,
            fielddiff_lite_config or _normalize_fielddiff_lite_config(None),
        )
    elif method == "fielddiff_learned" and not use_gold_feedback:
        requested, risk_breakdown, learned_scores = _fielddiff_learned_requested_fields(
            prompt,
            schema,
            state,
            report,
            fielddiff_learned_config or _normalize_fielddiff_learned_config(None),
            fielddiff_lite_config or _normalize_fielddiff_lite_config(None),
        )
        if requested == ["name"]:
            relocalized = copy.deepcopy(state)
            relocalized.phase = FieldPhase.FUNCTION_SELECTION
            relocalized.function_name = None
            relocalized.fields = {}
            next_state, latency_s, record = _advance_function_selection(
                adapter,
                prompt,
                schema,
                relocalized,
                use_gold_feedback,
                nogold_grounding_mode,
            )
            record["risk_breakdown"] = risk_breakdown
            record["risk_selected_fields"] = ["name"]
            record["learned_risk_breakdown"] = learned_scores
            return next_state, latency_s, record
    elif method in {"fielddiff_vr", "fielddiff_vr_csa", "fielddiff_vr_ar"} and not use_gold_feedback:
        return _advance_fielddiff_vr_state(
            adapter,
            prompt,
            schema,
            state,
            report,
            fielddiff_vr_config or _normalize_fielddiff_vr_config(None),
            use_gold_feedback,
            nogold_grounding_mode,
            fielddiff_vr_verifier_adapter if method == "fielddiff_vr_ar" else None,
        )
    else:
        requested = _requested_argument_fields(
            state, report, method, round_index, prompt, use_gold_feedback, nogold_grounding_mode
        )
    _mask_only(state, requested)
    llm_prompt = build_argument_prompt(prompt, schema, state)
    result = adapter.complete(llm_prompt)
    parsed, errors, parse_metadata = parse_argument_table_with_metadata(result.text, state)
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
        "parse_mode": parse_metadata.get("parse_mode", "failed"),
        "masked_fields": requested,
        "frozen_fields": [path for path, item in next_state.fields.items() if item.status == "frozen"],
        "function_candidates": [],
        "risk_breakdown": risk_breakdown,
        "risk_selected_fields": requested if method in {"fielddiff_lite", "fielddiff_learned"} and not use_gold_feedback else [],
        "learned_risk_breakdown": learned_scores,
        "vr_candidates": vr_candidates,
        "vr_mask_sets": vr_mask_sets,
        "instability_proposals": instability_proposals,
        "duplicate_of": None,
    }
    return next_state, result.latency_s, record


def _advance_fielddiff_vr_state(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    config: dict[str, Any],
    use_gold_feedback: bool,
    nogold_grounding_mode: str,
    verifier_adapter: ModelAdapter | None = None,
) -> tuple[FieldState, float, dict[str, Any]]:
    mask_sets = generate_structured_mask_sets(
        prompt,
        schema,
        state,
        report,
        max_sets=config["max_mask_sets"],
        max_fields_per_set=config["max_fields_per_set"],
    )
    if mask_sets and mask_sets[0] == ["name"]:
        next_state, latency_s, record = _advance_function_selection(
            adapter,
            prompt,
            schema,
            state,
            use_gold_feedback,
            nogold_grounding_mode,
        )
        record["risk_selected_fields"] = ["name"]
        record["vr_mask_sets"] = mask_sets
        record["vr_candidates"] = []
        return next_state, latency_s, record

    candidates = []
    candidate_records = []
    latency = 0.0
    for mask_set in mask_sets:
        if not any(path in state.fields for path in mask_set):
            continue
        for _ in range(config["candidates_per_set"]):
            probe_state = copy.deepcopy(state)
            _mask_only(probe_state, mask_set)
            llm_prompt = build_argument_prompt(prompt, schema, probe_state)
            result = adapter.complete(llm_prompt)
            latency += result.latency_s
            parsed, errors, parse_metadata = parse_argument_table_with_metadata(result.text, probe_state)
            next_state = update_state_with_candidate(probe_state, parsed, mask_set)
            candidates.append(next_state)
            candidate_records.append(
                {
                    "mask_set": list(mask_set),
                    "raw_completion": result.text,
                    "parsed_fields": sorted(parsed),
                    "parse_errors": errors,
                    "parse_mode": parse_metadata.get("parse_mode", "failed"),
                }
            )
    ar_config = config["ar_verifier"]
    selected_state, scored = rerank_vr_candidates(
        prompt,
        schema,
        state,
        report,
        candidates,
        ar_verifier=verifier_adapter if ar_config["enabled"] else None,
        ar_weight=ar_config["weight"],
        ar_max_candidates=ar_config["max_candidates"],
        candidate_set_weight=config["candidate_set_weight"],
    )
    latency += sum(float(score.get("ar_verifier_latency_s", 0.0)) for score in scored)
    for rank, score in enumerate(scored):
        score["rank"] = rank + 1
        index = int(score["index"])
        if index < len(candidate_records):
            score.update(candidate_records[index])
    selected_index = int(scored[0]["index"]) if scored else 0
    selected_record = candidate_records[selected_index] if selected_index < len(candidate_records) else {}
    selected_mask_set = list(selected_record.get("mask_set", [])) or (mask_sets[0] if mask_sets else [])
    record = {
        "phase": state.phase.value,
        "raw_completion": selected_record.get("raw_completion", ""),
        "requested_fields": selected_mask_set,
        "parsed_fields": list(selected_record.get("parsed_fields", [])),
        "parse_errors": dict(selected_record.get("parse_errors", {})),
        "parse_mode": selected_record.get("parse_mode", "failed"),
        "masked_fields": selected_mask_set,
        "frozen_fields": [path for path, item in selected_state.fields.items() if item.status == "frozen"],
        "function_candidates": [],
        "risk_breakdown": [],
        "risk_selected_fields": selected_mask_set,
        "vr_mask_sets": mask_sets,
        "vr_candidates": scored,
        "ar_verifier_enabled": bool(ar_config["enabled"] and verifier_adapter is not None),
        "candidate_set_rerank_enabled": bool(config["candidate_set_weight"] > 0),
        "duplicate_of": None,
    }
    return selected_state, latency, record


def _advance_function_selection(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    use_gold_feedback: bool,
    nogold_grounding_mode: str,
) -> tuple[FieldState, float, dict[str, Any]]:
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


def _advance_beam(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    beam: list[FieldState],
    report: ValidationReport,
    top_k: int,
    use_gold_feedback: bool = True,
    nogold_grounding_mode: str = "both",
    fielddiff_lite_config: dict[str, Any] | None = None,
    fielddiff_learned_config: dict[str, Any] | None = None,
    fielddiff_vr_config: dict[str, Any] | None = None,
    fielddiff_vr_verifier_adapter: ModelAdapter | None = None,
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
            fielddiff_lite_config=fielddiff_lite_config,
            fielddiff_learned_config=fielddiff_learned_config,
            fielddiff_vr_config=fielddiff_vr_config,
            fielddiff_vr_verifier_adapter=fielddiff_vr_verifier_adapter,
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


def _apply_no_gold_feedback(
    state: FieldState,
    prompt: str,
    schema: dict[str, Any],
    report: ValidationReport,
    nogold_grounding_mode: str,
    method: str,
    fielddiff_lite_config: dict[str, Any] | None = None,
    fielddiff_learned_config: dict[str, Any] | None = None,
    fielddiff_vr_config: dict[str, Any] | None = None,
) -> bool:
    if method == "fielddiff_lite":
        return _apply_fielddiff_lite_feedback(
            state,
            prompt,
            schema,
            report,
            fielddiff_lite_config or _normalize_fielddiff_lite_config(None),
        )
    if method == "fielddiff_learned":
        return _apply_fielddiff_learned_feedback(
            state,
            prompt,
            schema,
            report,
            fielddiff_learned_config or _normalize_fielddiff_learned_config(None),
            fielddiff_lite_config or _normalize_fielddiff_lite_config(None),
        )
    if method in {"fielddiff_vr", "fielddiff_vr_csa", "fielddiff_vr_ar"}:
        return _apply_fielddiff_vr_feedback(
            state,
            prompt,
            schema,
            report,
            fielddiff_vr_config or _normalize_fielddiff_vr_config(None),
        )
    return _apply_no_gold_proxy_feedback(state, prompt, schema, report, nogold_grounding_mode)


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


def _apply_fielddiff_lite_feedback(
    state: FieldState,
    prompt: str,
    schema: dict[str, Any],
    report: ValidationReport,
    config: dict[str, Any],
) -> bool:
    if state.phase != FieldPhase.ARGUMENT_REPAIR:
        return False
    risks = localize_field_risks(
        prompt,
        schema,
        state,
        report,
        weights=config["weights"],
        function_margin=config["function_margin"],
        include_instability=False,
    )
    if not risks:
        return False
    if risks[0].path == "name":
        state.phase = FieldPhase.FUNCTION_SELECTION
        state.function_name = None
        state.fields = {}
        state.feedback = "FieldDiff-Lite risk localizer: selected tool is high risk."
        return True
    selected = select_top_risky_fields([risk for risk in risks if risk.path != "name"], max_fields=config["max_risk_fields"])
    if not selected:
        return False
    state.feedback = "FieldDiff-Lite risk localizer: repair high-risk fields: " + ", ".join(selected)
    return True


def _fielddiff_lite_requested_argument_fields(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    config: dict[str, Any],
) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
    preliminary = localize_field_risks(
        prompt,
        schema,
        state,
        report,
        weights=config["weights"],
        function_margin=config["function_margin"],
        include_instability=False,
    )
    preliminary = [risk for risk in preliminary if risk.path != "name"]
    if config["enable_instability"] and config["weights"].instability > 0:
        instability, proposals = _estimate_top_field_instability(
            adapter,
            prompt,
            schema,
            state,
            preliminary,
            top_n=config["instability_top_fields"],
        )
    else:
        instability, proposals = {}, {}
    risks = merge_instability_risks(preliminary, instability, weights=config["weights"])
    requested = select_top_risky_fields(risks, max_fields=config["max_risk_fields"])
    return requested or masked_field_paths(state), [risk.to_dict() for risk in risks], proposals


def _apply_fielddiff_learned_feedback(
    state: FieldState,
    prompt: str,
    schema: dict[str, Any],
    report: ValidationReport,
    config: dict[str, Any],
    lite_config: dict[str, Any],
) -> bool:
    if state.phase != FieldPhase.ARGUMENT_REPAIR:
        return False
    model = config.get("model")
    if not isinstance(model, LearnedFieldLocalizer):
        return _apply_fielddiff_lite_feedback(state, prompt, schema, report, lite_config) if config["lite_fallback"] else False
    scores = model.score_state(prompt, schema, state, report)
    selected = select_learned_fields(
        scores,
        max_fields=config["max_risk_fields"],
        threshold=config["threshold"] if config["threshold"] is not None else model.threshold,
    )
    if not selected:
        return _apply_fielddiff_lite_feedback(state, prompt, schema, report, lite_config) if config["lite_fallback"] else False
    if selected[0] == "name":
        state.phase = FieldPhase.FUNCTION_SELECTION
        state.function_name = None
        state.fields = {}
        state.feedback = "FieldDiff-Learned localizer: selected tool is high risk."
        return True
    selected_args = [path for path in selected if path != "name"]
    if not selected_args:
        return False
    state.feedback = "FieldDiff-Learned localizer: repair high-risk fields: " + ", ".join(selected_args)
    return True


def _apply_fielddiff_vr_feedback(
    state: FieldState,
    prompt: str,
    schema: dict[str, Any],
    report: ValidationReport,
    config: dict[str, Any],
) -> bool:
    if state.phase != FieldPhase.ARGUMENT_REPAIR:
        return False
    mask_sets = generate_structured_mask_sets(
        prompt,
        schema,
        state,
        report,
        max_sets=config["max_mask_sets"],
        max_fields_per_set=config["max_fields_per_set"],
    )
    if not mask_sets:
        return False
    if mask_sets[0] == ["name"]:
        state.phase = FieldPhase.FUNCTION_SELECTION
        state.function_name = None
        state.fields = {}
        state.feedback = "FieldDiff-VR localizer: selected tool is high risk."
        return True
    selected = [path for path in mask_sets[0] if path in state.fields]
    if not selected:
        return False
    state.feedback = "FieldDiff-VR localizer: repair high-risk field set: " + ", ".join(selected)
    return True


def _fielddiff_learned_requested_fields(
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    config: dict[str, Any],
    lite_config: dict[str, Any],
) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    model = config.get("model")
    if not isinstance(model, LearnedFieldLocalizer):
        if config["lite_fallback"]:
            requested, risks, _ = _fielddiff_lite_requested_argument_fields(
                _NoopAdapter(),
                prompt,
                schema,
                state,
                report,
                {**lite_config, "enable_instability": False},
            )
            return requested, risks, []
        return masked_field_paths(state), [], []
    scores = model.score_state(prompt, schema, state, report)
    selected = select_learned_fields(
        scores,
        max_fields=config["max_risk_fields"],
        threshold=config["threshold"] if config["threshold"] is not None else model.threshold,
    )
    risk_breakdown = [score.to_dict() for score in scores]
    if selected and selected[0] == "name":
        return ["name"], risk_breakdown, risk_breakdown
    selected_args = [path for path in selected if path != "name"][: config["max_risk_fields"]]
    if selected_args:
        return selected_args, risk_breakdown, risk_breakdown
    if config["lite_fallback"]:
        requested, lite_risks, _ = _fielddiff_lite_requested_argument_fields(
            _NoopAdapter(),
            prompt,
            schema,
            state,
            report,
            {**lite_config, "enable_instability": False},
        )
        return requested, risk_breakdown or lite_risks, risk_breakdown
    return masked_field_paths(state), risk_breakdown, risk_breakdown


def _normalize_fielddiff_lite_config(config: dict[str, Any] | None) -> dict[str, Any]:
    raw = config or {}
    weights = raw.get("weights", {})
    if weights is None:
        weights = {}
    return {
        "max_risk_fields": int(raw.get("max_risk_fields", 2)),
        "enable_instability": bool(raw.get("enable_instability", True)),
        "instability_top_fields": int(raw.get("instability_top_fields", 2)),
        "function_margin": float(raw.get("function_margin", 0.2)),
        "weights": FieldRiskWeights(
            schema=float(weights.get("schema", 1.0)),
            grounding=float(weights.get("grounding", 1.0)),
            function=float(weights.get("function", 0.8)),
            instability=float(weights.get("instability", 0.5)),
            proxy=float(weights.get("proxy", 0.5)),
        ),
    }


def _normalize_fielddiff_learned_config(config: dict[str, Any] | None) -> dict[str, Any]:
    raw = config or {}
    model = raw.get("model")
    model_path = raw.get("model_path")
    if model is None and model_path:
        model = _load_learned_model(str(model_path))
    return {
        "model": model,
        "model_path": str(model_path) if model_path else None,
        "max_risk_fields": int(raw.get("max_risk_fields", 2)),
        "threshold": float(raw["threshold"]) if raw.get("threshold") is not None else None,
        "lite_fallback": bool(raw.get("lite_fallback", True)),
    }


def _normalize_fielddiff_vr_config(config: dict[str, Any] | None) -> dict[str, Any]:
    raw = config or {}
    ar_raw = raw.get("ar_verifier") or {}
    return {
        "max_mask_sets": max(1, int(raw.get("max_mask_sets", 3))),
        "max_fields_per_set": max(1, int(raw.get("max_fields_per_set", 3))),
        "candidates_per_set": max(1, int(raw.get("candidates_per_set", 2))),
        "lite_fallback": bool(raw.get("lite_fallback", True)),
        "candidate_set_weight": float(raw.get("candidate_set_weight", 1.0 if raw.get("candidate_set_rerank", False) else 0.0)),
        "ar_verifier": {
            "enabled": bool(ar_raw.get("enabled", False)),
            "weight": float(ar_raw.get("weight", 2.0)),
            "max_candidates": max(1, int(ar_raw.get("max_candidates", 3))),
        },
    }


def _load_learned_model(model_path: str) -> LearnedFieldLocalizer:
    cached = _LEARNED_MODEL_CACHE.get(model_path)
    if cached is not None:
        return cached
    model = LearnedFieldLocalizer.load(model_path)
    _LEARNED_MODEL_CACHE[model_path] = model
    return model


class _NoopAdapter(ModelAdapter):
    def complete(self, prompt: str):
        raise RuntimeError("noop adapter cannot complete prompts")

    def generate(self, prompt: str, schema: dict[str, Any]):
        raise RuntimeError("noop adapter cannot generate")

    def full_regenerate(self, prompt: str, schema: dict[str, Any], feedback: str, previous: str):
        raise RuntimeError("noop adapter cannot regenerate")

    def infill(self, prompt: str, schema: dict[str, Any], previous: str, spans: list[Any], feedback: str):
        raise RuntimeError("noop adapter cannot infill")


def _estimate_top_field_instability(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    risks: list[FieldRisk],
    top_n: int = 2,
) -> tuple[dict[str, float], dict[str, Any]]:
    instability: dict[str, float] = {}
    proposals: dict[str, Any] = {}
    candidates = [risk for risk in risks if risk.path in state.fields and state.fields[risk.path].value is not None]
    for risk in candidates[:top_n]:
        values: list[Any] = []
        modes: list[str] = []
        raw_outputs: list[str] = []
        for variant in ("canonical", "short"):
            probe_state = copy.deepcopy(state)
            _mask_only(probe_state, [risk.path])
            probe_prompt = build_argument_prompt(prompt, schema, probe_state)
            if variant == "short":
                probe_prompt += "\nReturn the requested field only."
            result = adapter.complete(probe_prompt)
            parsed, _, metadata = parse_argument_table_with_metadata(result.text, probe_state)
            raw_outputs.append(result.text)
            modes.append(str(metadata.get("parse_mode", "failed")))
            if risk.path in parsed:
                values.append(parsed[risk.path])
        if len(values) >= 2:
            normalized = {_normalize_instability_value(value) for value in values[:2]}
            instability[risk.path] = 1.0 if len(normalized) > 1 else 0.0
        proposals[risk.path] = {"values": values, "parse_modes": modes, "raw_outputs": raw_outputs}
    return instability, proposals


def _normalize_instability_value(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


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
        entry["parse_mode"] = record_or_records.get("parse_mode")
        if record_or_records.get("risk_breakdown"):
            entry["risk_breakdown"] = list(record_or_records.get("risk_breakdown", []))
        if record_or_records.get("risk_selected_fields"):
            entry["risk_selected_fields"] = list(record_or_records.get("risk_selected_fields", []))
        if record_or_records.get("learned_risk_breakdown"):
            entry["learned_risk_breakdown"] = list(record_or_records.get("learned_risk_breakdown", []))
        if record_or_records.get("instability_proposals"):
            entry["instability_proposals"] = dict(record_or_records.get("instability_proposals", {}))
        if record_or_records.get("vr_mask_sets"):
            entry["vr_mask_sets"] = list(record_or_records.get("vr_mask_sets", []))
        if record_or_records.get("vr_candidates"):
            entry["vr_candidates"] = list(record_or_records.get("vr_candidates", []))
        if record_or_records.get("ar_verifier_enabled"):
            entry["ar_verifier_enabled"] = True
    else:
        entry["records"] = [
            {
                "raw_completion": record.get("raw_completion", ""),
                "requested_fields": list(record.get("requested_fields", [])),
                "parsed_fields": list(record.get("parsed_fields", [])),
                "parse_errors": dict(record.get("parse_errors", {})),
                "vr_mask_sets": list(record.get("vr_mask_sets", [])),
                "vr_candidates": list(record.get("vr_candidates", [])),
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
        self.risk_selected_counts: list[int] = []
        self.top_field_risks: list[float] = []
        self.risk_triggered = 0
        self.instability_triggered = 0
        self.duplicates = 0
        self.candidates = 0
        self.vr_candidate_counts: list[int] = []
        self.vr_mask_set_counts: list[int] = []
        self.ar_verifier_scored_counts: list[int] = []

    def add_records(self, records: list[dict[str, Any]]) -> None:
        for record in records:
            requested = len(record.get("requested_fields", []))
            parsed = len(record.get("parsed_fields", []))
            self.requested += requested
            self.parsed += parsed
            self.rounds += 1
            self.masked_counts.append(len(record.get("masked_fields", [])))
            self.frozen_counts.append(len(record.get("frozen_fields", [])))
            risk_selected = len(record.get("risk_selected_fields", []))
            self.risk_selected_counts.append(risk_selected)
            if risk_selected:
                self.risk_triggered += 1
            risk_breakdown = record.get("risk_breakdown", [])
            if risk_breakdown:
                self.top_field_risks.append(max(float(item.get("total", 0.0)) for item in risk_breakdown))
                if any(float(item.get("instability", 0.0)) > 0 for item in risk_breakdown):
                    self.instability_triggered += 1
            vr_candidates = record.get("vr_candidates", [])
            vr_mask_sets = record.get("vr_mask_sets", [])
            if isinstance(vr_candidates, list) and vr_candidates:
                self.vr_candidate_counts.append(len(vr_candidates))
                ar_scored = sum(1 for candidate in vr_candidates if candidate.get("ar_verifier_raw") is not None)
                if ar_scored:
                    self.ar_verifier_scored_counts.append(ar_scored)
            if isinstance(vr_mask_sets, list) and vr_mask_sets:
                self.vr_mask_set_counts.append(len(vr_mask_sets))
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
            "avg_risk_selected_fields_per_round": _mean(self.risk_selected_counts),
            "avg_top_field_risk": round(sum(self.top_field_risks) / len(self.top_field_risks), 6) if self.top_field_risks else 0.0,
            "risk_triggered_round_rate": round(self.risk_triggered / self.rounds, 6) if self.rounds else 0.0,
            "instability_triggered_rate": round(self.instability_triggered / self.rounds, 6) if self.rounds else 0.0,
            "avg_vr_candidates_per_round": _mean(self.vr_candidate_counts),
            "avg_vr_mask_sets_per_round": _mean(self.vr_mask_set_counts),
            "avg_ar_verifier_scored_candidates_per_round": _mean(self.ar_verifier_scored_counts),
        }


def _mean(values: list[int]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 6)


def _elapsed(started: float, model_latency: float) -> float:
    wall = time.perf_counter() - started
    return round(max(model_latency, wall), 6)
