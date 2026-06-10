#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def index_by_method(rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, Any]]]:
    indexed: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        indexed[str(row["method"])][str(row["case_id"])] = row
    return indexed


def row_success(row: dict[str, Any]) -> bool:
    return bool(row.get("repair_success", row.get("success", False)))


def initial_error_type(case_id: str, left_index: dict[str, dict[str, dict[str, Any]]], right_row: dict[str, Any]) -> str:
    vanilla = left_index.get("vanilla", {}).get(case_id)
    if vanilla:
        return str(vanilla.get("error_type", "unknown"))
    history = right_row.get("history") or []
    if history and isinstance(history[0], dict):
        return str(history[0].get("error_type", "unknown"))
    return str(right_row.get("initial_error_type", "unknown"))


def exact_mcnemar_pvalue(left_only: int, right_only: int) -> float:
    discordant = left_only + right_only
    if discordant == 0:
        return 1.0
    tail = min(left_only, right_only)
    cdf = sum(math.comb(discordant, k) for k in range(tail + 1)) / (2**discordant)
    return min(1.0, 2.0 * cdf)


def bootstrap_diff_ci(diffs: list[int], iterations: int, seed: int) -> tuple[float, float]:
    if not diffs:
        return 0.0, 0.0
    rng = random.Random(seed)
    n = len(diffs)
    samples = []
    for _ in range(iterations):
        samples.append(sum(diffs[rng.randrange(n)] for _ in range(n)) / n)
    samples.sort()
    lower = samples[int(0.025 * (iterations - 1))]
    upper = samples[int(0.975 * (iterations - 1))]
    return lower, upper


