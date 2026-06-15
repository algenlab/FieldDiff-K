from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re
from typing import Any

from .types import ErrorType, ValidationReport


def argument_f1(predicted: dict[str, Any], gold: dict[str, Any]) -> float:
    if not predicted and not gold:
        return 1.0
    pred_items = {(key, _freeze(value)) for key, value in predicted.items()}
    gold_items = {(key, _freeze(value)) for key, value in gold.items()}
    if not pred_items or not gold_items:
        return 0.0
    overlap = len(pred_items & gold_items)
    precision = overlap / len(pred_items)
    recall = overlap / len(gold_items)
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 6)


def destructive_edit_rate(initial: dict[str, Any], repaired: dict[str, Any], gold: dict[str, Any]) -> float:
    initial_correct = _correct_fields(initial, gold)
    if not initial_correct:
        return 0.0
    broken = 0
    repaired_args = repaired.get("arguments", {})
    gold_args = gold.get("arguments", {})
    for field in initial_correct:
        if field == "name":
            broken += repaired.get("name") != gold.get("name")
        else:
            broken += repaired_args.get(field) != gold_args.get(field)
    return broken / len(initial_correct)


def partial_correct_field_rate(call: dict[str, Any], gold: dict[str, Any]) -> float:
    fields = ["name"] + list((gold.get("arguments", {}) or {}).keys())
    if not fields:
        return 0.0
    call_args = call.get("arguments", {}) if isinstance(call, dict) else {}
    gold_args = gold.get("arguments", {}) if isinstance(gold, dict) else {}
    correct = int(call.get("name") == gold.get("name")) if isinstance(call, dict) else 0
    correct += sum(1 for key, value in gold_args.items() if call_args.get(key) == value)
    return correct / len(fields)


def field_preservation_rate(initial: dict[str, Any], repaired: dict[str, Any], gold: dict[str, Any]) -> float:
    fields = _correct_fields(initial, gold)
    if isinstance(initial, dict) and initial.get("name") == gold.get("name"):
        fields = ["name", *fields]
    if not fields:
        return 1.0
    repaired_args = repaired.get("arguments", {}) if isinstance(repaired, dict) else {}
    gold_args = gold.get("arguments", {}) if isinstance(gold, dict) else {}
    preserved = 0
    for field in fields:
        if field == "name":
            preserved += repaired.get("name") == gold.get("name")
        else:
            preserved += repaired_args.get(field) == gold_args.get(field)
    return preserved / len(fields)


def edit_locality(initial_text: str, final_text: str) -> float:
    initial_tokens = _tokens(initial_text)
    final_tokens = _tokens(final_text)
    if not initial_tokens and not final_tokens:
        return 0.0
    changed = 0
    matcher = SequenceMatcher(a=initial_tokens, b=final_tokens)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            changed += max(i2 - i1, j2 - j1)
    return round(changed / max(len(initial_tokens), len(final_tokens), 1), 6)


def wrong_field_paths(call: dict[str, Any], gold: dict[str, Any]) -> list[str]:
    wrong: list[str] = []
    call = call or {}
    gold = gold or {}
    if call.get("name") != gold.get("name"):
        wrong.append("name")
    call_args = call.get("arguments", {}) if isinstance(call.get("arguments", {}), dict) else {}
    gold_args = gold.get("arguments", {}) if isinstance(gold.get("arguments", {}), dict) else {}
    allowed_args = gold.get("_allowed_arguments", {}) if isinstance(gold, dict) else {}
    for key, value in gold_args.items():
        if key not in call_args or not _gold_value_matches(call_args.get(key), value, allowed_args.get(key)):
            wrong.append(f"arguments.{key}")
    for key, value in call_args.items():
        if key not in gold_args and not _allowed_value(value, allowed_args.get(key)):
            wrong.append(f"arguments.{key}")
    return ["name"] + sorted(path for path in wrong if path != "name") if "name" in wrong else sorted(wrong)


def field_localization_metrics(selected_fields: list[str], call: dict[str, Any], gold: dict[str, Any]) -> dict[str, float]:
    selected = list(dict.fromkeys(selected_fields or []))
    wrong = set(wrong_field_paths(call, gold))
    hits = sum(1 for path in selected if path in wrong)
    precision = hits / len(selected) if selected else 0.0
    recall = hits / len(wrong) if wrong else 0.0
    top1 = 1.0 if selected and selected[0] in wrong else 0.0
    return {
        "field_localization_precision": round(precision, 6),
        "field_localization_recall": round(recall, 6),
        "field_localization_top1_hit_rate": round(top1, 6),
    }


