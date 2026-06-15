from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from toolremask.experiment_io import write_json
from toolremask.metrics import ExperimentMetrics
from toolremask.report import build_markdown_report


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    input_path = _inside(project_root, args.predictions)
    output_dir = _inside(project_root, args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in input_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    metrics = ExperimentMetrics()
    metrics.rows = rows
    summary = metrics.summary_by_method()
    write_json(output_dir / "metrics.json", summary, project_root)
    _write_csv(output_dir / "metrics.csv", summary)
    (output_dir / "report.md").write_text(build_markdown_report(summary, rows), encoding="utf-8")
    print(json.dumps({"rows": len(rows), "output_dir": str(output_dir)}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--predictions", default="results/smoke/predictions.jsonl")
    parser.add_argument("--output-dir", default="results/report")
    return parser.parse_args()


def _inside(root: Path, path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"path outside project root: {resolved}")
    return resolved


def _write_csv(path: Path, summary: dict) -> None:
    metric_keys = sorted({key for metrics in summary.values() for key in metrics})
    columns = ["method"] + metric_keys
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for method, metrics in sorted(summary.items()):
            writer.writerow({"method": method, **metrics})


if __name__ == "__main__":
    main()
