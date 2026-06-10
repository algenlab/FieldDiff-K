from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ErrorType(str, Enum):
    NONE = "none"
    JSON_SYNTAX = "json_syntax"
    SCHEMA = "schema_error"
    FUNCTION_SELECTION = "function_selection_error"
    MISSING_REQUIRED_ARG = "missing_required_arg"
    EXECUTION = "execution_error"
    SEMANTIC_MISMATCH = "semantic_mismatch"


@dataclass(frozen=True)
class RepairSpan:
    start: int
    end: int
    label: str

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError(f"invalid repair span: {self.start}:{self.end}")


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "arguments": self.arguments}


@dataclass
class ValidationReport:
    success: bool
    error_type: ErrorType
    feedback: str
    parsed_call: ToolCall | None = None
    spans: list[RepairSpan] = field(default_factory=list)
    missing_args: list[str] = field(default_factory=list)
    invalid_args: list[str] = field(default_factory=list)
    mismatched_args: list[str] = field(default_factory=list)
    extra_args: list[str] = field(default_factory=list)


@dataclass
class GenerationResult:
    text: str
    latency_s: float = 0.0
    trace: dict[str, Any] = field(default_factory=dict)


@dataclass
class RepairResult:
    method: str
    initial_text: str
    final_text: str
    final_report: ValidationReport
    rounds: int
    latency_s: float
    history: list[dict[str, Any]] = field(default_factory=list)
