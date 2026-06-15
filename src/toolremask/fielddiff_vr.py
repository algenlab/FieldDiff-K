from __future__ import annotations

import copy
from dataclasses import dataclass
import json
import re
from typing import Any

from .field_localizer import FieldRiskWeights, localize_field_risks
from .field_state import FieldState, masked_field_paths, serialize_field_state
from .grounding import grounding_score_for_call
from .model_adapters import ModelAdapter
from .types import ErrorType, ValidationReport
from .validation import validate_tool_call


@dataclass(frozen=True)
class VRCandidate:
    state: FieldState
    mask_set: list[str]
    raw_completion: str
    parsed_fields: list[str]
    parse_mode: str


def reverse_consistency_risks(prompt: str, schema: dict[str, Any], state: FieldState) -> dict[str, float]:
    del schema
    prompt_tokens = _tokens(prompt)
    risks: dict[str, float] = {}
    specs = state.specs.arguments_for(state.function_name)
    for path, field_value in state.fields.items():
        value_tokens = _value_tokens(field_value.value)
        if not value_tokens:
            continue
        support = len(prompt_tokens & value_tokens) / len(value_tokens)
        risk = 1.0 - support if support < 1.0 else 0.0
        spec = specs.get(path)
        if spec is not None and not spec.required:
            hint_tokens = _tokens(spec.name)
            if spec.description:
                hint_tokens.update(_tokens(spec.description))
            if not (prompt_tokens & hint_tokens):
                risk = min(risk, 0.25)
        risks[path] = round(risk, 6)
    return risks


def generate_structured_mask_sets(
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    *,
    max_sets: int = 4,
    max_fields_per_set: int = 3,
) -> list[list[str]]:
    if state.function_name is None:
        return [["name"]]

    risks = localize_field_risks(
        prompt,
        schema,
        state,
        report,
        weights=FieldRiskWeights(instability=0.0),
        include_instability=False,
    )
    reverse_risks = reverse_consistency_risks(prompt, schema, state)
    merged_scores: dict[str, float] = {risk.path: risk.total for risk in risks if risk.path in state.fields or risk.path == "name"}
    for path, value in reverse_risks.items():
        merged_scores[path] = max(merged_scores.get(path, 0.0), value)

    sets: list[list[str]] = []
    ranked_items = [(path, value) for path, value in sorted(merged_scores.items(), key=lambda item: (-item[1], item[0])) if value > 0]
    primary_paths = [path for path, value in ranked_items if value >= 0.5 or _is_required_path(state, path)]
    secondary_paths = [path for path, _ in ranked_items if path not in primary_paths]
    for path in primary_paths:
        if path == "name":
            sets.append(["name"])
        elif path in state.fields:
            sets.append([path])

    if report.error_type == ErrorType.MISSING_REQUIRED_ARG:
        missing = [f"arguments.{name}" for name in report.missing_args if f"arguments.{name}" in state.fields]
        _append_mask_set(sets, missing[:max_fields_per_set])

    if report.error_type in {ErrorType.SCHEMA, ErrorType.SEMANTIC_MISMATCH}:
        names = list(report.invalid_args) + list(report.mismatched_args)
        invalid = [f"arguments.{name}" for name in names if f"arguments.{name}" in state.fields]
        _append_mask_set(sets, invalid[:max_fields_per_set])

    required_related = _required_related_set(state, primary_paths, max_fields_per_set=max_fields_per_set)
    _append_mask_set(sets, required_related)

    for path in secondary_paths:
        if path == "name":
            sets.append(["name"])
        elif path in state.fields:
            sets.append([path])

    currently_masked = masked_field_paths(state)
    _append_mask_set(sets, currently_masked[:max_fields_per_set])

    if not sets and state.fields:
        sets.append([sorted(state.fields)[0]])
    return sets[:max_sets]