def fmt_rate(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "0.000000"
    return f"{numerator / denominator:.6f}"


def summarize_numeric(rows: list[dict[str, Any]], keys: list[str]) -> dict[str, float]:
    summary = {}
    for key in keys:
        values = [float(row[key]) for row in rows if isinstance(row.get(key), (int, float))]
        if values:
            summary[key] = mean(values)
    return summary


def write_case_csv(path: Path, case_rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "case_id",
        "initial_error_type",
        "outcome",
        "left_success",
        "right_success",
        "left_error_type",
        "right_error_type",
        "left_rounds",
        "right_rounds",
        "right_successful_round_index",
        "right_field_parse_success_rate",
        "prompt",
        "left_final_text",
        "right_final_text",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in case_rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def write_report(
    path: Path,
    args: argparse.Namespace,
    case_rows: list[dict[str, Any]],
    by_error: dict[str, Counter],
    right_numeric: dict[str, float],
    bootstrap_ci: tuple[float, float],
    pvalue: float,
) -> None:
    total = len(case_rows)
    left_successes = sum(1 for row in case_rows if row["left_success"])
    right_successes = sum(1 for row in case_rows if row["right_success"])
    both = sum(1 for row in case_rows if row["outcome"] == "both_success")
    left_only = sum(1 for row in case_rows if row["outcome"] == "left_only")
    right_only = sum(1 for row in case_rows if row["outcome"] == "right_only")
    neither = sum(1 for row in case_rows if row["outcome"] == "neither")
    diff = (right_successes - left_successes) / total if total else 0.0

    lines = [
        "# Paired Analysis",
        "",
        f"Left method: `{args.left_method}`",
        f"Right method: `{args.right_method}`",
        f"Left predictions: `{args.left_predictions}`",
        f"Right predictions: `{args.right_predictions}`",
        "",
        "## Overall",
        "",
        "| metric | value |",
        "| --- | ---: |",
        f"| cases | {total} |",
        f"| left_success | {left_successes}/{total} ({fmt_rate(left_successes, total)}) |",
        f"| right_success | {right_successes}/{total} ({fmt_rate(right_successes, total)}) |",
        f"| paired_diff_right_minus_left | {diff:.6f} |",
        f"| paired_bootstrap_95ci_low | {bootstrap_ci[0]:.6f} |",
        f"| paired_bootstrap_95ci_high | {bootstrap_ci[1]:.6f} |",
        f"| exact_mcnemar_pvalue | {pvalue:.6g} |",
        "",
        "## Paired Contingency",
        "",
        "| outcome | count |",
        "| --- | ---: |",
        f"| both_success | {both} |",
        f"| right_only | {right_only} |",
        f"| left_only | {left_only} |",
        f"| neither | {neither} |",
        "",
        "## Initial Error Breakdown",
        "",
        "| initial_error_type | cases | left_success | right_success | right_only | left_only | both_success | neither |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for error_type, counter in sorted(by_error.items()):
        cases = counter["cases"]
        lines.append(
            "| "
            + " | ".join(
                [
                    error_type,
                    str(cases),
                    f"{counter['left_success']}/{cases} ({fmt_rate(counter['left_success'], cases)})",
                    f"{counter['right_success']}/{cases} ({fmt_rate(counter['right_success'], cases)})",
                    str(counter["right_only"]),
                    str(counter["left_only"]),
                    str(counter["both_success"]),
                    str(counter["neither"]),
                ]
            )
            + " |"
        )

    if right_numeric:
        lines.extend(["", "## Right Method Process Metrics", "", "| metric | mean |", "| --- | ---: |"])
        for key, value in sorted(right_numeric.items()):
            lines.append(f"| {key} | {value:.6f} |")

    lines.extend(["", f"Case-level table: `{args.output_dir / 'case_pairs.csv'}`", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--left-predictions", type=Path, required=True)
    parser.add_argument("--right-predictions", type=Path, required=True)
    parser.add_argument("--left-method", required=True)
    parser.add_argument("--right-method", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bootstrap-iterations", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    left_rows = load_jsonl(args.left_predictions)
    right_rows = load_jsonl(args.right_predictions)
    left_index = index_by_method(left_rows)
    right_index = index_by_method(right_rows)

    if args.left_method not in left_index:
        raise SystemExit(f"left method not found: {args.left_method}")
    if args.right_method not in right_index:
        raise SystemExit(f"right method not found: {args.right_method}")

    left_cases = left_index[args.left_method]
    right_cases = right_index[args.right_method]
    case_ids = sorted(set(left_cases) & set(right_cases))
    if not case_ids:
        raise SystemExit("no overlapping case ids")

    case_rows = []
    by_error: dict[str, Counter] = defaultdict(Counter)
    diffs = []
    for case_id in case_ids:
        left = left_cases[case_id]
        right = right_cases[case_id]
        left_success = row_success(left)
        right_success = row_success(right)
        if left_success and right_success:
            outcome = "both_success"
        elif right_success:
            outcome = "right_only"
        elif left_success:
            outcome = "left_only"
        else:
            outcome = "neither"
        error_type = initial_error_type(case_id, left_index, right)
        counter = by_error[error_type]
        counter["cases"] += 1
        counter["left_success"] += int(left_success)
        counter["right_success"] += int(right_success)
        counter[outcome] += 1
        diffs.append(int(right_success) - int(left_success))
        case_rows.append(
            {
                "case_id": case_id,
                "initial_error_type": error_type,
                "outcome": outcome,
                "left_success": left_success,
                "right_success": right_success,
                "left_error_type": left.get("error_type", ""),
                "right_error_type": right.get("error_type", ""),
                "left_rounds": left.get("rounds", ""),
                "right_rounds": right.get("rounds", ""),
                "right_successful_round_index": right.get("successful_round_index", ""),
                "right_field_parse_success_rate": right.get("field_parse_success_rate", ""),
                "prompt": right.get("prompt", left.get("prompt", "")),
                "left_final_text": left.get("final_text", ""),
                "right_final_text": right.get("final_text", ""),
            }
        )

    left_only = sum(1 for row in case_rows if row["outcome"] == "left_only")
    right_only = sum(1 for row in case_rows if row["outcome"] == "right_only")
    pvalue = exact_mcnemar_pvalue(left_only=left_only, right_only=right_only)
    bootstrap_ci = bootstrap_diff_ci(diffs, args.bootstrap_iterations, args.seed)
    right_numeric = summarize_numeric(
        [right_cases[case_id] for case_id in case_ids],
        [
            "argument_f1",
            "field_parse_success_rate",
            "avg_masked_fields_per_round",
            "avg_frozen_fields_per_round",
            "duplicate_state_rate",
            "successful_round_index",
            "latency_s",
        ],
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_case_csv(args.output_dir / "case_pairs.csv", case_rows)
    write_report(args.output_dir / "report.md", args, case_rows, by_error, right_numeric, bootstrap_ci, pvalue)
    print(
        json.dumps(
            {
                "cases": len(case_rows),
                "left_method": args.left_method,
                "right_method": args.right_method,
                "left_success": sum(1 for row in case_rows if row["left_success"]),
                "right_success": sum(1 for row in case_rows if row["right_success"]),
                "right_only": right_only,
                "left_only": left_only,
                "exact_mcnemar_pvalue": pvalue,
                "output_dir": str(args.output_dir),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
