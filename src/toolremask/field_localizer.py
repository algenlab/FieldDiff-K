from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

from .field_state import FieldState, FunctionSpec
from .types import ErrorType, ValidationReport


@dataclass(frozen=True)
class FieldRiskWeights:
    schema: float = 1.0
    grounding: float = 1.0
    function: float = 0.8
    instability: float = 0.5
    proxy: float = 0.5


@dataclass
class FieldRisk:
    path: str
    total: float
    schema: float = 0.0
    grounding: float = 0.0
    function: float = 0.0
    instability: float = 0.0
    proxy: float = 0.0
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "total": round(self.total, 6),
            "schema": round(self.schema, 6),
            "grounding": round(self.grounding, 6),
            "function": round(self.function, 6),
            "instability": round(self.instability, 6),
            "proxy": round(self.proxy, 6),
            "reasons": list(self.reasons),
        }


def localize_field_risks(
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    *,
    max_fields: int = 2,
    weights: FieldRiskWeights | None = None,
    function_margin: float = 0.2,
    include_instability: bool = True,
    instability_by_path: dict[str, float] | None = None,
) -> list[FieldRisk]:
    del schema, max_fields, include_instability
    weights = weights or FieldRiskWeights()
    instability_by_path = instability_by_path or {}
    prompt_tokens = _tokens(prompt)
    risks: list[FieldRisk] = []

    function_risk = _function_risk(prompt_tokens, state, function_margin)
    if function_risk is not None:
        weighted_function_risk = _weighted(function_risk, weights)
        if weighted_function_risk.total > 0:
            risks.append(weighted_function_risk)

    arguments = state.specs.arguments_for(state.function_name)
    for path, spec in arguments.items():
        field_value = state.fields.get(path)
        raw_value = field_value.value if field_value is not None else None
        schema_score, schema_reasons = _schema_risk(path, spec.name, raw_value, spec.json_type, spec.enum_values, report)
        grounding_score, grounding_reasons = _grounding_risk(prompt_tokens, spec.name, spec.description, raw_value, spec.required)
        instability_score = float(instability_by_path.get(path, 0.0))
        reasons = schema_reasons + grounding_reasons
        if instability_score > 0:
            reasons.append("field_instability")
        risk = FieldRisk(
            path=path,
            total=0.0,
            schema=schema_score,
            grounding=grounding_score,
            instability=instability_score,
            reasons=reasons,
        )
        weighted = _weighted(risk, weights)
        if weighted.total > 0:
            risks.append(weighted)

    risks.sort(key=lambda item: (-item.total, item.path))
    return risks


def select_top_risky_fields(risks: list[FieldRisk], max_fields: int = 2) -> list[str]:
    return [risk.path for risk in risks if risk.total > 0][:max_fields]


def merge_instability_risks(risks: list[FieldRisk], instability_by_path: dict[str, float], weights: FieldRiskWeights | None = None) -> list[FieldRisk]:
    weights = weights or FieldRiskWeights()
    by_path = {risk.path: risk for risk in risks}
    for path, value in instability_by_path.items():
        risk = by_path.get(path)
        if risk is None:
            risk = FieldRisk(path=path, total=0.0)
            by_path[path] = risk
        risk.instability = float(value)
        if value > 0 and "field_instability" not in risk.reasons:
            risk.reasons.append("field_instability")
    merged = [_weighted(risk, weights) for risk in by_path.values()]
    return sorted([risk for risk in merged if risk.total > 0], key=lambda item: (-item.total, item.path))


def _schema_risk(
    path: str,
    name: str,
    value: Any,
    json_type: str,
    enum_values: list[Any] | None,
    report: ValidationReport,
) -> tuple[float, list[str]]:
    reasons: list[str] = []
    if name in report.missing_args:
        reasons.append("missing_required")
    if name in report.invalid_args:
        reasons.append("schema_invalid")
    if report.error_type == ErrorType.SCHEMA and name in report.extra_args:
        reasons.append("schema_extra")
    if value is not None and not _matches_type(value, json_type):
        reasons.append("type_mismatch")
    if enum_values is not None and value is not None and value not in enum_values:
        reasons.append("enum_mismatch")
    return (1.0 if reasons else 0.0), reasons


def _grounding_risk(
    prompt_tokens: set[str],
    name: str,
    description: str | None,
    value: Any,
    required: bool,
    mention_threshold: float = 0.25,
) -> tuple[float, list[str]]:
    if value is None:
        return (0.5, ["required_ungrounded_missing"]) if required else (0.0, [])
    value_tokens = _value_tokens(value)
    if not value_tokens:
        return 0.0, []
    value_support = len(prompt_tokens & value_tokens) / len(value_tokens)
    if value_support > 0:
        return 0.0, []
    hint_tokens = _tokens(name)
    if description:
        hint_tokens.update(_tokens(description))
    field_mention = len(prompt_tokens & hint_tokens) / len(hint_tokens) if hint_tokens else 0.0
    if field_mention >= mention_threshold:
        return 1.0, ["value_not_grounded"]
    if required:
        return 0.5, ["required_value_not_grounded"]
    return 0.0, []


def _function_risk(prompt_tokens: set[str], state: FieldState, margin: float) -> FieldRisk | None:
    current = state.function_name
    if current is None:
        return None
    scores = [(function.name, _function_score(prompt_tokens, function), function) for function in state.specs.functions]
    if not scores:
        return None
    scores.sort(key=lambda item: (item[1], item[0]), reverse=True)
    top_name, top_score, top_function = scores[0]
    current_score = next((score for name, score, _ in scores if name == current), 0.0)
    if top_name == current:
        return None
    if top_score - current_score <= margin:
        return None
    if not _has_grounded_argument_hint(prompt_tokens, top_function):
        return None
    return FieldRisk(path="name", total=0.0, function=1.0, reasons=["function_relocalize"])


def _function_score(prompt_tokens: set[str], function: FunctionSpec) -> float:
    function_tokens = _tokens(function.name)
    if function.description:
        function_tokens.update(_tokens(function.description))
    for spec in function.arguments.values():
        function_tokens.update(_tokens(spec.name))
        if spec.description:
            function_tokens.update(_tokens(spec.description))
    if not function_tokens:
        return 0.0
    overlap = len(prompt_tokens & function_tokens)
    return overlap + (overlap / len(function_tokens))


def _has_grounded_argument_hint(prompt_tokens: set[str], function: FunctionSpec) -> bool:
    for spec in function.arguments.values():
        hint_tokens = _tokens(spec.name)
        if spec.description:
            hint_tokens.update(_tokens(spec.description))
        if prompt_tokens & hint_tokens:
            return True
    return False


def _weighted(risk: FieldRisk, weights: FieldRiskWeights) -> FieldRisk:
    total = (
        weights.schema * risk.schema
        + weights.grounding * risk.grounding
        + weights.function * risk.function
        + weights.instability * risk.instability
        + weights.proxy * risk.proxy
    )
    return FieldRisk(
        path=risk.path,
        total=total,
        schema=risk.schema,
        grounding=risk.grounding,
        function=risk.function,
        instability=risk.instability,
        proxy=risk.proxy,
        reasons=list(dict.fromkeys(risk.reasons)),
    )


def _matches_type(value: Any, json_type: str) -> bool:
    if json_type == "string":
        return isinstance(value, str)
    if json_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if json_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if json_type == "boolean":
        return isinstance(value, bool)
    if json_type == "array":
        return isinstance(value, list)
    if json_type == "object":
        return isinstance(value, dict)
    return True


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
