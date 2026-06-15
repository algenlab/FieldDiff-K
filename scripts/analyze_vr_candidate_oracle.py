from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from toolremask.datasets import load_jsonl_cases
from toolremask.validation import validate_tool_call


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    predictions_path = _inside(project_root, args.predictions)
    case_file = _inside(project_root, args.case_file)
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cases = {case.case_id: case for case in load_jsonl_cases(case_file)}
    rows = [json.loads(line) for line in predictions_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.method:
        rows = [row for row in rows if row.get("method") == args.method]

    case_rows: list[dict[str, Any]] = []
    for row in rows:
        case = cases.get(str(row.get("case_id")))
        if case is None:
            continue
        case_rows.append(analyze_row(row, case.schema, case.gold, case.metadata or {}))

    summary = summarize(case_rows)
    write_json(output_dir / "summary.json", summary)
    write_case_csv(output_dir / "case_oracle.csv", case_rows)
    write_report(output_dir / "report.md", summary, predictions_path, case_file)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


def analyze_row(row: dict[str, Any], schema: dict[str, Any], gold: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    candidates = collect_candidates(row)
    success_count = 0
    successful_ranks: list[int] = []
    successful_rounds: list[int] = []
    unique_texts = set()
    selected_candidate_success_rounds: list[int] = []
    selected_candidate_success = False

    for candidate in candidates:
        text = str(candidate.get("text", ""))
        unique_texts.add(_normalize_json_text(text))
        report = validate_tool_call(text, schema, gold=gold)
        if report.success:
            success_count += 1
            successful_ranks.append(int(candidate.get("rank") or 0))
            successful_rounds.append(int(candidate.get("round") or 0))
            if int(candidate.get("rank") or 0) == 1:
                selected_candidate_success = True
                selected_candidate_success_rounds.append(int(candidate.get("round") or 0))

    final_success = bool(row.get("repair_success", row.get("success", False)))
    candidate_oracle_success = success_count > 0
    trajectory_loss = selected_candidate_success and not final_success
    return {
        "case_id": row.get("case_id"),
        "method": row.get("method"),
        "initial_error_type": metadata.get("vanilla_error_type") or _history_initial_error_type(row) or row.get("initial_error_type", ""),
        "final_success": final_success,
        "candidate_oracle_success": candidate_oracle_success,
        "rerank_gap": candidate_oracle_success and not final_success,
        "generation_miss": (not candidate_oracle_success) and not final_success,
        "trajectory_loss": trajectory_loss,
        "candidate_count": len(candidates),
        "unique_candidate_count": len(unique_texts),
        "candidate_success_count": success_count,
        "first_success_round": min(successful_rounds) if successful_rounds else "",
        "best_success_rank": min(successful_ranks) if successful_ranks else "",
        "selected_candidate_success": selected_candidate_success,
        "first_selected_success_round": min(selected_candidate_success_rounds) if selected_candidate_success_rounds else "",
    }


def collect_candidates(row: dict[str, Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    for record in row.get("history", []) or []:
        if not isinstance(record, dict):
            continue
        round_index = int(record.get("round") or 0)
        for candidate in record.get("vr_candidates", []) or []:
            if not isinstance(candidate, dict):
                continue
            item = dict(candidate)
            item["round"] = round_index
            collected.append(item)
    return collected


def summarize(case_rows: list[dict[str, Any]]) -> dict[str, Any]:
    cases = len(case_rows)
    final_successes = sum(1 for row in case_rows if row["final_success"])
    oracle_successes = sum(1 for row in case_rows if row["candidate_oracle_success"])
    rerank_gap = sum(1 for row in case_rows if row["rerank_gap"])
    generation_miss = sum(1 for row in case_rows if row["generation_miss"])
    selected_candidate_successes = sum(1 for row in case_rows if row["selected_candidate_success"])
    trajectory_loss = sum(1 for row in case_rows if row["trajectory_loss"])
    total_candidates = sum(int(row["candidate_count"]) for row in case_rows)
    total_unique = sum(int(row["unique_candidate_count"]) for row in case_rows)
    success_candidates = sum(int(row["candidate_success_count"]) for row in case_rows)
    by_error: dict[str, Counter[str]] = defaultdict(Counter)
    for row in case_rows:
        key = str(row.get("initial_error_type") or "")
        by_error[key]["cases"] += 1
        by_error[key]["final_success"] += int(row["final_success"])
        by_error[key]["candidate_oracle_success"] += int(row["candidate_oracle_success"])
        by_error[key]["rerank_gap"] += int(row["rerank_gap"])
        by_error[key]["generation_miss"] += int(row["generation_miss"])
        by_error[key]["trajectory_loss"] += int(row["trajectory_loss"])

    return {
        "cases": cases,
        "final_successes": final_successes,
        "final_success_rate": _rate(final_successes, cases),
        "candidate_oracle_successes": oracle_successes,
        "candidate_oracle_success_rate": _rate(oracle_successes, cases),
        "oracle_gap_successes": oracle_successes - final_successes,
        "oracle_gap_rate": _rate(oracle_successes - final_successes, cases),
        "rerank_gap_cases": rerank_gap,
        "rerank_gap_rate": _rate(rerank_gap, cases),
        "generation_miss_cases": generation_miss,
        "generation_miss_rate": _rate(generation_miss, cases),
        "trajectory_loss_cases": trajectory_loss,
        "trajectory_loss_rate": _rate(trajectory_loss, cases),
        "selected_candidate_successes": selected_candidate_successes,
        "selected_candidate_success_rate": _rate(selected_candidate_successes, cases),
        "avg_candidates_per_case": _rate(total_candidates, cases),
        "avg_unique_candidates_per_case": _rate(total_unique, cases),
        "candidate_level_success_rate": _rate(success_candidates, total_candidates),
        "by_initial_error_type": {key: dict(counter) for key, counter in sorted(by_error.items())},
    }


def write_report(path: Path, summary: dict[str, Any], predictions_path: Path, case_file: Path) -> None:
    lines = [
        "# VR Candidate Oracle Analysis",
        "",
        f"Predictions: `{predictions_path}`",
        f"Case file: `{case_file}`",
        "",
        "## Overall",
        "",
        "| metric | value |",
        "| --- | ---: |",
    ]
    for key in [
        "cases",
        "final_successes",
        "final_success_rate",
        "candidate_oracle_successes",
        "candidate_oracle_success_rate",
        "oracle_gap_successes",
        "oracle_gap_rate",
        "rerank_gap_cases",
        "rerank_gap_rate",
        "generation_miss_cases",
        "generation_miss_rate",
        "trajectory_loss_cases",
        "trajectory_loss_rate",
        "avg_candidates_per_case",
        "avg_unique_candidates_per_case",
        "candidate_level_success_rate",
    ]:
        lines.append(f"| {key} | {summary[key]} |")
    lines.extend(["", "## By Initial Error Type", "", "| error_type | cases | final_success | oracle_success | rerank_gap | generation_miss | trajectory_loss |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
    for error_type, counter in summary["by_initial_error_type"].items():
        lines.append(
            "| "
            + " | ".join(
                [
                    error_type or "(empty)",
                    str(counter.get("cases", 0)),
                    str(counter.get("final_success", 0)),
                    str(counter.get("candidate_oracle_success", 0)),
                    str(counter.get("rerank_gap", 0)),
                    str(counter.get("generation_miss", 0)),
                    str(counter.get("trajectory_loss", 0)),
                ]
            )
            + " |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_case_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "case_id",
        "method",
        "initial_error_type",
        "final_success",
        "candidate_oracle_success",
        "rerank_gap",
        "generation_miss",
        "trajectory_loss",
        "candidate_count",
        "unique_candidate_count",
        "candidate_success_count",
        "first_success_round",
        "best_success_rank",
        "selected_candidate_success",
        "first_selected_success_round",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _normalize_json_text(text: str) -> str:
    try:
        return json.dumps(json.loads(text), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except json.JSONDecodeError:
        return text.strip()


def _history_initial_error_type(row: dict[str, Any]) -> str:
    history = row.get("history", []) or []
    if history and isinstance(history[0], dict):
        return str(history[0].get("error_type") or "")
    return ""


def _rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 6) if denominator else 0.0


def _inside(root: Path, path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"path outside project root: {resolved}")
    return resolved


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--predictions", required=True)
    parser.add_argument("--case-file", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--method")
    return parser.parse_args()


if __name__ == "__main__":
    main()
