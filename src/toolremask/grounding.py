from __future__ import annotations

import re
from typing import Any

from .field_state import FieldState, build_field_specs
from .types import ErrorType, ValidationReport


def rank_function_candidates(
    user_prompt: str,
    schema: dict[str, Any],
    candidates: list[str] | None = None,
    top_k: int = 3,
) -> list[str]:
    specs = build_field_specs(schema)
    known = specs.function_names()
    candidate_pool = [name for name in (candidates or []) if name in known]
    for name in known:
        if name not in candidate_pool:
            candidate_pool.append(name)
    prompt_tokens = _tokens(user_prompt)
    original_rank = {name: index for index, name in enumerate(candidates or [])}

    def score(name: str) -> tuple[float, int, str]:
        function = specs.function_for(name)
        schema_tokens = _function_tokens(function)
        overlap = len(prompt_tokens & schema_tokens)
        coverage = overlap / max(len(schema_tokens), 1)
        rank_bonus = 0.05 / (original_rank[name] + 1) if name in original_rank else 0.0
        return (overlap + coverage + rank_bonus, -original_rank.get(name, 10_000), name)

    return sorted(candidate_pool, key=score, reverse=True)[:top_k]


def select_grounding_repair_fields(
    user_prompt: str,
    state: FieldState,
    report: ValidationReport,
    max_fields: int = 2,
) -> list[str]:
    if report.error_type == ErrorType.MISSING_REQUIRED_ARG:
        return [f"arguments.{name}" for name in report.missing_args if f"arguments.{name}" in state.fields][:max_fields]
    if report.error_type == ErrorType.SCHEMA:
        return [f"arguments.{name}" for name in report.invalid_args if f"arguments.{name}" in state.fields][:max_fields]

    prompt_tokens = _tokens(user_prompt)
    ranked: list[tuple[int, float, str]] = []
    for path, field in state.fields.items():
        spec = state.specs.arguments_for(state.function_name).get(path)
        if spec is None:
            continue
        if field.value is None:
            if spec.required:
                ranked.append((3, 0.0, path))
            continue
        value_tokens = _value_tokens(field.value)
        if not value_tokens:
            continue
        overlap = len(prompt_tokens & value_tokens)
        value_coverage = overlap / len(value_tokens)
        if value_coverage == 0.0:
            priority = 2 if spec.required else 1
            ranked.append((priority, _argument_hint_score(prompt_tokens, spec.name, spec.description), path))

    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [path for _, _, path in ranked[:max_fields]]


def grounding_score_for_call(user_prompt: str, schema: dict[str, Any], function_name: str | None, arguments: dict[str, Any]) -> float:
    specs = build_field_specs(schema)
    function_rank = rank_function_candidates(user_prompt, schema, top_k=len(specs.functions))
    if function_name not in function_rank:
        function_score = 0.0
    else:
        function_score = 1.0 - (function_rank.index(function_name) / max(len(function_rank), 1))
    prompt_tokens = _tokens(user_prompt)
    function = specs.function_for(function_name)
    if function is None:
        return function_score
    field_scores = []
    for spec in function.arguments.values():
        if spec.name not in arguments:
            field_scores.append(0.0 if spec.required else 0.5)
            continue
        value_tokens = _value_tokens(arguments.get(spec.name))
        if not value_tokens:
            field_scores.append(0.5)
            continue
        field_scores.append(len(prompt_tokens & value_tokens) / len(value_tokens))
    argument_score = sum(field_scores) / len(field_scores) if field_scores else 0.0
    return round((function_score + argument_score) / 2.0, 6)


def _function_tokens(function: Any) -> set[str]:
    if function is None:
        return set()
    tokens = set(_tokens(function.name))
    if function.description:
        tokens.update(_tokens(function.description))
    for spec in function.arguments.values():
        tokens.update(_tokens(spec.name))
        if spec.description:
            tokens.update(_tokens(spec.description))
    return tokens


def _argument_hint_score(prompt_tokens: set[str], name: str, description: str | None) -> float:
    hints = _tokens(name)
    if description:
        hints.update(_tokens(description))
    if not hints:
        return 0.0
    return len(prompt_tokens & hints) / len(hints)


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
    normalized = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return {token.lower() for token in re.findall(r"[A-Za-z0-9]+", normalized) if len(token) > 1}
