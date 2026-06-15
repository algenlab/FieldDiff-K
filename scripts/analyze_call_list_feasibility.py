from __future__ import annotations

import argparse
import ast
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


BFCL_CALL_LIST_CATEGORIES = ["parallel", "parallel_multiple"]
NEXUS_MULTI_FILES = {
    "VirusTotalMultiple": "data/external/NexusRaven-V2/hf_datasets/VirusTotalMultiple/data/train-00000-of-00001-262ebef4a3cf1d40.parquet",
    "CVECPE_nested": "data/external/NexusRaven-V2/hf_datasets/CVECPEAPIBenchmark/cvecpe_multiapis_nested.csv",
}


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    bfcl_rows, bfcl_summary = analyze_bfcl(project_root, args.limit_per_source)
    nexus_rows, nexus_summary = analyze_nexusraven(project_root, args.limit_per_source)
    rows = bfcl_rows + nexus_rows

    write_jsonl(output_dir / "call_list_probe.jsonl", rows)
    summary = {
        "bfcl": bfcl_summary,
        "nexusraven": nexus_summary,
        "combined": summarize_probe_rows(rows),
        "probe_rows": len(rows),
    }
    write_json(output_dir / "summary.json", summary)
    write_report(output_dir / "report.md", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


def analyze_bfcl(project_root: Path, limit_per_source: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    data_root = project_root / "external/gorilla/berkeley-function-call-leaderboard/bfcl_eval/data"
    rows: list[dict[str, Any]] = []
    counters: Counter[str] = Counter()
    for category in BFCL_CALL_LIST_CATEGORIES:
        questions = read_jsonl(data_root / f"BFCL_v4_{category}.json")
        answers = {row["id"]: row for row in read_jsonl(data_root / "possible_answer" / f"BFCL_v4_{category}.json")}
        for question in questions[:limit_per_source]:
            answer = answers.get(question["id"], {})
            calls = normalize_bfcl_ground_truth(answer.get("ground_truth", []))
            counters["cases"] += 1
            counters["gold_calls"] += len(calls)
            counters["multi_call_cases"] += int(len(calls) > 1)
            counters["single_call_cases"] += int(len(calls) == 1)
            rows.append(
                {
                    "case_id": question["id"],
                    "source": "BFCL",
                    "category": category,
                    "prompt": messages_to_prompt(question.get("question", [])),
                    "functions": question.get("function", []),
                    "gold_calls": calls,
                    "call_count": len(calls),
                    "call_graph_type": "parallel" if len(calls) > 1 else "single",
                }
            )
    return rows, dict(counters)


def analyze_nexusraven(project_root: Path, limit_per_source: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    counters: Counter[str] = Counter()
    vt_path = _inside(project_root, NEXUS_MULTI_FILES["VirusTotalMultiple"])
    for index, row in enumerate(pq.read_table(vt_path).to_pylist()[:limit_per_source]):
        fncalls = row.get("fncall") or []
        calls, nested_edges = parse_python_call_list(fncalls)
        counters["cases"] += 1
        counters["parseable_cases"] += int(bool(calls))
        counters["gold_calls"] += len(calls)
        counters["nested_cases"] += int(nested_edges > 0)
        counters["parallel_cases"] += int(len(fncalls) > 1)
        rows.append(
            {
                "case_id": f"nexusraven_vt_multi_{index:04d}",
                "source": "NexusRaven",
                "category": "VirusTotalMultiple",
                "prompt": "user: " + str(row.get("generated_question", "")).strip(),
                "functions": [],
                "gold_calls": calls,
                "call_count": len(calls),
                "nested_edges": nested_edges,
                "call_graph_type": "nested" if nested_edges else ("parallel" if len(calls) > 1 else "single"),
                "original_calls": fncalls,
            }
        )
    return rows, dict(counters)


def normalize_bfcl_ground_truth(ground_truth: Any) -> list[dict[str, Any]]:
    calls = []
    if not isinstance(ground_truth, list):
        ground_truth = [ground_truth] if ground_truth else []
    for item in ground_truth:
        if not isinstance(item, dict) or len(item) != 1:
            continue
        name, raw_args = next(iter(item.items()))
        calls.append({"name": name, "arguments": {key: pick_value(value) for key, value in (raw_args or {}).items()}})
    return calls


def parse_python_call_list(expressions: list[str]) -> tuple[list[dict[str, Any]], int]:
    calls: list[dict[str, Any]] = []
    nested_edges = 0
    for expression in expressions:
        try:
            tree = ast.parse(str(expression), mode="eval")
        except SyntaxError:
            continue
        new_calls, new_edges = flatten_call(tree.body, calls)
        calls.extend(new_calls)
        nested_edges += new_edges
    for index, call in enumerate(calls):
        call["call_id"] = index
    return calls, nested_edges


def flatten_call(node: ast.AST, prior_calls: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        return [], 0
    calls: list[dict[str, Any]] = []
    args: dict[str, Any] = {}
    nested_edges = 0
    for index, arg in enumerate(node.args):
        if isinstance(arg, ast.Call):
            nested, edges = flatten_call(arg, prior_calls + calls)
            calls.extend(nested)
            nested_edges += edges + 1
            args[f"arg{index}"] = {"ref_call": len(prior_calls) + len(calls) - 1}
        else:
            args[f"arg{index}"] = literal_or_source(arg)
    for keyword in node.keywords:
        if keyword.arg is None:
            continue
        if isinstance(keyword.value, ast.Call):
            nested, edges = flatten_call(keyword.value, prior_calls + calls)
            calls.extend(nested)
            nested_edges += edges + 1
            args[keyword.arg] = {"ref_call": len(prior_calls) + len(calls) - 1}
        else:
            args[keyword.arg] = literal_or_source(keyword.value)
    calls.append({"name": node.func.id, "arguments": args})
    return calls, nested_edges


def literal_or_source(node: ast.AST) -> Any:
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return ast.unparse(node)


def summarize_probe_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counters: Counter[str] = Counter()
    max_calls = 0
    for row in rows:
        call_count = int(row.get("call_count") or 0)
        max_calls = max(max_calls, call_count)
        counters["cases"] += 1
        counters["gold_calls"] += call_count
        counters["single_call_cases"] += int(call_count == 1)
        counters["multi_call_cases"] += int(call_count > 1)
        counters[f"type_{row.get('call_graph_type', 'unknown')}"] += 1
    summary = dict(counters)
    summary["max_calls_per_case"] = max_calls
    summary["single_call_compatible_rate"] = round(summary.get("single_call_cases", 0) / summary["cases"], 6) if summary.get("cases") else 0.0
    return summary


def write_report(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# Call-List FieldDiff Feasibility",
        "",
        "This report quantifies call-list cases that current single-call FieldDiff cannot faithfully evaluate.",
        "",
        "## Summary",
        "",
        "| split | cases | gold_calls | multi_or_nested | single_call_compatible_rate |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    combined = summary["combined"]
    lines.append(
        f"| combined | {combined.get('cases', 0)} | {combined.get('gold_calls', 0)} | "
        f"{combined.get('multi_call_cases', 0) + combined.get('type_nested', 0)} | "
        f"{combined.get('single_call_compatible_rate', 0)} |"
    )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- Current FieldDiff serializes a single `{name, arguments}` object.",
            "- Call-list support needs a new state space such as `calls[i].name` and `calls[i].arguments.x`.",
            "- The current runner/evaluator should not be used to claim parallel or nested tool-call repair.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def pick_value(value: Any) -> Any:
    if isinstance(value, list):
        for item in value:
            if item not in ("", None):
                return item
        return value[0] if value else None
    return value


def messages_to_prompt(question: Any) -> str:
    if isinstance(question, list) and question and isinstance(question[0], list):
        question = question[0]
    if isinstance(question, list):
        return "\n".join(f"{item.get('role', 'user')}: {item.get('content', '')}" for item in question if isinstance(item, dict))
    return str(question or "")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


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
    parser.add_argument("--limit-per-source", type=int, default=100)
    parser.add_argument("--output-dir", default="results/fielddiff_call_list_feasibility")
    return parser.parse_args()


if __name__ == "__main__":
    main()
