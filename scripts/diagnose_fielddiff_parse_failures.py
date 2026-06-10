#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from toolremask.experiment_io import write_json
from toolremask.parse_diagnosis import (
    categorize_parse_record,
    compact_raw_completion,
    iter_parse_records,
    record_needs_diagnosis,
    summarize_parse_records,
)


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    predictions = _inside(project_root, args.predictions)
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = [json.loads(line) for line in predictions.read_text(encoding="utf-8").splitlines() if line.strip()]
    method_rows = [row for row in rows if str(row.get("method")) == args.method]
    if not method_rows:
        raise SystemExit(f"method not found in predictions: {args.method}")

    all_records = [record for row in method_rows for record in iter_parse_records(row)]
    failed_records = [record for record in all_records if record_needs_diagnosis(record)]
    for record in failed_records:
        record["category"] = categorize_parse_record(record)

    summary = summarize_parse_records(method_rows)
    summary["method"] = args.method
    summary["predictions"] = str(predictions)
    summary["repair_successes"] = sum(1 for row in method_rows if bool(row.get("repair_success", row.get("success", False))))
    write_json(output_dir / "diagnosis.json", summary, project_root)
    _write_failure_csv(output_dir / "parse_failure_rounds.csv", failed_records)
    _write_report(output_dir / "report.md", args, summary, failed_records)
    print(json.dumps({"rows": len(method_rows), "failed_records": len(failed_records), "output_dir": str(output_dir)}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--predictions", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--method", default="fielddiff_validator_remask")
    return parser.parse_args()


def _inside(root: Path, path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"path outside project root: {resolved}")
    return resolved


def _write_failure_csv(path: Path, records: list[dict[str, Any]]) -> None:
    fieldnames = [
        "case_id",
        "round",
        "record_index",
        "category",
        "row_success",
        "row_error_type",
        "requested_fields",
        "parsed_fields",
        "parse_errors",
        "raw_completion",
        "prompt",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "case_id": record.get("case_id", ""),
                    "round": record.get("round", ""),
                    "record_index": record.get("record_index", ""),
                    "category": record.get("category", ""),
                    "row_success": record.get("row_success", ""),
                    "row_error_type": record.get("row_error_type", ""),
                    "requested_fields": ";".join(record.get("requested_fields") or []),
                    "parsed_fields": ";".join(record.get("parsed_fields") or []),
                    "parse_errors": json.dumps(record.get("parse_errors") or {}, ensure_ascii=False, sort_keys=True),
                    "raw_completion": record.get("raw_completion", ""),
                    "prompt": record.get("prompt", ""),
                }
            )


def _write_report(path: Path, args: argparse.Namespace, summary: dict[str, Any], failed_records: list[dict[str, Any]]) -> None:
    rows = int(summary["rows"])
    successes = int(summary["repair_successes"])
    records = int(summary["records"])
    failed = int(summary["failed_records"])
    requested = int(summary["requested_fields"])
    parsed = int(summary["parsed_fields"])
    category_counts = dict(summary["category_counts"])

    lines = [
        "# FieldDiff Parse Failure Diagnosis",
        "",
        f"Predictions: `{args.predictions}`",
        f"Method: `{args.method}`",
        "",
        "## Overall",
        "",
        "| metric | value |",
        "| --- | ---: |",
        f"| cases | {rows} |",
        f"| repair_success | {successes}/{rows} ({_rate(successes, rows)}) |",
        f"| parse_records | {records} |",
        f"| parse_failed_records | {failed} |",
        f"| cases_with_parse_failure | {summary['rows_with_parse_failure']} |",
        f"| requested_fields | {requested} |",
        f"| parsed_fields | {parsed} |",
        f"| row_mean_field_parse_success_rate | {summary['row_mean_field_parse_success_rate']:.6f} |",
        f"| global_field_parse_success_rate | {summary['global_field_parse_success_rate']:.6f} |",
        "",
        "## Failure Categories",
        "",
        "| category | count | interpretation |",
        "| --- | ---: | --- |",
    ]
    for category, count in sorted(category_counts.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {category} | {count} | {_category_note(category)} |")

    lines.extend(["", "## Examples", "", "| category | case_id | round | requested | parsed | raw_completion |", "| --- | --- | ---: | --- | --- | --- |"])
    seen: dict[str, int] = {}
    for record in failed_records:
        category = str(record.get("category", ""))
        if seen.get(category, 0) >= 3:
            continue
        seen[category] = seen.get(category, 0) + 1
        lines.append(
            "| "
            + " | ".join(
                [
                    category,
                    str(record.get("case_id", "")),
                    str(record.get("round", "")),
                    "; ".join(record.get("requested_fields") or []),
                    "; ".join(record.get("parsed_fields") or []),
                    compact_raw_completion(str(record.get("raw_completion", ""))).replace("|", "\\|"),
                ]
            )
            + " |"
        )

    lines.extend(["", "CSV: `parse_failure_rounds.csv`", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def _rate(numerator: int, denominator: int) -> str:
    return f"{numerator / denominator:.6f}" if denominator else "0.000000"


def _category_note(category: str) -> str:
    notes = {
        "empty_output": "模型没有输出可解析内容。",
        "explanatory_text": "输出解释性文本，而不是 field table。",
        "field_name_mismatch": "使用了非请求字段或字段路径不匹配。",
        "json_or_tool_call_output": "输出 JSON/full tool call，说明 prompt 对 field table 约束不够强。",
        "no_assignment_format": "没有遵循 `arguments.x = value` 格式。",
        "partial_parse_missing_requested": "只填了部分请求字段。",
        "value_format_error": "字段名对上了，但 value 不能按 schema 类型解析。",
    }
    return notes.get(category, "")


if __name__ == "__main__":
    main()