def rerank_vr_candidates(
    prompt: str,
    schema: dict[str, Any],
    original_state: FieldState,
    report: ValidationReport,
    candidates: list[FieldState],
    *,
    ar_verifier: ModelAdapter | None = None,
    ar_weight: float = 0.0,
    ar_max_candidates: int = 0,
    candidate_set_weight: float = 0.0,
) -> tuple[FieldState, list[dict[str, Any]]]:
    if not candidates:
        return original_state, []
    scored = []
    for index, candidate in enumerate(candidates):
        text = serialize_field_state(candidate)
        candidate_report = validate_tool_call(text, schema)
        components = _score_components(prompt, schema, original_state, candidate, candidate_report)
        score = (
            3.0 * components["schema"]
            + 2.0 * components["function"]
            + 2.0 * components["grounding"]
            + 1.0 * components["reverse"]
            + 0.5 * components["preservation"]
            - 0.5 * components["residual_risk"]
        )
        scored.append(
            {
                "index": index,
                "base_score": round(score, 6),
                "score": round(score, 6),
                "text": text,
                "error_type": candidate_report.error_type.value,
                "components": {key: round(value, 6) for key, value in components.items()},
            }
        )
    if ar_verifier is not None and ar_weight > 0 and ar_max_candidates > 0:
        _apply_ar_verifier_scores(
            scored,
            prompt=prompt,
            schema=schema,
            ar_verifier=ar_verifier,
            ar_weight=ar_weight,
            ar_max_candidates=ar_max_candidates,
        )
    if candidate_set_weight > 0:
        _apply_candidate_set_scores(scored, candidate_set_weight)
    scored.sort(key=lambda item: (-float(item["score"]), item["index"]))
    return candidates[int(scored[0]["index"])], scored


def parse_ar_verifier_score(text: str) -> float:
    text = str(text or "").strip()
    if not text:
        return 0.0
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict):
        value = payload.get("score", payload.get("rating"))
        if isinstance(value, (int, float)):
            return _clamp_score(float(value))
        if isinstance(value, str):
            parsed = _parse_numeric_score(value)
            if parsed is not None:
                return parsed
    if isinstance(payload, (int, float)):
        return _clamp_score(float(payload))
    parsed = _parse_numeric_score(text)
    return parsed if parsed is not None else 0.0


def update_state_with_candidate(state: FieldState, updates: dict[str, Any], mask_set: list[str]) -> FieldState:
    next_state = copy.deepcopy(state)
    for path in mask_set:
        if path in updates and path in next_state.fields:
            next_state.fields[path].value = updates[path]
            next_state.fields[path].status = "proposed"
            next_state.fields[path].source = "dlm"
            next_state.fields[path].score = 1.0
    return next_state


def _score_components(
    prompt: str,
    schema: dict[str, Any],
    original_state: FieldState,
    candidate: FieldState,
    candidate_report: ValidationReport,
) -> dict[str, float]:
    parsed = candidate_report.parsed_call
    if parsed is None:
        return {"schema": 0.0, "function": 0.0, "grounding": 0.0, "reverse": 0.0, "preservation": 0.0, "residual_risk": 1.0}
    schema_score = 1.0 if candidate_report.error_type not in {ErrorType.JSON_SYNTAX, ErrorType.SCHEMA, ErrorType.MISSING_REQUIRED_ARG} else 0.0
    grounding = grounding_score_for_call(prompt, schema, parsed.name, parsed.arguments)
    reverse = 1.0 - _mean(reverse_consistency_risks(prompt, schema, candidate).values())
    preservation = _field_preservation(original_state, candidate)
    residual = _mean(risk.total for risk in localize_field_risks(prompt, schema, candidate, candidate_report, include_instability=False))
    return {
        "schema": schema_score,
        "function": grounding,
        "grounding": grounding,
        "reverse": max(0.0, reverse),
        "preservation": preservation,
        "residual_risk": min(residual, 1.0),
    }


def _apply_ar_verifier_scores(
    scored: list[dict[str, Any]],
    *,
    prompt: str,
    schema: dict[str, Any],
    ar_verifier: ModelAdapter,
    ar_weight: float,
    ar_max_candidates: int,
) -> None:
    candidate_indices = [
        int(item["index"])
        for item in sorted(scored, key=lambda item: (-float(item["base_score"]), int(item["index"])))[:ar_max_candidates]
    ]
    by_index = {int(item["index"]): item for item in scored}
    for index in candidate_indices:
        item = by_index[index]
        try:
            result = ar_verifier.complete(_build_ar_verifier_prompt(prompt, schema, str(item["text"])))
            ar_score = parse_ar_verifier_score(result.text)
            item["ar_verifier_raw"] = result.text
            item["ar_verifier_latency_s"] = round(result.latency_s, 6)
        except Exception as exc:  # pragma: no cover - defensive fallback for long-running experiments
            ar_score = 0.0
            item["ar_verifier_raw"] = f"ERROR: {type(exc).__name__}: {exc}"
            item["ar_verifier_latency_s"] = 0.0
        item["components"]["ar_verifier"] = round(ar_score, 6)
        item["score"] = round(float(item["base_score"]) + ar_weight * ar_score, 6)


