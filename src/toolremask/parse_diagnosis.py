from __future__ import annotations

import re
from collections import Counter
from typing import Any, Iterable


ASSIGNMENT_RE = re.compile(r"\s*((?:arguments\.)?[A-Za-z0-9_.$-]+)\s*=\s*(.*?)\s*$")


def iter_parse_records(row: dict[str, Any]) -> Iterable[dict[str, Any]]:
    case_id = str(row.get("case_id", ""))
    method = str(row.get("method", ""))
    for event in row.get("history") or []:
        if not isinstance(event, dict):
            continue
        records = event.get("records")
        if isinstance(records, list):
            for index, record in enumerate(records):
                if isinstance(record, dict):
                    yield _with_context(record, row, event, case_id, method, index)
        elif "requested_fields" in event:
            yield _with_context(event, row, event, case_id, method, None)


def summarize_parse_records(rows: list[dict[str, Any]]) -> dict[str, Any]:
    records = [record for row in rows for record in iter_parse_records(row)]
    failed_records = [record for record in records if record_needs_diagnosis(record)]
    category_counts = Counter(categorize_parse_record(record) for record in failed_records)
    rows_with_failure = {record["case_id"] for record in failed_records}
    requested = sum(len(record.get("requested_fields") or []) for record in records)
    parsed = sum(len(record.get("parsed_fields") or []) for record in records)
    row_parse_rates = [float(row["field_parse_success_rate"]) for row in rows if isinstance(row.get("field_parse_success_rate"), (int, float))]
    return {
        "rows": len(rows),
        "records": len(records),
        "failed_records": len(failed_records),
        "rows_with_parse_failure": len(rows_with_failure),
        "requested_fields": requested,
        "parsed_fields": parsed,
        "global_field_parse_success_rate": round(parsed / requested, 6) if requested else 0.0,
        "row_mean_field_parse_success_rate": round(sum(row_parse_rates) / len(row_parse_rates), 6) if row_parse_rates else 0.0,
        "category_counts": dict(sorted(category_counts.items())),
    }


def record_needs_diagnosis(record: dict[str, Any]) -> bool:
    requested = set(record.get("requested_fields") or [])
    parsed = set(record.get("parsed_fields") or [])
    errors = dict(record.get("parse_errors") or {})
    return bool(errors or (requested - parsed))


def categorize_parse_record(record: dict[str, Any]) -> str:
    errors = dict(record.get("parse_errors") or {})
    if errors:
        return "value_format_error"

    raw = str(record.get("raw_completion") or "")
    requested = set(str(path) for path in (record.get("requested_fields") or []))
    parsed = set(str(path) for path in (record.get("parsed_fields") or []))
    if not requested - parsed:
        return "parsed"
    if not raw.strip():
        return "empty_output"
    if _looks_json_or_tool_call(raw):
        return "json_or_tool_call_output"

    assignment_paths = [_normalize_path(match.group(1)) for match in _assignment_matches(raw)]
    if not assignment_paths:
        if _looks_explanatory(raw):
            return "explanatory_text"
        return "no_assignment_format"
    if not any(_matches_requested(path, requested) for path in assignment_paths):
        return "field_name_mismatch"
    if _has_explanatory_non_assignment_line(raw):
        return "explanatory_text"
    return "partial_parse_missing_requested"


def compact_raw_completion(raw: str, limit: int = 180) -> str:
    compact = " ".join(str(raw or "").split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3] + "..."


def _with_context(
    record: dict[str, Any],
    row: dict[str, Any],
    event: dict[str, Any],
    case_id: str,
    method: str,
    record_index: int | None,
) -> dict[str, Any]:
    enriched = dict(record)
    enriched["case_id"] = case_id
    enriched["method"] = method
    enriched["round"] = event.get("round", "")
    enriched["record_index"] = "" if record_index is None else record_index
    enriched["row_success"] = bool(row.get("repair_success", row.get("success", False)))
    enriched["row_error_type"] = row.get("error_type", "")
    enriched["prompt"] = row.get("prompt", "")
    return enriched


def _assignment_matches(raw: str) -> list[re.Match[str]]:
    return [match for line in raw.splitlines() if (match := ASSIGNMENT_RE.match(line))]


def _normalize_path(path: str) -> str:
    return path if path.startswith("arguments.") or path == "name" else f"arguments.{path}"


def _matches_requested(path: str, requested: set[str]) -> bool:
    normalized = _normalize_path(path)
    if normalized in requested:
        return True
    bare = normalized.removeprefix("arguments.")
    return bare in requested


def _looks_json_or_tool_call(raw: str) -> bool:
    stripped = raw.strip()
    if stripped.startswith("```"):
        stripped = _strip_code_fence(stripped)
    if stripped.startswith("{") and stripped.endswith("}"):
        return True
    return '"name"' in stripped and '"arguments"' in stripped


def _strip_code_fence(value: str) -> str:
    lines = value.splitlines()
    if len(lines) >= 2 and lines[0].lstrip().startswith("```"):
        if lines[-1].strip().startswith("```"):
            lines = lines[1:-1]
        else:
            lines = lines[1:]
    return "\n".join(lines).strip()


def _looks_explanatory(raw: str) -> bool:
    lowered = raw.lower()
    explanation_markers = [
        "the ",
        "should",
        "because",
        "i ",
        "we ",
        "correct",
        "answer",
        "字段",
        "应该",
        "解释",
    ]
    return any(marker in lowered for marker in explanation_markers)


def _has_explanatory_non_assignment_line(raw: str) -> bool:
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped and not ASSIGNMENT_RE.match(stripped) and _looks_explanatory(stripped):
            return True
    return False
