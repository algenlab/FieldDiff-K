from __future__ import annotations

import json
import time
from typing import Any

from .model_adapters import ModelAdapter
from .fielddiff import FIELDDIFF_METHODS, run_fielddiff_repair
from .formal_repair import repair_json_tool_call
from .span_selection import select_oracle_spans, select_oracle_spans_v2, select_spans_to_remask, select_spans_to_remask_v2
from .types import ErrorType, RepairResult
from .validation import validate_tool_call


METHOD_POLICIES = {
    "random_remask": "random",
    "parser_remask": "parser",
    "execution_remask": "execution",
    "confidence_remask": "confidence",
}


def run_repair(
    adapter: ModelAdapter,
    prompt: str,
    schema: dict[str, Any],
    gold: dict[str, Any] | None,
    method: str,
    max_rounds: int,
    execution_error: str | None = None,
    initial_text: str | None = None,
    initial_trace: dict[str, Any] | None = None,
    use_gold_feedback: bool = True,
    nogold_grounding_mode: str = "both",
    fielddiff_lite_config: dict[str, Any] | None = None,
    fielddiff_learned_config: dict[str, Any] | None = None,
    fielddiff_vr_config: dict[str, Any] | None = None,
    fielddiff_vr_verifier_adapter: ModelAdapter | None = None,
) -> RepairResult:
    if method in FIELDDIFF_METHODS:
        return run_fielddiff_repair(
            adapter=adapter,
            prompt=prompt,
            schema=schema,
            gold=gold,
            method=method,
            max_rounds=max_rounds,
            execution_error=execution_error,
            initial_text=initial_text,
            use_gold_feedback=use_gold_feedback,
            nogold_grounding_mode=nogold_grounding_mode,
            fielddiff_lite_config=fielddiff_lite_config,
            fielddiff_learned_config=fielddiff_learned_config,
            fielddiff_vr_config=fielddiff_vr_config,
            fielddiff_vr_verifier_adapter=fielddiff_vr_verifier_adapter,
        )

    started = time.perf_counter()
    if initial_text is None:
        first = adapter.generate(prompt, schema)
        current = first.text
        current_trace = first.trace
        latency = first.latency_s
    else:
        current = initial_text
        current_trace = initial_trace or {}
        latency = 0.0
    original = current
    history: list[dict[str, Any]] = [
        {"round": 0, "text": current, "latency_s": latency, "cached_initial": initial_text is not None}
    ]
    validation_gold = gold if use_gold_feedback else None
    if method == "json_repair":
        repaired = repair_json_tool_call(current)
        report = validate_tool_call(repaired, schema, gold=validation_gold, execution_error=execution_error)
        history.append({"round": 0, "text": repaired, "formal_repair": repaired != current, "error_type": report.error_type.value})
        return RepairResult(method, current, repaired, report, 0, _elapsed(started, latency), history)
    report = validate_tool_call(current, schema, gold=validation_gold, execution_error=execution_error)
    if method == "vanilla" or report.success:
        return RepairResult(method, current, current, report, 0, _elapsed(started, latency), history)

    for round_index in range(1, max_rounds + 1):
        used_full_regen = method in {"full_regen", "self_correction"} or (
            method == "hybrid_remask_v2" and report.error_type == ErrorType.FUNCTION_SELECTION
        )
        if used_full_regen:
            result = adapter.full_regenerate(prompt, schema, report.feedback, current)
        else:
            if method == "oracle_remask_v2":
                spans = select_oracle_spans_v2(current, gold or {})
            elif method == "oracle_remask":
                spans = select_oracle_spans(current, gold or {})
            elif method in {"parser_remask_v2", "execution_remask_v2", "hybrid_remask_v2"}:
                policy = "execution" if method == "execution_remask_v2" else "parser"
                spans = select_spans_to_remask_v2(
                    current,
                    report,
                    policy=policy,
                    random_seed=round_index,
                    trace=current_trace,
                    schema=schema,
                )
            else:
                policy = METHOD_POLICIES.get(method, "parser")
                spans = select_spans_to_remask(
                    current,
                    report,
                    policy=policy,
                    random_seed=round_index,
                    trace=current_trace,
                )
            result = adapter.infill(prompt, schema, current, spans, report.feedback)
            history.append({"round": round_index, "spans": [span.__dict__ for span in spans]})

        current = result.text if used_full_regen else _restore_tool_shape(result.text, current)
        current_trace = result.trace
        latency += result.latency_s
        report = validate_tool_call(current, schema, gold=validation_gold)
        history.append({"round": round_index, "text": current, "latency_s": result.latency_s, "error_type": report.error_type.value})
        if report.success:
            return RepairResult(method, original, current, report, round_index, _elapsed(started, latency), history)

    return RepairResult(method, original, current, report, max_rounds, _elapsed(started, latency), history)


def _elapsed(started: float, model_latency: float) -> float:
    wall = time.perf_counter() - started
    return round(max(model_latency, wall), 6)


def _restore_tool_shape(text: str, previous: str) -> str:
    try:
        payload = json.loads(text)
        previous_payload = json.loads(previous)
    except json.JSONDecodeError:
        return text
    if not isinstance(payload, dict) or not isinstance(previous_payload, dict):
        return text
    previous_name = previous_payload.get("name")
    if not isinstance(previous_name, str):
        return text
    if "name" in payload and "arguments" in payload:
        return text
    if "functions" in payload or "parameters" in payload or "properties" in payload:
        return text
    if isinstance(payload.get("arguments"), dict):
        restored = {"name": previous_name, "arguments": payload["arguments"]}
        return json.dumps(restored, ensure_ascii=False, separators=(",", ":"))
    restored = {"name": previous_name, "arguments": payload}
    return json.dumps(restored, ensure_ascii=False, separators=(",", ":"))
