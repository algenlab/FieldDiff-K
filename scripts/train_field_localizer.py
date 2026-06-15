#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from toolremask.datasets import load_jsonl_cases
from toolremask.experiment_io import write_json, write_jsonl
from toolremask.learned_localizer import (
    build_training_examples_from_case,
    evaluate_localizer,
    stable_bucket,
    train_localizer,
)


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    examples = []
    skipped = []
    for case_file in args.case_file:
        path = _inside(project_root, case_file)
        for case in load_jsonl_cases(path):
            metadata = case.metadata or {}
            initial_text = metadata.get(args.initial_source)
            if not isinstance(initial_text, str) or not initial_text.strip():
                skipped.append({"case_id": case.case_id, "reason": "missing_initial_source", "case_file": str(path)})
                continue
            case_examples = build_training_examples_from_case(
                case_id=case.case_id,
                prompt=case.prompt,
                schema=case.schema,
                gold=case.gold,
                initial_text=initial_text,
                group_key=str(case.gold.get("name") or case.case_id),
            )
            if not case_examples:
                skipped.append({"case_id": case.case_id, "reason": "no_parseable_field_examples", "case_file": str(path)})
                continue
            for example in case_examples:
                example.metadata["case_file"] = str(path.relative_to(project_root))
            examples.extend(case_examples)

    train_examples, eval_examples = _split_examples(
        examples,
        holdout_mod=args.holdout_mod,
        holdout_rem=args.holdout_rem,
    )
    if not train_examples:
        raise SystemExit("no training examples after split")

    model = train_localizer(
        train_examples,
        epochs=args.epochs,
        learning_rate=args.learning_rate,
        l2=args.l2,
        threshold=args.threshold,
        metadata={
            "case_files": args.case_file,
            "initial_source": args.initial_source,
            "holdout_mod": args.holdout_mod,
            "holdout_rem": args.holdout_rem,
            "train_examples": len(train_examples),
            "eval_examples": len(eval_examples),
        },
    )
    model.save(output_dir / "model.json")

    metrics = {
        "total_examples": len(examples),
        "train": evaluate_localizer(model, train_examples),
        "eval": evaluate_localizer(model, eval_examples),
        "skipped_cases": len(skipped),
    }
    write_json(output_dir / "train_metrics.json", metrics, project_root)
    write_jsonl(output_dir / "eval_predictions.jsonl", _prediction_rows(model, eval_examples), project_root)
    write_jsonl(output_dir / "train_examples.jsonl", [example.to_dict() for example in train_examples], project_root)
    write_jsonl(output_dir / "skipped_cases.jsonl", skipped, project_root)
    print(json.dumps({"output_dir": str(output_dir), **metrics}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--case-file", action="append", required=True)
    parser.add_argument("--initial-source", default="vanilla_output")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--holdout-mod", type=int, default=1)
    parser.add_argument("--holdout-rem", type=int, default=0)
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--learning-rate", type=float, default=0.15)
    parser.add_argument("--l2", type=float, default=0.001)
    parser.add_argument("--threshold", type=float)
    return parser.parse_args()


def _inside(root: Path, path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"path outside project root: {resolved}")
    return resolved


def _split_examples(examples, *, holdout_mod: int, holdout_rem: int):
    if holdout_mod <= 1:
        return examples, []
    train = []
    eval_rows = []
    for example in examples:
        if stable_bucket(example.group_key, holdout_mod) == holdout_rem:
            eval_rows.append(example)
        else:
            train.append(example)
    return train, eval_rows


def _prediction_rows(model, examples) -> list[dict[str, Any]]:
    rows = []
    for example in examples:
        score = model.predict_proba(example.features)
        rows.append(
            {
                "case_id": example.case_id,
                "path": example.path,
                "label": example.label,
                "score": round(score, 6),
                "predicted": score >= model.threshold,
                "group_key": example.group_key,
                "metadata": example.metadata,
            }
        )
    return rows


if __name__ == "__main__":
    main()
