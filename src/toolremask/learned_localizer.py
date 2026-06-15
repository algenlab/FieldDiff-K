from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from .field_localizer import FieldRiskWeights, localize_field_risks
from .field_state import FieldState, build_field_specs, initialize_field_state
from .grounding import rank_function_candidates
from .metrics import wrong_field_paths
from .types import ErrorType, ValidationReport
from .validation import validate_tool_call


MODEL_VERSION = 1
ERROR_TYPES = [item.value for item in ErrorType]


@dataclass
class FieldTrainingExample:
    case_id: str
    path: str
    label: int
    features: dict[str, float]
    group_key: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "path": self.path,
            "label": int(self.label),
            "features": {key: round(float(value), 6) for key, value in sorted(self.features.items())},
            "group_key": self.group_key,
            "metadata": dict(self.metadata),
        }


@dataclass
class LearnedFieldScore:
    path: str
    score: float
    features: dict[str, float]
    reasons: list[str] = field(default_factory=list)

    @property
    def total(self) -> float:
        return self.score

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "total": round(self.score, 6),
            "learned": round(self.score, 6),
            "reasons": list(self.reasons),
            "features": {key: round(float(value), 6) for key, value in sorted(self.features.items())},
        }


@dataclass
class LearnedFieldLocalizer:
    feature_names: list[str]
    weights: dict[str, float]
    bias: float = 0.0
    threshold: float = 0.5
    metadata: dict[str, Any] = field(default_factory=dict)

    def predict_proba(self, features: dict[str, float]) -> float:
        logit = self.bias
        for name in self.feature_names:
            logit += self.weights.get(name, 0.0) * float(features.get(name, 0.0))
        return _sigmoid(logit)

    def score_state(self, prompt: str, schema: dict[str, Any], state: FieldState, report: ValidationReport) -> list[LearnedFieldScore]:
        current_call = _call_from_report_or_state(report, state)
        scores = []
        for path in candidate_paths(state, report):
            features = extract_field_features(prompt, schema, state, report, path, current_call=current_call)
            score = self.predict_proba(features)
            reasons = ["learned_localizer"]
            if score >= self.threshold:
                reasons.append("above_threshold")
            scores.append(LearnedFieldScore(path=path, score=score, features=features, reasons=reasons))
        return sorted(scores, key=lambda item: (-item.score, item.path))

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": MODEL_VERSION,
            "feature_names": list(self.feature_names),
            "weights": {key: round(float(value), 10) for key, value in sorted(self.weights.items())},
            "bias": round(float(self.bias), 10),
            "threshold": round(float(self.threshold), 6),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "LearnedFieldLocalizer":
        if int(payload.get("version", 0)) != MODEL_VERSION:
            raise ValueError(f"unsupported learned localizer model version: {payload.get('version')}")
        return cls(
            feature_names=[str(name) for name in payload.get("feature_names", [])],
            weights={str(key): float(value) for key, value in (payload.get("weights") or {}).items()},
            bias=float(payload.get("bias", 0.0)),
            threshold=float(payload.get("threshold", 0.5)),
            metadata=dict(payload.get("metadata") or {}),
        )

    @classmethod
    def load(cls, path: str | Path) -> "LearnedFieldLocalizer":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def save(self, path: str | Path) -> None:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def train_localizer(
    examples: list[FieldTrainingExample],
    *,
    epochs: int = 200,
    learning_rate: float = 0.15,
    l2: float = 0.001,
    threshold: float | None = None,
    seed: int = 0,
    metadata: dict[str, Any] | None = None,
) -> LearnedFieldLocalizer:
    del seed
    if not examples:
        raise ValueError("cannot train learned field localizer with no examples")
    feature_names = sorted({name for example in examples for name in example.features})
    weights = {name: 0.0 for name in feature_names}
    bias = _logit(_positive_rate(examples))
    positives = sum(example.label for example in examples)
    negatives = len(examples) - positives
    pos_weight = len(examples) / (2 * positives) if positives else 1.0
    neg_weight = len(examples) / (2 * negatives) if negatives else 1.0

    for _ in range(epochs):
        grad_w = {name: 0.0 for name in feature_names}
        grad_b = 0.0
        for example in examples:
            predicted = _sigmoid(bias + sum(weights[name] * example.features.get(name, 0.0) for name in feature_names))
            sample_weight = pos_weight if example.label else neg_weight
            error = (predicted - example.label) * sample_weight
            grad_b += error
            for name in feature_names:
                grad_w[name] += error * float(example.features.get(name, 0.0))
        scale = 1.0 / len(examples)
        bias -= learning_rate * grad_b * scale
        for name in feature_names:
            weights[name] -= learning_rate * ((grad_w[name] * scale) + (l2 * weights[name]))

    model = LearnedFieldLocalizer(
        feature_names=feature_names,
        weights=weights,
        bias=bias,
        threshold=threshold if threshold is not None else choose_threshold(examples, feature_names, weights, bias),
        metadata=metadata or {},
    )
    return model


