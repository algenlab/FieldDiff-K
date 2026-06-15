from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from toolremask.datasets import load_jsonl_cases


SOURCES = [
    ("bfcl", "llada", "data/llada_planv2_failure_pool.jsonl"),
    ("bfcl", "dream", "data/dream_planv2_failure_pool.jsonl"),
    ("nexusraven", "llada", "data/nexusraven_llada_failure_pool.jsonl"),
    ("nexusraven", "dream", "data/nexusraven_dream_failure_pool.jsonl"),
]


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    examples: list[dict[str, Any]] = []
    for dataset, model, path in SOURCES:
        for case in load_jsonl_cases(_inside(project_root, path)):
            example = build_example(dataset, model, case.case_id, case.prompt, case.schema, case.gold, case.metadata or {})
            if example is not None:
                examples.append(example)

    train, eval_rows = split_examples(examples, eval_ratio=args.eval_ratio)
    write_jsonl(output_dir / "train.jsonl", train)
    write_jsonl(output_dir / "eval.jsonl", eval_rows)
    write_jsonl(output_dir / "all.jsonl", examples)
    summary = summarize(examples, train, eval_rows)
    write_json(output_dir / "summary.json", summary)
    write_report(output_dir / "report.md", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


def build_example(
    dataset: str,
    model: str,
    case_id: str,
    prompt: str,
    schema: dict[str, Any],
    gold: dict[str, Any],
    metadata: dict[str, Any],
) -> dict[str, Any] | None:
    initial = metadata.get("vanilla_output") or metadata.get("vanilla_initial_text")
    feedback = metadata.get("vanilla_feedback") or metadata.get("execution_error") or ""
    if not isinstance(initial, str) or not initial:
        return None
    target = json.dumps({"name": gold.get("name", ""), "arguments": gold.get("arguments", {})}, ensure_ascii=False, sort_keys=True)
    instruction = "\n".join(
        [
            "Repair the failed tool call.",
            "Return exactly one JSON object with keys `name` and `arguments`.",
            "Do not explain.",
            "",
            "User request:",
            prompt,
            "",
            "Tool schema:",
            json.dumps(schema, ensure_ascii=False, sort_keys=True),
            "",
            "Initial failed tool call:",
            initial,
            "",
            "Validator feedback:",
            str(feedback),
        ]
    )
    example_id = f"{dataset}:{model}:{case_id}"
    return {
        "id": example_id,
        "dataset": dataset,
        "source_model": model,
        "case_id": case_id,
        "messages": [
            {"role": "user", "content": instruction},
            {"role": "assistant", "content": target},
        ],
        "prompt": instruction,
        "target": target,
        "metadata": {
            "vanilla_error_type": metadata.get("vanilla_error_type"),
            "target_function": gold.get("name", ""),
            "target_arg_count": len(gold.get("arguments", {}) or {}),
        },
    }


def split_examples(examples: list[dict[str, Any]], eval_ratio: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    train = []
    eval_rows = []
    threshold = int(max(0.0, min(1.0, eval_ratio)) * 10_000)
    for example in examples:
        key = f"{example['dataset']}:{example['case_id']}"
        bucket = int(hashlib.sha1(key.encode("utf-8")).hexdigest()[:8], 16) % 10_000
        if bucket < threshold:
            eval_rows.append(example)
        else:
            train.append(example)
    return train, eval_rows


def summarize(examples: list[dict[str, Any]], train: list[dict[str, Any]], eval_rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_dataset: Counter[str] = Counter()
    by_model: Counter[str] = Counter()
    by_error: Counter[str] = Counter()
    prompt_chars = []
    target_chars = []
    for example in examples:
        by_dataset[str(example["dataset"])] += 1
        by_model[str(example["source_model"])] += 1
        by_error[str((example.get("metadata") or {}).get("vanilla_error_type") or "")] += 1
        prompt_chars.append(len(str(example["prompt"])))
        target_chars.append(len(str(example["target"])))
    return {
        "examples": len(examples),
        "train_examples": len(train),
        "eval_examples": len(eval_rows),
        "by_dataset": dict(sorted(by_dataset.items())),
        "by_source_model": dict(sorted(by_model.items())),
        "by_vanilla_error_type": dict(sorted(by_error.items())),
        "avg_prompt_chars": round(sum(prompt_chars) / len(prompt_chars), 3) if prompt_chars else 0,
        "max_prompt_chars": max(prompt_chars) if prompt_chars else 0,
        "avg_target_chars": round(sum(target_chars) / len(target_chars), 3) if target_chars else 0,
        "max_target_chars": max(target_chars) if target_chars else 0,
    }


def write_report(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# Correction-Aware SFT Data Summary",
        "",
        "This prepares cross-dataset repair examples but does not fine-tune model weights.",
        "",
        "| metric | value |",
        "| --- | ---: |",
        f"| examples | {summary['examples']} |",
        f"| train_examples | {summary['train_examples']} |",
        f"| eval_examples | {summary['eval_examples']} |",
        f"| avg_prompt_chars | {summary['avg_prompt_chars']} |",
        f"| max_prompt_chars | {summary['max_prompt_chars']} |",
        f"| avg_target_chars | {summary['avg_target_chars']} |",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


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
    parser.add_argument("--output-dir", default="results/fielddiff_correction_sft_data")
    parser.add_argument("--eval-ratio", type=float, default=0.2)
    return parser.parse_args()


if __name__ == "__main__":
    main()
