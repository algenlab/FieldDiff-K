from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from toolremask.datasets import BFCLCase, load_jsonl_cases, write_repair_bench
from toolremask.experiment_io import parse_visible_devices, write_json, write_jsonl
from toolremask.causal_adapter import CausalLMAdapter, normalize_causal_model_path
from toolremask.dream_adapter import DreamAdapter, normalize_dream_model_path
from toolremask.llada_adapter import LLaDAAdapter
from toolremask.metrics import ExperimentMetrics
from toolremask.offline_adapter import OfflineReplayAdapter
from toolremask.repair_loop import run_repair
from toolremask.validation import validate_tool_call


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    config_path = _inside(project_root, args.config)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    devices = parse_visible_devices(os.environ.get("CUDA_VISIBLE_DEVICES"))
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cases = load_jsonl_cases(_inside(project_root, config["case_file"]))
    if args.limit_cases is not None:
        cases = cases[: args.limit_cases]
    methods = list(config["methods"])
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    metrics = ExperimentMetrics()
    shared_adapter = _build_shared_adapter(config, project_root)
    use_gold_feedback = bool(config.get("use_gold_feedback", True))
    nogold_grounding_mode = str(config.get("nogold_grounding_mode", "off" if not use_gold_feedback else "both"))

    for case in cases:
        outputs = ((case.metadata or {}).get("offline_outputs") or {}) if config.get("mode") == "offline_replay" else {}
        for method in methods:
            adapter = OfflineReplayAdapter(outputs, method=method) if config.get("mode") == "offline_replay" else shared_adapter
            initial_text = _initial_text_from_metadata(case, config)
            result = run_repair(
                adapter=adapter,
                prompt=case.prompt,
                schema=case.schema,
                gold=case.gold,
                method=method,
                max_rounds=int(config.get("max_rounds", 2)),
                initial_text=initial_text,
                use_gold_feedback=use_gold_feedback,
                nogold_grounding_mode=nogold_grounding_mode,
            )
            final_report = (
                validate_tool_call(result.final_text, case.schema, gold=case.gold)
                if not use_gold_feedback and config.get("evaluate_with_gold", True)
                else result.final_report
            )
            predicted = _parsed_dict(final_report)
            initial_report = validate_tool_call(result.initial_text, case.schema, gold=case.gold)
            initial = _parsed_dict(initial_report)
            metrics.add_case(
                method=method,
                rounds=result.rounds,
                latency_s=result.latency_s,
                validation=final_report,
                predicted=predicted,
                gold=case.gold,
                initial=initial,
                initial_text=result.initial_text,
                final_text=result.final_text,
                initial_validation=initial_report,
            )
            field_metrics = _field_metrics_from_history(result.history)
            if field_metrics:
                metrics.rows[-1].update(field_metrics)
            row = {
                "case_id": case.case_id,
                "method": method,
                "prompt": case.prompt,
                "gold": case.gold,
                "initial_text": result.initial_text,
                "final_text": result.final_text,
                "rounds": result.rounds,
                "latency_s": result.latency_s,
                "success": final_report.success,
                "error_type": final_report.error_type.value,
                "feedback": final_report.feedback,
                "history": result.history,
                "visible_devices": devices,
                "use_gold_feedback": use_gold_feedback,
                "nogold_grounding_mode": nogold_grounding_mode,
            }
            rows.append({**row, **metrics.rows[-1], **field_metrics})
            if method == "vanilla" and not result.final_report.success:
                failures.append(
                    {
                        "case": case,
                        "vanilla_output": result.final_text,
                        "error_type": result.final_report.error_type.value,
                        "validator_feedback": result.final_report.feedback,
                    }
                )

    write_jsonl(output_dir / "predictions.jsonl", rows, project_root)
    write_json(output_dir / "metrics.json", metrics.summary_by_method(), project_root)
    write_repair_bench(output_dir / "dlm_tool_repair_bench.jsonl", failures)
    print(json.dumps({"cases": len(cases), "methods": methods, "output_dir": str(output_dir), "visible_devices": devices}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--config", default="configs/experiment_small.json")
    parser.add_argument("--output-dir", default="results/smoke")
    parser.add_argument("--limit-cases", type=int)
    return parser.parse_args()


def _build_shared_adapter(config: dict[str, Any], project_root: Path):
    mode = config.get("mode")
    if mode == "offline_replay":
        return None
    if mode == "llada":
        model_config = config.get("model", {})
        model_name = model_config.get("name", "GSAI-ML/LLaDA-8B-Instruct")
        if model_name.startswith("models/"):
            model_name = str((Path(__file__).resolve().parents[1] / model_name).resolve())
        return LLaDAAdapter(
            model_name=model_name,
            gen_length=int(model_config.get("gen_length", 128)),
            steps=int(model_config.get("steps", 128)),
            block_length=int(model_config.get("block_length", 32)),
            temperature=float(model_config.get("temperature", 0.0)),
        )
    if mode == "causal_lm":
        model_config = config.get("model", {})
        return CausalLMAdapter(
            model_name=normalize_causal_model_path(model_config.get("name", "Qwen/Qwen2.5-7B-Instruct"), project_root),
            max_new_tokens=int(model_config.get("max_new_tokens", 192)),
            temperature=float(model_config.get("temperature", 0.0)),
        )
    if mode == "dream":
        model_config = config.get("model", {})
        return DreamAdapter(
            model_name=normalize_dream_model_path(model_config.get("name", "Dream-org/Dream-v0-Instruct-7B"), project_root),
            max_new_tokens=int(model_config.get("max_new_tokens", 192)),
            steps=int(model_config.get("steps", 128)),
            temperature=float(model_config.get("temperature", 0.0)),
            seed=model_config.get("seed", 0),
        )
    raise ValueError(f"unsupported experiment mode: {mode}")


def _inside(root: Path, path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"path outside project root: {resolved}")
    return resolved


def _parsed_dict(report) -> dict[str, Any] | None:
    return report.parsed_call.to_dict() if report.parsed_call else None


def _initial_text_from_metadata(case: BFCLCase, config: dict[str, Any]) -> str | None:
    key = config.get("repair_initial_source")
    if not key:
        return None
    metadata = case.metadata or {}
    value = metadata.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"case {case.case_id} is missing metadata repair initial source: {key}")
    return value


def _field_metrics_from_history(history: list[dict[str, Any]]) -> dict[str, Any]:
    for item in reversed(history):
        metrics = item.get("field_metrics")
        if isinstance(metrics, dict):
            return metrics
    return {}


if __name__ == "__main__":
    main()
