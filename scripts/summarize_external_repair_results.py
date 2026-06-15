from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from toolremask.metrics import ExperimentMetrics


METHODS = ["vanilla", "full_regen", "fielddiff_validator_remask", "fielddiff_lite"]
GROUPS = [
    ("OpenFunctions", "LLaDA", 112, ["results/external_repair/openfunctions_llada_nogold_repair"]),
    ("OpenFunctions", "Dream", 112, ["results/external_repair/openfunctions_dream_nogold_repair"]),
    ("Gorilla APIBench", "LLaDA", 1743, ["results/external_repair/apibench_llada_nogold_repair"]),
    ("Gorilla APIBench", "Dream", 1743, ["results/external_repair/apibench_dream_nogold_repair"]),
    (
        "ToolBench step",
        "LLaDA",
        1852,
        [
            "results/external_repair_sharded/toolbench_llada_shard0of2",
            "results/external_repair_sharded/toolbench_llada_shard1of2",
        ],
    ),
    (
        "ToolBench step",
        "Dream",
        1852,
        [
            "results/external_repair_sharded/toolbench_dream_shard0of2",
            "results/external_repair_sharded/toolbench_dream_shard1of2",
        ],
    ),
    ("WildToolBench step", "LLaDA", 1783, ["results/external_repair/wildtoolbench_llada_nogold_repair"]),
    ("WildToolBench step", "Dream", 1783, ["results/external_repair/wildtoolbench_dream_nogold_repair"]),
]


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    rows = []
    markdown = [
        "## 十二、外部 Tool-Call Repair Pools",
        "",
        "说明：OpenFunctions 和 Gorilla APIBench 是 single-call 外部 pool；ToolBench / WildToolBench 是从轨迹中抽取的 step-level single-call repair pool，不等同于官方 leaderboard setting。",
        "",
        "### 运行覆盖",
        "",
        "| 数据集 | 模型 | pool cases | completed cases | completed rows |",
        "|---|---:|---:|---:|---:|",
    ]
    summaries: list[tuple[str, str, int, dict[str, dict[str, Any]], int, int]] = []
    for dataset, model, expected_cases, dirs in GROUPS:
        group_rows = read_group_rows(project_root, dirs)
        completed_cases = count_completed_cases(group_rows)
        completed_rows = len(group_rows)
        markdown.append(f"| {dataset} | {model} | {expected_cases} | {completed_cases} | {completed_rows} |")
        summary = ExperimentMetrics(rows=group_rows).summary_by_method()
        summaries.append((dataset, model, expected_cases, summary, completed_cases, completed_rows))
        rows.extend(group_rows)

    markdown.extend(
        [
            "",
            "### no-gold 成功率",
            "",
            "| 数据集 | 模型 | 方法 | cases | success | repair_success_rate | failed-only success | JSON | schema | field_parse |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for dataset, model, _expected_cases, summary, _completed_cases, _completed_rows in summaries:
        for method in METHODS:
            item = summary.get(method, {})
            cases = int(item.get("cases", 0))
            success_rate = float(item.get("repair_success_rate", 0.0))
            success = round(cases * success_rate)
            markdown.append(
                "| "
                + " | ".join(
                    [
                        dataset,
                        model,
                        method,
                        str(cases),
                        str(success),
                        fmt(success_rate),
                        fmt(item.get("repair_success_failed_only", 0.0)),
                        fmt(item.get("json_validity", 0.0)),
                        fmt(item.get("schema_validity", 0.0)),
                        fmt(item.get("field_parse_success_rate", 0.0)),
                    ]
                )
                + " |"
            )

    output = project_root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "rows": len(rows)}, ensure_ascii=False, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--output", default="results/external_repair_summary.md")
    return parser.parse_args()


def read_group_rows(project_root: Path, dirs: list[str]) -> list[dict[str, Any]]:
    dedup: dict[tuple[str, str], dict[str, Any]] = {}
    for directory in dirs:
        path = project_root / directory / "predictions.jsonl"
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                row = json.loads(line)
                key = (str(row.get("case_id")), str(row.get("method")))
                dedup[key] = row
    return list(dedup.values())


def count_completed_cases(rows: list[dict[str, Any]]) -> int:
    by_case: dict[str, set[str]] = {}
    for row in rows:
        by_case.setdefault(str(row.get("case_id")), set()).add(str(row.get("method")))
    return sum(1 for methods in by_case.values() if set(METHODS).issubset(methods))


def fmt(value: Any) -> str:
    try:
        return f"{float(value):.4f}"
    except (TypeError, ValueError):
        return "0.0000"


if __name__ == "__main__":
    main()
