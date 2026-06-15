from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from toolremask.validation import validate_tool_call


DATASETS = ("openfunctions", "apibench", "toolbench", "wildtoolbench")


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    output_dir = project_root / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    selected = DATASETS if args.dataset == "all" else (args.dataset,)
    stats = {}
    for dataset in selected:
        records = list(build_dataset(dataset, project_root))
        if args.max_cases is not None:
            records = records[: args.max_cases]
        output_path = output_dir / f"{dataset}_singlecall_pool.jsonl"
        write_jsonl(output_path, records)
        stats[dataset] = summarize_records(records)
        print(json.dumps({"dataset": dataset, "output": str(output_path), **stats[dataset]}, ensure_ascii=False, indent=2))

    if args.write_configs:
        config_paths = write_configs(project_root, output_dir, selected)
        print(json.dumps({"configs": [str(path) for path in config_paths]}, ensure_ascii=False, indent=2))
    if args.write_gold_configs:
        config_paths = write_gold_configs(project_root, output_dir, selected)
        print(json.dumps({"gold_configs": [str(path) for path in config_paths]}, ensure_ascii=False, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--output-dir", default="data/external_repair_pools")
    parser.add_argument("--dataset", choices=("all", *DATASETS), default="all")
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--write-configs", action="store_true")
    parser.add_argument("--write-gold-configs", action="store_true")
    return parser.parse_args()


def build_dataset(dataset: str, project_root: Path) -> Iterable[dict[str, Any]]:
    if dataset == "openfunctions":
        return build_openfunctions(project_root)
    if dataset == "apibench":
        return build_apibench(project_root)
    if dataset == "toolbench":
        return build_toolbench(project_root)
    if dataset == "wildtoolbench":
        return build_wildtoolbench(project_root)
    raise ValueError(f"unsupported dataset: {dataset}")


def build_openfunctions(project_root: Path) -> list[dict[str, Any]]:
    path = project_root / "external/gorilla/openfunctions/openfunctions-v1/gorilla_openfunctions_v1_test.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    records = []
    for index, row in enumerate(rows):
        function = row.get("function") or {}
        name = str(function.get("api_call") or function.get("name") or "")
        parameters = normalize_parameters(function.get("parameters") or {})
        parsed = parse_python_call(str(row.get("model_answer") or ""))
        if not parsed:
            continue
        gold_name, arguments = parsed
        if gold_name != name:
            name = gold_name
        arguments = coerce_arguments(arguments, parameters)
        record = make_record(
            case_id=f"openfunctions_{index:04d}",
            prompt=str(row.get("question") or ""),
            tools=[
                {
                    "name": name,
                    "description": function.get("description") or function.get("name") or name,
                    "parameters": parameters,
                }
            ],
            gold={"name": name, "arguments": arguments},
            metadata={
                "source_dataset": "OpenFunctions-v1",
                "source_path": str(path.relative_to(project_root)),
                "source_index": index,
                "original_function_name": function.get("name"),
            },
        )
        if gold_self_valid(record):
            records.append(record)
    return records


def build_apibench(project_root: Path) -> list[dict[str, Any]]:
    base = project_root / "external/gorilla/data/apibench"
    files = [
        base / "torchhub_eval.json",
        base / "tensorflow_eval.json",
        base / "huggingface_eval.json",
    ]
    records = []
    for path in files:
        provider = path.stem.removesuffix("_eval")
        with path.open("r", encoding="utf-8") as handle:
            for index, line in enumerate(handle):
                if not line.strip():
                    continue
                row = json.loads(line)
                parsed = parse_python_call(str(row.get("api_call") or ""))
                if not parsed:
                    continue
                name, arguments = parsed
                parameters = schema_from_arguments(arguments)
                api_data = row.get("api_data") or {}
                prompt = extract_apibench_instruction(str(row.get("code") or ""))
                description = api_data.get("description") or api_data.get("functionality") or name
                record = make_record(
                    case_id=f"apibench_{provider}_{index:05d}",
                    prompt=prompt,
                    tools=[{"name": name, "description": description, "parameters": parameters}],
                    gold={"name": name, "arguments": arguments},
                    metadata={
                        "source_dataset": "Gorilla APIBench",
                        "provider": row.get("provider") or provider,
                        "source_path": str(path.relative_to(project_root)),
                        "source_index": index,
                        "api_domain": api_data.get("domain"),
                    },
                )
                if gold_self_valid(record):
                    records.append(record)
    return records


def build_toolbench(project_root: Path) -> list[dict[str, Any]]:
    path = project_root / "data/external/ToolBench/hf_mirrors/tuandunghcmut__toolbench-v1/data/validation-00000-of-00001.parquet"
    df = pd.read_parquet(path)
    records = []
    for row_index, row in df.iterrows():
        conversations = normalize_toolbench_conversation(row["conversations"])
        tools = extract_toolbench_tools(conversations)
        if not tools:
            continue
        for message_index, message in enumerate(conversations):
            if message["role"] != "assistant":
                continue
            parsed = parse_toolbench_action(message["content"])
            if not parsed:
                continue
            name, arguments = parsed
            if name.lower() == "finish":
                continue
            local_tools = ensure_function_in_tools(tools, name, arguments)
            prompt = build_toolbench_prompt(conversations, message_index)
            record = make_record(
                case_id=f"toolbench_{row_index:04d}_{message_index:02d}",
                prompt=prompt,
                tools=local_tools,
                gold={"name": name, "arguments": arguments},
                metadata={
                    "source_dataset": "ToolBench validation trajectory",
                    "source_path": str(path.relative_to(project_root)),
                    "source_row": int(row_index),
                    "source_id": str(row.get("id", "")),
                    "message_index": int(message_index),
                    "trajectory_derived": True,
                },
            )
            if gold_self_valid(record):
                records.append(record)
    return records


def build_wildtoolbench(project_root: Path) -> list[dict[str, Any]]:
    path = project_root / "data/external/WildToolBench/wild-tool-bench/data/Wild-Tool-Bench.jsonl"
    records = []
    with path.open("r", encoding="utf-8") as handle:
        for row_index, line in enumerate(handle):
            if not line.strip():
                continue
            row = json.loads(line)
            tools = normalize_tools(row.get("english_tools") or row.get("tools") or [])
            answer_list = row.get("english_answer_list") or row.get("answer_list") or []
            for turn_index, actions in enumerate(answer_list):
                if not isinstance(actions, list):
                    continue
                for action_index, action_record in enumerate(actions):
                    action = action_record.get("action") if isinstance(action_record, dict) else None
                    if not isinstance(action, dict):
                        continue
                    name = action.get("name")
                    arguments = action.get("arguments") or {}
                    if not isinstance(name, str) or name == "prepare_to_answer" or not isinstance(arguments, dict):
                        continue
                    local_tools = ensure_function_in_tools(tools, name, arguments)
                    prompt = build_wildtoolbench_prompt(row, turn_index, actions[:action_index])
                    record = make_record(
                        case_id=f"wildtoolbench_{row_index:04d}_{turn_index:02d}_{action_index:02d}",
                        prompt=prompt,
                        tools=local_tools,
                        gold={"name": name, "arguments": arguments},
                        metadata={
                            "source_dataset": "WildToolBench trajectory",
                            "source_path": str(path.relative_to(project_root)),
                            "source_row": int(row_index),
                            "source_id": row.get("id"),
                            "turn_index": int(turn_index),
                            "action_index": int(action_index),
                            "dependency_list": action_record.get("dependency_list", []),
                            "trajectory_derived": True,
                        },
                    )
                    if gold_self_valid(record):
                        records.append(record)
    return records


def normalize_toolbench_conversation(raw: Any) -> list[dict[str, str]]:
    roles = raw.get("from", []) if isinstance(raw, dict) else []
    values = raw.get("value", []) if isinstance(raw, dict) else []
    normalized = []
    for role, value in zip(list(roles), list(values)):
        normalized.append({"role": str(role), "content": str(value)})
    return normalized


def extract_toolbench_tools(conversations: list[dict[str, str]]) -> list[dict[str, Any]]:
    system = next((message["content"] for message in conversations if message["role"] == "system"), "")
    marker = "Specifically, you have access to the following APIs:"
    start = system.find(marker)
    if start < 0:
        return []
    bracket_start = system.find("[", start)
    if bracket_start < 0:
        return []
    literal = extract_balanced(system, bracket_start, "[", "]")
    if literal is None:
        return []
    try:
        functions = ast.literal_eval(literal)
    except (SyntaxError, ValueError):
        return []
    return normalize_tools(functions)


def parse_toolbench_action(text: str) -> tuple[str, dict[str, Any]] | None:
    match = re.search(r"Action:\s*(?P<name>[^\n]+)\s*Action Input:\s*(?P<input>.*)\s*$", text, flags=re.DOTALL)
    if not match:
        return None
    name = match.group("name").strip()
    raw_input = match.group("input").strip()
    arguments = parse_loose_mapping(raw_input)
    if arguments is None:
        return None
    return name, arguments


def build_toolbench_prompt(conversations: list[dict[str, str]], message_index: int, max_chars: int = 5000) -> str:
    lines = ["ToolBench trajectory context before the next tool call:"]
    for message in conversations[:message_index]:
        role = message["role"]
        if role == "system":
            task = extract_between(message["content"], "Task description:", "You have access")
            if task:
                lines.append("system task: " + compact_text(task))
            continue
        lines.append(f"{role}: {compact_text(message['content'])}")
    return tail_chars("\n".join(lines), max_chars)


def build_wildtoolbench_prompt(row: dict[str, Any], turn_index: int, prior_actions: list[dict[str, Any]], max_chars: int = 5000) -> str:
    tasks = row.get("english_tasks") or row.get("tasks") or []
    messages = row.get("english_messages") or row.get("messages") or []
    lines = [
        "WildToolBench trajectory context before the next tool call:",
        f"environment: {row.get('english_env_info') or row.get('env_info') or ''}",
    ]
    if isinstance(messages, list) and messages:
        lines.append("conversation:")
        for item in messages[: max(1, turn_index * 3 + 1)]:
            if isinstance(item, dict):
                lines.append(f"{item.get('role', 'message')}: {compact_text(str(item.get('content', '')))}")
    if turn_index < len(tasks):
        lines.append("current user turn: " + compact_text(str(tasks[turn_index])))
    if prior_actions:
        lines.append("previous tool actions in this turn:")
        for action_record in prior_actions:
            action = action_record.get("action", {}) if isinstance(action_record, dict) else {}
            observation = action_record.get("observation", "") if isinstance(action_record, dict) else ""
            lines.append(json.dumps({"action": action, "observation": observation}, ensure_ascii=False, sort_keys=True)[:1200])
    return tail_chars("\n".join(lines), max_chars)


def parse_python_call(text: str) -> tuple[str, dict[str, Any]] | None:
    expression = text.strip()
    if not expression:
        return None
    try:
        tree = ast.parse(expression)
    except SyntaxError:
        expression = strip_assignment(expression)
        try:
            tree = ast.parse(expression)
        except SyntaxError:
            return None
    node: ast.AST | None = None
    if len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr):
        node = tree.body[0].value
    elif len(tree.body) == 1 and isinstance(tree.body[0], ast.Assign):
        node = tree.body[0].value
    if not isinstance(node, ast.Call):
        return None
    name = dotted_name(node.func)
    if not name:
        return None
    arguments: dict[str, Any] = {}
    for index, arg in enumerate(node.args):
        arguments[f"arg{index}"] = literal_or_source(arg)
    for keyword in node.keywords:
        if keyword.arg is None:
            continue
        arguments[keyword.arg] = literal_or_source(keyword.value)
    return name, arguments


def strip_assignment(text: str) -> str:
    if "=" not in text:
        return text
    left, right = text.split("=", 1)
    if re.fullmatch(r"\s*[A-Za-z_][A-Za-z0-9_]*\s*", left):
        return right.strip()
    return text


def dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return None


def literal_or_source(node: ast.AST) -> Any:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return ast.unparse(node)
    if isinstance(value, tuple):
        return list(value)
    return value


def normalize_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized = []
    for tool in tools:
        function = tool.get("function", tool) if isinstance(tool, dict) else {}
        if not isinstance(function, dict):
            continue
        name = function.get("name")
        if not isinstance(name, str):
            continue
        normalized.append(
            {
                "name": name,
                "description": function.get("description") or name,
                "parameters": normalize_parameters(function.get("parameters") or {}),
            }
        )
    return normalized


def normalize_parameters(parameters: dict[str, Any]) -> dict[str, Any]:
    normalized = copy.deepcopy(parameters) if isinstance(parameters, dict) else {}
    normalized["type"] = normalize_json_type(normalized.get("type", "object"))
    properties = normalized.get("properties")
    if not isinstance(properties, dict):
        properties = {}
    normalized_properties = {}
    for name, spec in properties.items():
        spec = copy.deepcopy(spec) if isinstance(spec, dict) else {}
        spec["type"] = normalize_json_type(spec.get("type", "string"))
        if spec["type"] == "array" and "items" not in spec:
            spec["items"] = {"type": "string"}
        normalized_properties[str(name)] = spec
    normalized["properties"] = normalized_properties
    required = normalized.get("required") or []
    normalized["required"] = [str(item) for item in required if isinstance(item, str)]
    return normalized


def normalize_json_type(raw_type: Any) -> str | list[str]:
    if isinstance(raw_type, list):
        return [normalize_json_type(item) for item in raw_type if item]
    aliases = {"dict": "object", "float": "number", "double": "number", "None": "string", "null": "string"}
    return aliases.get(str(raw_type or "string"), str(raw_type or "string"))


def schema_from_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    properties = {}
    for name, value in arguments.items():
        spec = {"type": infer_json_type(value)}
        if isinstance(value, list):
            spec["items"] = {"type": infer_json_type(value[0]) if value else "string"}
        properties[name] = spec
    return {"type": "object", "properties": properties, "required": list(arguments), "additionalProperties": False}


def infer_json_type(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return "string"


def coerce_arguments(arguments: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    properties = parameters.get("properties") if isinstance(parameters, dict) else {}
    if not isinstance(properties, dict):
        return arguments
    coerced = {}
    for key, value in arguments.items():
        spec = properties.get(key) if isinstance(properties.get(key), dict) else {}
        expected = normalize_json_type(spec.get("type", infer_json_type(value)))
        coerced[key] = coerce_value(value, expected)
    return coerced


def coerce_value(value: Any, expected: str | list[str]) -> Any:
    if isinstance(expected, list):
        return coerce_value(value, expected[0] if expected else infer_json_type(value))
    if expected == "array" and not isinstance(value, list):
        return [value]
    if expected == "integer" and isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        return int(value)
    if expected == "number" and isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    if expected == "boolean" and isinstance(value, str) and value.lower() in {"true", "false"}:
        return value.lower() == "true"
    return value


def ensure_function_in_tools(tools: list[dict[str, Any]], name: str, arguments: dict[str, Any]) -> list[dict[str, Any]]:
    if any(tool.get("name") == name for tool in tools):
        return tools
    return [
        *tools,
        {
            "name": name,
            "description": f"Inferred tool schema for trajectory action `{name}`.",
            "parameters": schema_from_arguments(arguments),
        },
    ]


def make_record(
    case_id: str,
    prompt: str,
    tools: list[dict[str, Any]],
    gold: dict[str, Any],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "prompt": prompt,
        "tools": tools,
        "gold": gold,
        "metadata": metadata,
    }


def gold_self_valid(record: dict[str, Any]) -> bool:
    text = json.dumps(record["gold"], ensure_ascii=False, separators=(",", ":"))
    schema = {"functions": normalize_tools(record["tools"])}
    return validate_tool_call(text, schema, gold=record["gold"]).success


def summarize_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    functions = {record["gold"]["name"] for record in records}
    required_counts = []
    for record in records:
        function = next((tool for tool in record["tools"] if tool.get("name") == record["gold"]["name"]), {})
        required_counts.append(len(((function.get("parameters") or {}).get("required") or [])))
    return {
        "cases": len(records),
        "functions": len(functions),
        "avg_required_args": round(sum(required_counts) / len(required_counts), 4) if required_counts else 0.0,
    }


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def write_configs(project_root: Path, pool_dir: Path, datasets: Iterable[str]) -> list[Path]:
    config_paths = []
    model_configs = {
        "llada": {
            "mode": "llada",
            "model": {
                "name": "models/GSAI-ML__LLaDA-8B-Instruct",
                "gen_length": 128,
                "steps": 128,
                "block_length": 32,
                "temperature": 0.0,
            },
        },
        "dream": {
            "mode": "dream",
            "model": {
                "name": "models/Dream-org__Dream-v0-Instruct-7B",
                "max_new_tokens": 192,
                "steps": 128,
                "temperature": 0.0,
                "seed": 0,
            },
        },
    }
    for dataset in datasets:
        case_file = str((pool_dir / f"{dataset}_singlecall_pool.jsonl").relative_to(project_root))
        for model_name, model_config in model_configs.items():
            config = {
                "name": f"external_{dataset}_{model_name}_nogold_repair",
                "mode": model_config["mode"],
                "case_file": case_file,
                "max_rounds": 3,
                "use_gold_feedback": False,
                "evaluate_with_gold": True,
                "nogold_grounding_mode": "both",
                "fielddiff_lite": {
                    "max_risk_fields": 2,
                    "enable_instability": True,
                    "instability_top_fields": 2,
                    "function_margin": 0.2,
                    "weights": {
                        "schema": 1.0,
                        "grounding": 1.0,
                        "function": 0.8,
                        "instability": 0.5,
                        "proxy": 0.5,
                    },
                },
                "methods": ["vanilla", "full_regen", "fielddiff_validator_remask", "fielddiff_lite"],
                "model": model_config["model"],
            }
            path = project_root / "configs" / f"experiment_external_{dataset}_{model_name}_nogold_repair.json"
            path.write_text(json.dumps(config, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            config_paths.append(path)
    return config_paths


def write_gold_configs(project_root: Path, pool_dir: Path, datasets: Iterable[str]) -> list[Path]:
    config_paths = []
    model_configs = {
        "llada": {
            "mode": "llada",
            "model": {
                "name": "models/GSAI-ML__LLaDA-8B-Instruct",
                "gen_length": 128,
                "steps": 128,
                "block_length": 32,
                "temperature": 0.0,
            },
        },
        "dream": {
            "mode": "dream",
            "model": {
                "name": "models/Dream-org__Dream-v0-Instruct-7B",
                "max_new_tokens": 192,
                "steps": 128,
                "temperature": 0.0,
                "seed": 0,
            },
        },
    }
    for dataset in datasets:
        case_file = str((pool_dir / f"{dataset}_singlecall_pool.jsonl").relative_to(project_root))
        for model_name, model_config in model_configs.items():
            config = {
                "name": f"external_{dataset}_{model_name}_gold_localized_repair",
                "mode": model_config["mode"],
                "case_file": case_file,
                "max_rounds": 3,
                "use_gold_feedback": True,
                "evaluate_with_gold": True,
                "nogold_grounding_mode": "off",
                "methods": ["vanilla", "full_regen", "fielddiff_validator_remask"],
                "model": model_config["model"],
            }
            path = project_root / "configs" / f"experiment_external_{dataset}_{model_name}_gold_localized_repair.json"
            path.write_text(json.dumps(config, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            config_paths.append(path)
    return config_paths


def extract_apibench_instruction(text: str) -> str:
    match = re.search(r"###Instruction:\s*(.*?)\s*###Output:", text, flags=re.DOTALL)
    return compact_text(match.group(1)) if match else compact_text(text)


def parse_loose_mapping(text: str) -> dict[str, Any] | None:
    raw = text.strip()
    if not raw:
        return {}
    for candidate in (raw, extract_balanced(raw, raw.find("{"), "{", "}") if "{" in raw else None):
        if not candidate:
            continue
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            try:
                value = ast.literal_eval(candidate)
            except (SyntaxError, ValueError):
                continue
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            nested = parse_loose_mapping(value)
            if nested is not None:
                return nested
    return None


def extract_balanced(text: str, start: int, open_char: str, close_char: str) -> str | None:
    if start < 0 or start >= len(text) or text[start] != open_char:
        return None
    depth = 0
    quote: str | None = None
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if quote:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"'}:
            quote = char
        elif char == open_char:
            depth += 1
        elif char == close_char:
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def extract_between(text: str, start_marker: str, end_marker: str) -> str:
    start = text.find(start_marker)
    if start < 0:
        return ""
    start += len(start_marker)
    end = text.find(end_marker, start)
    return text[start : end if end >= 0 else len(text)]


def compact_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def tail_chars(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[-max_chars:]


def stable_hash(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha1(encoded).hexdigest()[:12]


if __name__ == "__main__":
    main()
