from __future__ import annotations

import argparse
import json
from pathlib import Path

from toolremask.audit import audit_prediction_devices, find_paths_outside_root


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    prediction_files = sorted(project_root.glob("results/**/predictions.jsonl"))
    device_failures = []
    for path in prediction_files:
        device_failures.extend([f"{path}: {failure}" for failure in audit_prediction_devices(path)])
    known_paths = [path for path in project_root.glob("**/*") if path.is_file()]
    outside_failures = find_paths_outside_root(known_paths, project_root)
    report = {
        "project_root": str(project_root),
        "prediction_files": [str(path) for path in prediction_files],
        "device_failures": device_failures,
        "outside_path_failures": outside_failures,
        "success": not device_failures and not outside_failures,
    }
    output = project_root / "results/audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    raise SystemExit(0 if report["success"] else 1)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    return parser.parse_args()


if __name__ == "__main__":
    main()
