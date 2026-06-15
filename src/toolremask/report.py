from __future__ import annotations

from collections import Counter
from typing import Any


SUMMARY_COLUMNS = [
    "cases",
    "json_validity",
    "schema_validity",
    "function_selection_accuracy",
    "argument_f1",
    "executable_accuracy",
    "repair_success_rate",
    "average_rounds",
    "average_latency_s",
    "destructive_edit_rate",
    "partial_correct_field_rate",
    "field_preservation_rate",
    "edit_locality",
    "repair_success_failed_only",
    "field_parse_success_rate",
    "avg_masked_fields_per_round",
    "avg_frozen_fields_per_round",
    "duplicate_state_rate",
    "avg_risk_selected_fields_per_round",
    "avg_top_field_risk",
    "risk_triggered_round_rate",
    "instability_triggered_rate",
    "field_localization_precision",
    "field_localization_recall",
    "field_localization_top1_hit_rate",
]


def build_markdown_report(summary: dict[str, dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    lines = [
        "# ToolRemask Experiment Report",
        "",
        "## Method Summary",
        "",
        "| method | cases | executable_accuracy | repair_success_rate |",
        "| --- | ---: | ---: | ---: |",
    ]
    for method, metrics in sorted(summary.items()):
        lines.append(
            f"| {method} | {metrics.get('cases', 0)} | "
            f"{metrics.get('executable_accuracy', 0):.6f} | "
            f"{metrics.get('repair_success_rate', 0):.6f} |"
        )

    lines.extend(["", "## Error Breakdown", "", "| error_type | count |", "| --- | ---: |"])
    for error_type, count in sorted(Counter(row.get("error_type", "unknown") for row in rows).items()):
        lines.append(f"| {error_type} | {count} |")

    lines.extend(["", "## Full Metrics", "", _full_metrics_table(summary)])
    return "\n".join(lines) + "\n"


def _full_metrics_table(summary: dict[str, dict[str, Any]]) -> str:
    header = "| method | " + " | ".join(SUMMARY_COLUMNS) + " |"
    sep = "| --- | " + " | ".join("---:" for _ in SUMMARY_COLUMNS) + " |"
    rows = [header, sep]
    for method, metrics in sorted(summary.items()):
        values = []
        for column in SUMMARY_COLUMNS:
            value = metrics.get(column, 0)
            values.append(f"{value:.6f}" if isinstance(value, float) else str(value))
        rows.append("| " + method + " | " + " | ".join(values) + " |")
    return "\n".join(rows)
