#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

from toolremask.call_list_fielddiff import run_call_list_fielddiff_repair
from toolremask.call_list_metrics import call_list_argument_f1, call_list_name_f1
from toolremask.call_list_prompt import build_call_list_generation_prompt
from toolremask.call_list_validation import normalize_gold_calls, validate_call_list
from toolremask.dream_adapter import DreamAdapter, normalize_dream_model_path
from toolremask.experiment_io import parse_visible_devices, write_json, write_jsonl
from toolremask.llada_adapter import LLaDAAdapter


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    config_path = _inside(project_root, args.config)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = output_dir / "predictions.jsonl"
    metrics_path = output_dir / "metrics.json"
    cases = _load_cases(_inside(project_root, config["case_file"]))
    if args.limit_cases is not None:
        cases = cases[: args.limit_cases]
    methods = list(config.get("methods", []))
    adapter = _build_adapter(config, project_root)
    rows: list[dict[str, Any]] = _load_existing_rows(predictions_path) if args.resume else []
    completed = _completed_case_method_pairs(rows)
    existing_initial_text = _initial_text_by_case(rows)
    existing_initial_latency = _initial_latency_by_case(rows)
    visible_devices = parse_visible_devices(os.environ.get("CUDA_VISIBLE_DEVICES"))
    max_rounds = int(config.get("max_rounds", 2))
    for case in cases:
        missing_methods = [method for method in methods if (case["case_id"], method) not in completed]
        if not missing_methods:
            continue
        if case["case_id"] in existing_initial_text:
            initial_text = existing_initial_text[case["case_id"]]
            initial_latency_s = existing_initial_latency.get(case["case_id"], 0.0)
        else:
            initial_result = adapter.complete(build_call_list_generation_prompt(case["prompt"], case["schema"]))
            initial_text = initial_result.text
            initial_latency_s = initial_result.latency_s
        initial_report = validate_call_list(initial_text, case["schema"], gold=case["gold"])
        for method in methods:
            if (case["case_id"], method) in completed:
                continue
            if method == "call_list_vanilla":
                final_text = initial_text
                final_report = initial_report
                rounds = 0
                latency_s = initial_latency_s
                history = [{"round": 0, "text": initial_text, "error_type": initial_report.error_type.value}]
            else:
                result = run_call_list_fielddiff_repair(
                    adapter=adapter,
                    prompt=case["prompt"],
                    schema=case["schema"],
                    gold=case["gold"],
                    method=method,
                    max_rounds=max_rounds,
                    initial_text=initial_text,
                    use_gold_feedback=_method_uses_gold_feedback(method, config),
                )
                final_text = result.final_text
                final_report = result.final_report
                rounds = result.rounds
                latency_s = result.latency_s + initial_latency_s
                history = result.history
            row = {
                "case_id": case["case_id"],
                "method": method,
                "prompt": case["prompt"],
                "gold": case["gold"],
                "initial_text": initial_text,
                "final_text": final_text,
                "rounds": rounds,
                "latency_s": latency_s,
                "success": final_report.success,
                "repair_success": final_report.success,
                "error_type": final_report.error_type.value,
                "feedback": final_report.feedback,
                "history": history,
                "visible_devices": visible_devices,
                **_case_metrics(final_report, case["gold"], initial_report),
                **_process_metrics(history),
            }
            rows.append(row)
            completed.add((case["case_id"], method))
            if args.resume:
                _append_jsonl(predictions_path, [row], project_root)
                write_json(metrics_path, _summary_by_method(rows), project_root)
    if not args.resume:
        write_jsonl(predictions_path, rows, project_root)
    write_json(metrics_path, _summary_by_method(rows), project_root)
    print(
        json.dumps(
            {
                "cases": len(cases),
                "methods": methods,
                "output_dir": str(output_dir),
                "rows": len(rows),
                "resume": args.resume,
            },
            indent=2,
        )
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--config", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--limit-cases", type=int)
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args()


