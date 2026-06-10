from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable


def audit_prediction_devices(path: str | Path) -> list[str]:
    failures = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            devices = record.get("visible_devices", [])
            if len(devices) > 2:
                failures.append(f"line {line_number} uses {len(devices)} visible devices: {devices}")
    return failures


def find_paths_outside_root(paths: Iterable[str | Path], root: str | Path) -> list[str]:
    root_path = Path(root).resolve()
    failures = []
    for path in paths:
        resolved = Path(path).resolve()
        if root_path != resolved and root_path not in resolved.parents:
            failures.append(str(resolved))
    return failures
