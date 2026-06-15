from __future__ import annotations

from collections import Counter
from typing import Any


def call_list_name_f1(predicted: list[dict[str, Any]], gold: list[dict[str, Any]]) -> float:
    pred_names = Counter(str(call.get("name", "")) for call in predicted)
    gold_names = Counter(str(call.get("name", "")) for call in gold)
    if not pred_names and not gold_names:
        return 1.0
    if not pred_names or not gold_names:
        return 0.0
    overlap = sum((pred_names & gold_names).values())
    return _f1(overlap, sum(pred_names.values()), sum(gold_names.values()))


def call_list_argument_f1(predicted: list[dict[str, Any]], gold: list[dict[str, Any]]) -> float:
    pred_items = _aligned_argument_items(predicted, gold, side="predicted")
    gold_items = _aligned_argument_items(predicted, gold, side="gold")
    if not pred_items and not gold_items:
        return 1.0
    if not pred_items or not gold_items:
        return 0.0
    overlap = len(pred_items & gold_items)
    return _f1(overlap, len(pred_items), len(gold_items))


def align_call_lists(predicted: list[dict[str, Any]], gold: list[dict[str, Any]]) -> dict[int, int]:
    remaining = set(range(len(predicted)))
    alignment: dict[int, int] = {}
    for gold_index, gold_call in enumerate(gold):
        if not remaining:
            break
        best_index = max(
            remaining,
            key=lambda pred_index: _call_match_score(predicted[pred_index], gold_call),
        )
        alignment[gold_index] = best_index
        remaining.remove(best_index)
    return alignment


def _aligned_argument_items(
    predicted: list[dict[str, Any]],
    gold: list[dict[str, Any]],
    *,
    side: str,
) -> set[tuple[int, str, Any]]:
    alignment = align_call_lists(predicted, gold)
    items: set[tuple[int, str, Any]] = set()
    for gold_index, gold_call in enumerate(gold):
        pred_index = alignment.get(gold_index)
        if side == "gold":
            source = gold_call
        elif pred_index is not None and pred_index < len(predicted):
            source = predicted[pred_index]
        else:
            source = {}
        args = source.get("arguments", {}) if isinstance(source.get("arguments"), dict) else {}
        for key, value in args.items():
            items.add((gold_index, str(key), _freeze(value)))
    if side == "predicted":
        aligned_pred = set(alignment.values())
        for pred_index, pred_call in enumerate(predicted):
            if pred_index in aligned_pred:
                continue
            args = pred_call.get("arguments", {}) if isinstance(pred_call.get("arguments"), dict) else {}
            for key, value in args.items():
                items.add((len(gold) + pred_index, str(key), _freeze(value)))
    return items


def _call_match_score(predicted: dict[str, Any], gold: dict[str, Any]) -> float:
    score = 0.0
    if predicted.get("name") == gold.get("name"):
        score += 10.0
    pred_args = predicted.get("arguments", {}) if isinstance(predicted.get("arguments"), dict) else {}
    gold_args = gold.get("arguments", {}) if isinstance(gold.get("arguments"), dict) else {}
    for key, value in gold_args.items():
        if pred_args.get(key) == value:
            score += 1.0
    return score


def _f1(overlap: int, predicted_count: int, gold_count: int) -> float:
    precision = overlap / predicted_count if predicted_count else 0.0
    recall = overlap / gold_count if gold_count else 0.0
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 6)


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return tuple(sorted((key, _freeze(nested)) for key, nested in value.items()))
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value