def _load_cases(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _load_existing_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _completed_case_method_pairs(rows: list[dict[str, Any]]) -> set[tuple[str, str]]:
    return {
        (str(row["case_id"]), str(row["method"]))
        for row in rows
        if row.get("case_id") is not None and row.get("method") is not None
    }


def _initial_text_by_case(rows: list[dict[str, Any]]) -> dict[str, str]:
    initial: dict[str, str] = {}
    for row in rows:
        case_id = row.get("case_id")
        initial_text = row.get("initial_text")
        if isinstance(case_id, str) and isinstance(initial_text, str) and case_id not in initial:
            initial[case_id] = initial_text
    return initial


def _initial_latency_by_case(rows: list[dict[str, Any]]) -> dict[str, float]:
    latency: dict[str, float] = {}
    for row in rows:
        if row.get("method") != "call_list_vanilla":
            continue
        case_id = row.get("case_id")
        if isinstance(case_id, str) and case_id not in latency:
            latency[case_id] = float(row.get("latency_s", 0.0))
    return latency


def _append_jsonl(path: Path, rows: list[dict[str, Any]], project_root: Path) -> None:
    output = _inside(project_root, path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()


def _build_adapter(config: dict[str, Any], project_root: Path):
    mode = config.get("mode")
    model_config = config.get("model", {})
    if mode == "llada":
        model_name = str(model_config.get("name", "models/GSAI-ML__LLaDA-8B-Instruct"))
        if model_name.startswith("models/"):
            model_name = str((project_root / model_name).resolve())
        return LLaDAAdapter(
            model_name=model_name,
            gen_length=int(model_config.get("gen_length", 256)),
            steps=int(model_config.get("steps", 256)),
            block_length=int(model_config.get("block_length", 32)),
            temperature=float(model_config.get("temperature", 0.0)),
        )
    if mode == "dream":
        return DreamAdapter(
            model_name=normalize_dream_model_path(model_config.get("name", "models/Dream-org__Dream-v0-Instruct-7B"), project_root),
            max_new_tokens=int(model_config.get("max_new_tokens", 384)),
            steps=int(model_config.get("steps", 128)),
            temperature=float(model_config.get("temperature", 0.0)),
            seed=model_config.get("seed", 0),
        )
    raise ValueError(f"unsupported mode: {mode}")


def _method_uses_gold_feedback(method: str, config: dict[str, Any]) -> bool:
    if method == "call_list_fielddiff_lite":
        return False
    return bool(config.get("use_gold_feedback", True))


def _case_metrics(report, gold: dict[str, Any], initial_report) -> dict[str, Any]:
    gold_calls = normalize_gold_calls(gold) or []
    parsed_calls = report.parsed_calls
    return {
        "json_valid": report.parse_success,
        "schema_valid": report.error_type.value not in {"json_syntax", "schema_error", "missing_required_arg"},
        "call_count_correct": report.call_count_correct,
        "call_name_f1": call_list_name_f1(parsed_calls, gold_calls),
        "call_argument_f1": call_list_argument_f1(parsed_calls, gold_calls),
        "call_parse_success_rate": 1.0 if report.parse_success else 0.0,
        "initial_executable": initial_report.success,
    }


def _process_metrics(history: list[dict[str, Any]]) -> dict[str, Any]:
    parse_rounds = [item for item in history if "parse_errors" in item]
    if not parse_rounds:
        return {}
    parse_successes = [1.0 if item.get("parsed_fields") and not item.get("parse_errors") else 0.0 for item in parse_rounds]
    return {
        "field_parse_success_rate": round(sum(parse_successes) / len(parse_successes), 6),
        "avg_masked_fields_per_round": round(
            sum(len(item.get("masked_fields", [])) for item in parse_rounds) / len(parse_rounds),
            6,
        ),
    }


def _summary_by_method(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["method"]].append(row)
    return {method: _summarize(method_rows) for method, method_rows in sorted(grouped.items())}


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "cases": len(rows),
        "repair_success_rate": _mean(rows, "repair_success"),
        "executable_accuracy": _mean(rows, "success"),
        "json_validity": _mean(rows, "json_valid"),
        "schema_validity": _mean(rows, "schema_valid"),
        "call_count_accuracy": _mean(rows, "call_count_correct"),
        "call_name_f1": _mean(rows, "call_name_f1"),
        "call_argument_f1": _mean(rows, "call_argument_f1"),
        "call_parse_success_rate": _mean(rows, "call_parse_success_rate"),
        "average_rounds": _mean(rows, "rounds"),
        "average_latency_s": round(_mean(rows, "latency_s"), 6),
        "repair_success_failed_only": _mean([row for row in rows if not row.get("initial_executable", False)], "repair_success"),
        "field_parse_success_rate": _optional_mean(rows, "field_parse_success_rate"),
        "avg_masked_fields_per_round": _optional_mean(rows, "avg_masked_fields_per_round"),
    }


def _mean(rows: list[dict[str, Any]], key: str) -> float:
    if not rows:
        return 0.0
    return round(sum(float(row.get(key, 0.0)) for row in rows) / len(rows), 6)


def _optional_mean(rows: list[dict[str, Any]], key: str) -> float:
    values = [float(row[key]) for row in rows if row.get(key) is not None]
    return round(sum(values) / len(values), 6) if values else 0.0


def _inside(root: Path, path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"path outside project root: {resolved}")
    return resolved


if __name__ == "__main__":
    main()
