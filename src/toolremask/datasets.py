from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class BFCLCase:
    case_id: str
    prompt: str
    schema: dict[str, Any]
    gold: dict[str, Any]
    metadata: dict[str, Any] | None = None


def load_jsonl_cases(path: str | Path) -> list[BFCLCase]:
    cases = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            cases.append(_normalize_record(record))
    return cases


def load_bfcl_category(
    question_path: str | Path,
    answer_path: str | Path,
    limit: int | None = None,
) -> list[BFCLCase]:
    questions = [_normalize_question_record(record) for record in _read_jsonl(question_path)]
    answers = {record["id"]: record for record in _read_jsonl(answer_path)}
    cases = []
    for question in questions[:limit]:
        answer = answers.get(question["id"], {})
        schema = {"functions": _normalize_functions(question["function"])}
        gold = _gold_from_possible_answer(answer.get("ground_truth", []), schema)
        cases.append(
            BFCLCase(
                case_id=question["id"],
                prompt=_messages_to_prompt(question["messages"]),
                schema=schema,
                gold=gold,
                metadata={"category": Path(question_path).stem},
            )
        )
    return cases


def write_repair_bench(path: str | Path, records: Iterable[dict[str, Any]]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for record in records:
            case = record["case"]
            payload = {
                "case_id": case.case_id,
                "prompt": case.prompt,
                "tool_schema": case.schema,
                "gold_tool_call": case.gold,
                "vanilla_dlm_output": record["vanilla_output"],
                "error_type": record["error_type"],
                "validator_feedback": record["validator_feedback"],
            }
            handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def _normalize_record(record: dict[str, Any]) -> BFCLCase:
    case_id = str(record.get("id") or record.get("case_id") or record.get("question_id"))
    prompt = record.get("prompt") or _question_to_prompt(record.get("question")) or _messages_to_prompt(record.get("messages", []))
    tools = record.get("tools") or record.get("tool_schema") or record.get("functions") or record.get("function") or []
    gold = record.get("answer") or record.get("gold") or record.get("gold_tool_call") or record.get("ground_truth")
    if isinstance(gold, list):
        gold = gold[0] if gold else {}
    metadata = None
    if "metadata" in record:
        metadata = record.get("metadata") or {}
    if "offline_outputs" in record or "execution_error" in record:
        metadata = {
            **(metadata or {}),
            "offline_outputs": record.get("offline_outputs", {}),
            "execution_error": record.get("execution_error"),
        }
    return BFCLCase(
        case_id=case_id,
        prompt=str(prompt),
        schema={"functions": _normalize_functions(tools)},
        gold=_normalize_gold(gold),
        metadata=metadata,
    )


def _normalize_functions(tools: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(tools, dict):
        tools = tools.get("functions", [])
    functions = []
    for tool in tools:
        function = tool.get("function", tool)
        normalized = {
            "name": function.get("name"),
            "parameters": function.get("parameters", {"type": "object", "properties": {}}),
        }
        if function.get("description") is not None:
            normalized["description"] = function.get("description")
        functions.append(normalized)
    return functions


def _normalize_gold(gold: Any) -> dict[str, Any]:
    if isinstance(gold, str):
        try:
            gold = json.loads(gold)
        except json.JSONDecodeError:
            return {"name": gold, "arguments": {}}
    if not isinstance(gold, dict):
        return {"name": "", "arguments": {}}
    if "name" in gold and "arguments" in gold:
        normalized = {"name": gold["name"], "arguments": gold.get("arguments") or {}}
        if "_allowed_arguments" in gold:
            normalized["_allowed_arguments"] = gold["_allowed_arguments"]
        return normalized
    if len(gold) == 1:
        name, arguments = next(iter(gold.items()))
        return {"name": name, "arguments": {key: _pick_value(value) for key, value in (arguments or {}).items()}}
    return {"name": gold.get("function", ""), "arguments": gold.get("parameters", {})}


def _normalize_question_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(record["id"]),
        "messages": _question_to_messages(record.get("question")),
        "function": record.get("function", []),
    }


def _gold_from_possible_answer(ground_truth: Any, schema: dict[str, Any]) -> dict[str, Any]:
    if isinstance(ground_truth, list):
        ground_truth = ground_truth[0] if ground_truth else {}
    if not isinstance(ground_truth, dict) or not ground_truth:
        return {"name": "", "arguments": {}}
    name, raw_args = next(iter(ground_truth.items()))
    function = next((item for item in schema["functions"] if item.get("name") == name), {})
    required = set((function.get("parameters") or {}).get("required", []))
    normalized_args = {}
    allowed_args = {}
    for key, values in (raw_args or {}).items():
        allowed_args[key] = values if isinstance(values, list) else [values]
        if key not in required and isinstance(values, list) and any(_is_empty_optional(value) for value in values):
            continue
        normalized_args[key] = _pick_value(values)
    return {"name": name, "arguments": normalized_args, "_allowed_arguments": allowed_args}


def _pick_value(value: Any) -> Any:
    if isinstance(value, list):
        for item in value:
            if not _is_empty_optional(item):
                return item
        return value[0] if value else None
    return value


def _is_empty_optional(value: Any) -> bool:
    return value is None or value == ""


def _question_to_prompt(question: Any) -> str | None:
    messages = _question_to_messages(question)
    if not messages:
        return None
    return _messages_to_prompt(messages)


def _question_to_messages(question: Any) -> list[dict[str, Any]]:
    if not question:
        return []
    if isinstance(question, list) and question and isinstance(question[0], list):
        return question[0]
    if isinstance(question, list):
        return question
    if isinstance(question, str):
        return [{"role": "user", "content": question}]
    return []


def _messages_to_prompt(messages: list[dict[str, Any]]) -> str:
    parts = []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        parts.append(f"{role}: {content}")
    return "\n".join(parts)


def _read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]