def build_training_examples_from_case(
    *,
    case_id: str,
    prompt: str,
    schema: dict[str, Any],
    gold: dict[str, Any],
    initial_text: str,
    group_key: str | None = None,
) -> list[FieldTrainingExample]:
    report = validate_tool_call(initial_text, schema)
    state = initialize_field_state(schema, initial_text, feedback=report.feedback)
    current_call = _call_from_report_or_state(report, state)
    if current_call is None:
        return []
    wrong = set(wrong_field_paths(current_call, gold))
    group = group_key or str(gold.get("name") or current_call.get("name") or case_id)
    examples = []
    for path in candidate_paths(state, report):
        examples.append(
            FieldTrainingExample(
                case_id=case_id,
                path=path,
                label=1 if path in wrong else 0,
                features=extract_field_features(prompt, schema, state, report, path, current_call=current_call),
                group_key=group,
                metadata={"error_type": report.error_type.value},
            )
        )
    return examples


def candidate_paths(state: FieldState, report: ValidationReport) -> list[str]:
    paths = []
    if report.parsed_call is not None or state.function_name is not None:
        paths.append("name")
    paths.extend(sorted(state.fields))
    return list(dict.fromkeys(paths))


def extract_field_features(
    prompt: str,
    schema: dict[str, Any],
    state: FieldState,
    report: ValidationReport,
    path: str,
    *,
    current_call: dict[str, Any] | None = None,
) -> dict[str, float]:
    specs = state.specs if state.specs.functions else build_field_specs(schema)
    current_call = current_call or _call_from_report_or_state(report, state) or {}
    current_name = state.function_name or _as_string(current_call.get("name"))
    prompt_tokens = _tokens(prompt)
    features: dict[str, float] = {
        "is_name": 1.0 if path == "name" else 0.0,
        "is_argument": 0.0 if path == "name" else 1.0,
        "function_count_norm": min(len(specs.functions) / 10.0, 1.0),
        "current_function_known": 1.0 if specs.function_for(current_name) is not None else 0.0,
    }
    for error_type in ERROR_TYPES:
        features[f"error_{error_type}"] = 1.0 if report.error_type.value == error_type else 0.0

    ranked = rank_function_candidates(prompt, schema, top_k=max(len(specs.functions), 1))
    if current_name and ranked:
        index = ranked.index(current_name) if current_name in ranked else len(ranked)
        features["current_function_rank_norm"] = index / max(len(ranked) - 1, 1)
        features["current_function_is_top"] = 1.0 if index == 0 else 0.0
    else:
        features["current_function_rank_norm"] = 1.0
        features["current_function_is_top"] = 0.0
    features["function_margin_norm"] = _function_margin_norm(prompt_tokens, schema, current_name)

    lite_risks = {
        risk.path: risk
        for risk in localize_field_risks(
            prompt,
            schema,
            state,
            report,
            weights=FieldRiskWeights(),
            include_instability=False,
        )
    }
    lite = lite_risks.get(path)
    features["lite_total"] = min(float(lite.total) / 2.5, 1.0) if lite else 0.0
    features["lite_schema"] = float(lite.schema) if lite else 0.0
    features["lite_grounding"] = float(lite.grounding) if lite else 0.0
    features["lite_function"] = float(lite.function) if lite else 0.0

    if path == "name":
        function = specs.function_for(current_name)
        features["name_schema_token_overlap"] = _schema_prompt_overlap(prompt_tokens, function)
        return features

    spec = specs.arguments_for(state.function_name).get(path)
    field_value = state.fields.get(path)
    value = field_value.value if field_value is not None else None
    arg_name = path.removeprefix("arguments.")
    features.update(
        {
            "arg_required": 1.0 if spec and spec.required else 0.0,
            "arg_missing": 1.0 if value is None else 0.0,
            "arg_report_missing": 1.0 if arg_name in report.missing_args else 0.0,
            "arg_report_invalid": 1.0 if arg_name in report.invalid_args else 0.0,
            "arg_report_extra": 1.0 if arg_name in report.extra_args else 0.0,
            "arg_has_value": 1.0 if value is not None else 0.0,
            "arg_type_mismatch": 1.0 if spec and value is not None and not _matches_type(value, spec.json_type) else 0.0,
            "arg_enum_mismatch": 1.0 if spec and spec.enum_values is not None and value is not None and value not in spec.enum_values else 0.0,
        }
    )
    value_tokens = _value_tokens(value)
    features["arg_value_token_count_norm"] = min(len(value_tokens) / 8.0, 1.0)
    features["arg_value_prompt_coverage"] = len(prompt_tokens & value_tokens) / len(value_tokens) if value_tokens else 0.0
    hint_tokens = _tokens(spec.name if spec else arg_name)
    if spec and spec.description:
        hint_tokens.update(_tokens(spec.description))
    features["arg_hint_prompt_coverage"] = len(prompt_tokens & hint_tokens) / len(hint_tokens) if hint_tokens else 0.0
    features["arg_value_equals_prompt_token"] = 1.0 if value_tokens and value_tokens <= prompt_tokens else 0.0
    return features


