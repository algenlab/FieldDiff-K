from __future__ import annotations

import argparse
import json
from pathlib import Path

from toolremask.datasets import load_bfcl_category
from toolremask.experiment_io import write_jsonl


DEFAULT_CATEGORIES = ["simple_python", "multiple", "parallel"]


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    bfcl_data = project_root / "external/gorilla/berkeley-function-call-leaderboard/bfcl_eval/data"
    rows = []
    for category in args.categories.split(","):
        category = category.strip()
        if not category:
            continue
        question_path = bfcl_data / f"BFCL_v4_{category}.json"
        answer_path = bfcl_data / "possible_answer" / f"BFCL_v4_{category}.json"
        cases = load_bfcl_category(question_path, answer_path, limit=args.limit_per_category)
        for case in cases:
            rows.append(
                {
                    "id": case.case_id,
                    "prompt": case.prompt,
                    "functions": case.schema["functions"],
                    "answer": case.gold,
                    "metadata": {"category": category},
                }
            )
    write_jsonl(args.output, rows, project_root)
    print(json.dumps({"cases": len(rows), "output": str((project_root / args.output).resolve())}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--categories", default=",".join(DEFAULT_CATEGORIES))
    parser.add_argument("--limit-per-category", type=int, default=5)
    parser.add_argument("--output", default="data/bfcl_v4_real_subset.jsonl")
    return parser.parse_args()


if __name__ == "__main__":
    main()