def _apply_candidate_set_scores(scored: list[dict[str, Any]], weight: float) -> None:
    if not scored:
        return
    text_counts: dict[str, int] = {}
    for item in scored:
        key = _canonical_text(str(item.get("text", "")))
        item["_candidate_set_key"] = key
        text_counts[key] = text_counts.get(key, 0) + 1
    total = len(scored)
    for item in scored:
        consensus = text_counts.get(str(item.get("_candidate_set_key", "")), 0) / total
        item["components"]["candidate_set_consensus"] = round(consensus, 6)
        item["score"] = round(float(item["score"]) + weight * consensus, 6)
        item.pop("_candidate_set_key", None)


def _canonical_text(text: str) -> str:
    try:
        return json.dumps(json.loads(text), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except json.JSONDecodeError:
        return text.strip()


def _build_ar_verifier_prompt(prompt: str, schema: dict[str, Any], candidate_text: str) -> str:
    return "\n".join(
        [
            "You are a strict tool-call verifier.",
            "Score whether the candidate tool call correctly satisfies the user request and schema.",
            "Use only the provided user request, tool schema, and candidate tool call.",
            "Return exactly one JSON object: {\"score\": number, \"reason\": \"short\"}.",
            "The score must be between 0 and 1, where 1 means fully correct and 0 means clearly wrong.",
            "User request:",
            prompt,
            "Tool schema:",
            json.dumps(schema, ensure_ascii=False, sort_keys=True),
            "Candidate tool call:",
            candidate_text,
        ]
    )


def _parse_numeric_score(text: str) -> float | None:
    fraction = re.search(r"(-?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", text)
    if fraction:
        numerator = float(fraction.group(1))
        denominator = float(fraction.group(2))
        if denominator:
            return _clamp_score(numerator / denominator)
    match = re.search(r"(?:score|rating)\s*[:=]\s*(-?\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
    if not match:
        match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    value = float(match.group(1) if match.lastindex else match.group(0))
    if 1.0 < value <= 10.0:
        value /= 10.0
    return _clamp_score(value)


def _clamp_score(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 6)


def _field_preservation(original: FieldState, candidate: FieldState) -> float:
    comparable = [path for path, item in original.fields.items() if item.value is not None and path in candidate.fields]
    if not comparable:
        return 1.0
    preserved = sum(1 for path in comparable if candidate.fields[path].value == original.fields[path].value)
    return preserved / len(comparable)


def _required_related_set(state: FieldState, ranked_paths: list[str], *, max_fields_per_set: int) -> list[str]:
    specs = state.specs.arguments_for(state.function_name)
    if not ranked_paths:
        return []
    top_arguments = [path for path in ranked_paths if path in state.fields]
    if not top_arguments:
        return []
    required = sorted(path for path, spec in specs.items() if spec.required and path in state.fields)
    related = sorted(set(required + top_arguments[:1]))
    return related[:max_fields_per_set]


def _is_required_path(state: FieldState, path: str) -> bool:
    spec = state.specs.arguments_for(state.function_name).get(path)
    return bool(spec and spec.required)


def _append_mask_set(mask_sets: list[list[str]], candidate: list[str]) -> None:
    normalized = sorted(dict.fromkeys(path for path in candidate if path))
    if normalized and normalized not in mask_sets:
        mask_sets.append(normalized)


def _mean(values) -> float:
    values = list(values)
    if not values:
        return 0.0
    return sum(float(value) for value in values) / len(values)


def _value_tokens(value: Any) -> set[str]:
    if isinstance(value, dict):
        tokens = set()
        for key, nested in value.items():
            tokens.update(_tokens(str(key)))
            tokens.update(_value_tokens(nested))
        return tokens
    if isinstance(value, list):
        tokens = set()
        for item in value:
            tokens.update(_value_tokens(item))
        return tokens
    if isinstance(value, bool) or value is None:
        return set()
    return _tokens(str(value))


def _tokens(text: str) -> set[str]:
    normalized = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text or ""))
    return {token.lower() for token in re.findall(r"[A-Za-z0-9]+", normalized) if len(token) > 1}
