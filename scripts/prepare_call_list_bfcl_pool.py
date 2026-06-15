#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


DEFAULT_CATEGORIES = ["parallel", "parallel_multiple"]


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    data_root = project_root / "external/gorilla/berkeley-function-call-leaderboard/bfcl_eval/data"
    rows = []
    for category in args.categories:
        questions = read_jsonl(data_root / f"BFCL_v4_{category}.json")
        answers = {row["id"]: row for row in read_jsonl(data_root / "possible_answer" / f"BFCL_v4_{category}.json")}
        if args.limit_per_category is not None:
            questions = questions[: args.limit_per_category]
        for question in questions:
            answer = answers.get(question["id"], {})
            calls = normalize_bfcl_call_list_ground_truth(answer.get("ground_truth", []))
            if not calls:
                continue
            rows.append(
                {
                    "case_id": question["id"],
                    "prompt": messages_to_prompt(question.get("question", [])),
                    "schema": normalize_bfcl_schema(question.get("function", [])),
                    "gold": {"calls": calls},
                    "metadata": {
                        "category": category,
                        "call_count": len(calls),
                    },
                }
            )
    output = _inside(project_root, args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"output": str(output), "cases": len(rows)}, ensure_ascii=False, indent=2))


def normalize_bfcl_call_list_ground_truth(ground_truth: Any) -> list[dict[str, Any]]:
    if not isinstance(ground_truth, list):
        ground_truth = [ground_truth] if ground_truth else []
    calls: list[dict[str, Any]] = []
    for item in ground_truth:
        if not isinstance(item, dict) or len(item) != 1:
            continue
        name, raw_args = next(iter(item.items()))
        args = {key: _pick_value(value) for key, value in (raw_args or {}).items()}
        calls.append({"name": str(name), "arguments": args})
    return calls


def normalize_bfcl_schema(functions: Any) -> dict[str, Any]:
    normalized = []
    for function in functions if isinstance(functions, list) else []:
        if not isinstance(function, dict):
            continue
        copied = json.loads(json.dumps(function, ensure_ascii=False))
        parameters = copied.get("parameters")
        if isinstance(parameters, dict):
            parameters["type"] = _normalize_json_type(parameters.get("type", "object"))
            properties = parameters.get("properties", {})
            if isinstance(properties, dict):
                for spec in properties.values():
                    if isinstance(spec, dict):
                        spec["type"] = _normalize_json_type(spec.get("type", "string"))
        normalized.append(copied)
    return {"functions": normalized}


def messages_to_prompt(question: Any) -> str:
    if isinstance(question, list) and question and isinstance(question[0], list):
        question = question[0]
    if isinstance(question, list):
        return "\n".join(
            f"{message.get('role', 'user')}: {message.get('content', '')}"
            for message in question
            if isinstance(message, dict)
        )
    return str(question)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--output", default="data/call_list_bfcl_parallel_pool.jsonl")
    parser.add_argument("--categories", nargs="+", default=DEFAULT_CATEGORIES)
    parser.add_argument("--limit-per-category", type=int)
    return parser.parse_args()


def _pick_value(value: Any) -> Any:
    if isinstance(value, list):
        for item in value:
            if item not in ("", None):
                return item
        return value[0] if value else None
    return value


def _normalize_json_type(raw_type: Any) -> str:
    if isinstance(raw_type, list):
        raw_type = raw_type[0] if raw_type else "string"
    aliases = {"dict": "object", "float": "number", "double": "number"}
    return aliases.get(str(raw_type or "string"), str(raw_type or "string"))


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