@dataclass
class ExperimentMetrics:
    rows: list[dict[str, Any]] = field(default_factory=list)

    def add_case(
        self,
        method: str,
        rounds: int,
        latency_s: float,
        validation: ValidationReport,
        predicted: dict[str, Any] | None,
        gold: dict[str, Any] | None,
        initial: dict[str, Any] | None,
        initial_text: str | None = None,
        final_text: str | None = None,
        initial_validation: ValidationReport | None = None,
    ) -> None:
        predicted = predicted or {}
        gold = gold or {}
        pred_args = predicted.get("arguments", {}) if isinstance(predicted, dict) else {}
        gold_args = gold.get("arguments", {}) if isinstance(gold, dict) else {}
        allowed_args = gold.get("_allowed_arguments", {}) if isinstance(gold, dict) else {}
        pred_args_for_f1 = _drop_allowed_optional_extras(pred_args, gold_args, allowed_args)
        row = {
            "method": method,
            "rounds": rounds,
            "latency_s": latency_s,
            "json_valid": validation.error_type != ErrorType.JSON_SYNTAX,
            "schema_valid": validation.error_type not in {ErrorType.JSON_SYNTAX, ErrorType.SCHEMA, ErrorType.MISSING_REQUIRED_ARG},
            "function_correct": predicted.get("name") == gold.get("name") if gold else validation.error_type != ErrorType.FUNCTION_SELECTION,
            "argument_f1": argument_f1(pred_args_for_f1, gold_args) if gold else 0.0,
            "executable": validation.success,
            "repair_success": validation.success,
            "destructive_edit_rate": destructive_edit_rate(initial, predicted, gold) if initial and gold else 0.0,
            "partial_correct_field_rate": partial_correct_field_rate(initial, gold) if initial and gold else 0.0,
            "field_preservation_rate": field_preservation_rate(initial, predicted, gold) if initial and predicted and gold else 1.0,
            "edit_locality": edit_locality(initial_text or "", final_text or ""),
            "initial_executable": initial_validation.success if initial_validation is not None else validation.success,
            "error_type": validation.error_type.value,
        }
        self.rows.append(row)

    def summary_by_method(self) -> dict[str, dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in self.rows:
            grouped[row["method"]].append(row)
        return {method: _summarize(rows) for method, rows in grouped.items()}


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cases = len(rows)
    summary = {
        "cases": cases,
        "json_validity": _mean(rows, "json_valid"),
        "schema_validity": _mean(rows, "schema_valid"),
        "function_selection_accuracy": _mean(rows, "function_correct"),
        "argument_f1": _mean(rows, "argument_f1"),
        "executable_accuracy": _mean(rows, "executable"),
        "repair_success_rate": _mean(rows, "repair_success"),
        "average_rounds": _mean(rows, "rounds"),
        "average_latency_s": round(_mean(rows, "latency_s"), 6),
        "destructive_edit_rate": _mean(rows, "destructive_edit_rate"),
        "partial_correct_field_rate": _mean(rows, "partial_correct_field_rate"),
        "field_preservation_rate": _mean(rows, "field_preservation_rate"),
        "edit_locality": _mean(rows, "edit_locality"),
        "repair_success_failed_only": _mean([row for row in rows if not row.get("initial_executable", False)], "repair_success"),
    }
    for key in [
        "field_parse_success_rate",
        "avg_masked_fields_per_round",
        "avg_frozen_fields_per_round",
        "duplicate_state_rate",
        "avg_risk_selected_fields_per_round",
        "avg_top_field_risk",
        "risk_triggered_round_rate",
        "function_relocalized_rate",
        "instability_triggered_rate",
        "avg_vr_candidates_per_round",
        "avg_vr_mask_sets_per_round",
        "avg_ar_verifier_scored_candidates_per_round",
        "field_localization_precision",
        "field_localization_recall",
        "field_localization_top1_hit_rate",
    ]:
        if any(key in row for row in rows):
            summary[key] = _optional_mean(rows, key)
    if any("successful_round_index" in row for row in rows):
        successful_rows = [row for row in rows if row.get("successful_round_index") is not None]
        summary["successful_round_index"] = _optional_mean(successful_rows, "successful_round_index") if successful_rows else 0.0
    return summary


def _mean(rows: list[dict[str, Any]], key: str) -> float:
    if not rows:
        return 0.0
    return round(sum(float(row[key]) for row in rows) / len(rows), 6)


def _optional_mean(rows: list[dict[str, Any]], key: str) -> float:
    values = [float(row[key]) for row in rows if row.get(key) is not None]
    if not values:
        return 0.0
    return round(sum(values) / len(values), 6)


def _correct_fields(call: dict[str, Any], gold: dict[str, Any]) -> list[str]:
    fields = []
    call_args = call.get("arguments", {})
    gold_args = gold.get("arguments", {})
    for key, value in gold_args.items():
        if call_args.get(key) == value:
            fields.append(key)
    return fields


def _drop_allowed_optional_extras(
    predicted_args: dict[str, Any],
    gold_args: dict[str, Any],
    allowed_args: dict[str, Any],
) -> dict[str, Any]:
    cleaned = {}
    for key, value in predicted_args.items():
        if key in gold_args or not _allowed_value(value, allowed_args.get(key)):
            cleaned[key] = value
    return cleaned


def _allowed_value(value: Any, allowed_values: Any) -> bool:
    if allowed_values is None:
        return False
    if not isinstance(allowed_values, list):
        allowed_values = [allowed_values]
    return any(value == allowed for allowed in allowed_values if not _empty_allowed_value(allowed))


def _gold_value_matches(predicted: Any, gold_value: Any, allowed_values: Any) -> bool:
    if allowed_values is not None:
        return _allowed_value(predicted, allowed_values)
    return predicted == gold_value


def _empty_allowed_value(value: Any) -> bool:
    return value is None or value == ""


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return tuple(sorted((key, _freeze(item)) for key, item in value.items()))
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+|[^\w\s]", text or "", flags=re.UNICODE)
