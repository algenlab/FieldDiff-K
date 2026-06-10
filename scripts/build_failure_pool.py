from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from toolremask.experiment_io import write_jsonl


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    case_file = _inside(project_root, args.case_file)
    predictions_file = _inside(project_root, args.predictions)
    output = _inside(project_root, args.output)
    cases = [json.loads(line) for line in case_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    predictions = [json.loads(line) for line in predictions_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    records = build_failure_pool_records(cases, predictions)
    write_jsonl(output, records, project_root)
    print(json.dumps({"cases": len(records), "output": str(output)}, indent=2))


def build_failure_pool_records(cases: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = {
        row["case_id"]: row
        for row in predictions
        if row.get("method") == "vanilla" and not row.get("success", False)
    }
    records = []
    for case in cases:
        case_id = str(case.get("id") or case.get("case_id") or case.get("question_id"))
        failure = failures.get(case_id)
        if failure is None:
            continue
        metadata = dict(case.get("metadata") or {})
        metadata.update(
            {
                "selected_from": "vanilla_failure_pool",
                "vanilla_error_type": failure.get("error_type"),
                "vanilla_feedback": failure.get("feedback"),
                "vanilla_output": failure.get("final_text") or failure.get("initial_text"),
                "vanilla_initial_text": failure.get("initial_text"),
            }
        )
        records.append({**case, "metadata": metadata})
    return records


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--case-file", required=True)
    parser.add_argument("--predictions", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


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