def select_learned_fields(
    scores: list[LearnedFieldScore],
    *,
    max_fields: int = 2,
    threshold: float | None = None,
) -> list[str]:
    if not scores:
        return []
    cutoff = scores[0].score if threshold is None else threshold
    selected = [score.path for score in scores if score.score >= cutoff and score.score > 0.0]
    return selected[:max_fields]


def choose_threshold(
    examples: list[FieldTrainingExample],
    feature_names: list[str],
    weights: dict[str, float],
    bias: float,
) -> float:
    best_threshold = 0.5
    best_f1 = -1.0
    for threshold in [index / 100 for index in range(20, 81, 5)]:
        tp = fp = fn = 0
        for example in examples:
            predicted = _sigmoid(bias + sum(weights[name] * example.features.get(name, 0.0) for name in feature_names)) >= threshold
            if predicted and example.label:
                tp += 1
            elif predicted and not example.label:
                fp += 1
            elif not predicted and example.label:
                fn += 1
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_threshold = threshold
    return best_threshold


def evaluate_localizer(model: LearnedFieldLocalizer, examples: list[FieldTrainingExample]) -> dict[str, float]:
    if not examples:
        return {"examples": 0}
    tp = fp = tn = fn = 0
    for example in examples:
        predicted = model.predict_proba(example.features) >= model.threshold
        if predicted and example.label:
            tp += 1
        elif predicted and not example.label:
            fp += 1
        elif not predicted and example.label:
            fn += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "examples": len(examples),
        "positives": tp + fn,
        "negatives": tn + fp,
        "accuracy": round((tp + tn) / len(examples), 6),
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "threshold": round(model.threshold, 6),
    }


def stable_bucket(key: str, modulo: int) -> int:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % modulo


def _call_from_report_or_state(report: ValidationReport, state: FieldState) -> dict[str, Any] | None:
    if report.parsed_call is not None:
        return report.parsed_call.to_dict()
    if state.function_name is not None:
        return {
            "name": state.function_name,
            "arguments": {
                path.removeprefix("arguments."): field.value
                for path, field in state.fields.items()
                if field.value is not None
            },
        }
    return None


def _function_margin_norm(prompt_tokens: set[str], schema: dict[str, Any], current_name: str | None) -> float:
    specs = build_field_specs(schema)
    scores = [(_function_score(prompt_tokens, function), function.name) for function in specs.functions]
    if not scores:
        return 0.0
    scores.sort(reverse=True)
    top = scores[0][0]
    current = next((score for score, name in scores if name == current_name), 0.0)
    return min(max((top - current) / 5.0, 0.0), 1.0)


def _function_score(prompt_tokens: set[str], function: Any) -> float:
    tokens = _tokens(function.name)
    if function.description:
        tokens.update(_tokens(function.description))
    for spec in function.arguments.values():
        tokens.update(_tokens(spec.name))
        if spec.description:
            tokens.update(_tokens(spec.description))
    if not tokens:
        return 0.0
    overlap = len(prompt_tokens & tokens)
    return overlap + overlap / len(tokens)


def _schema_prompt_overlap(prompt_tokens: set[str], function: Any) -> float:
    if function is None:
        return 0.0
    tokens = _tokens(function.name)
    if function.description:
        tokens.update(_tokens(function.description))
    return len(prompt_tokens & tokens) / len(tokens) if tokens else 0.0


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
    normalized = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text or ""))
    return {token.lower() for token in re.findall(r"[A-Za-z0-9]+", normalized) if len(token) > 1}


def _as_string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1 / (1 + z)
    z = math.exp(value)
    return z / (1 + z)


def _logit(value: float) -> float:
    clipped = min(max(value, 1e-4), 1 - 1e-4)
    return math.log(clipped / (1 - clipped))


def _positive_rate(examples: list[FieldTrainingExample]) -> float:
    return sum(example.label for example in examples) / len(examples)
