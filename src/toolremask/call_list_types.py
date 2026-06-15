from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .types import ErrorType


@dataclass
class CallListValidationReport:
    success: bool
    error_type: ErrorType
    feedback: str
    parsed_calls: list[dict[str, Any]] = field(default_factory=list)
    parse_success: bool = True
    call_count_correct: bool = True
    alignment: dict[int, int] = field(default_factory=dict)
    missing_paths: list[str] = field(default_factory=list)
    invalid_paths: list[str] = field(default_factory=list)
    mismatched_paths: list[str] = field(default_factory=list)

