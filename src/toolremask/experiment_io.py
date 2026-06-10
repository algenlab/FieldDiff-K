from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def parse_visible_devices(value: str | None) -> list[str]:
    if value is None or value.strip() == "":
        return []
    devices = [item.strip() for item in value.split(",") if item.strip()]
    if len(devices) > 2:
        raise ValueError(f"CUDA_VISIBLE_DEVICES must contain at most two devices, got {value!r}")
    return devices


def ensure_within_project(path: str | Path, project_root: str | Path) -> Path:
    root = Path(project_root).resolve()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"output path is outside project root: {resolved}")
    return resolved


def write_jsonl(path: str | Path, rows: Iterable[dict[str, Any]], project_root: str | Path) -> None:
    output = ensure_within_project(path, project_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: str | Path, payload: Any, project_root: str | Path) -> None:
    output = ensure_within_project(path, project_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
