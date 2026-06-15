#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import csv
import json
import re
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


VT_BENCHMARK = "VirusTotalMultiple/data/train-00000-of-00001-262ebef4a3cf1d40.parquet"
CVECPE_BENCHMARK = "CVECPEAPIBenchmark/cvecpe_multiapis_nested.csv"
VT_DEFINITION_FILES = [
    "Function_Call_Definitions/VT_Multi (Parallel)/train-00000-of-00001-2e0d76e3c66096da.parquet",
    "Function_Call_Definitions/VT_Multi (Nested)/train-00000-of-00001-2e0d76e3c66096da.parquet",
    "Function_Call_Definitions/VirusTotal/train-00000-of-00001-6c7cee6e92722346.parquet",
]
CVECPE_DEFINITION_FILES = [
    "Function_Call_Definitions/CVECPE_Multi (Nested)/train-00000-of-00001-f7b64d5c8aeb66c7.parquet",
]


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    nexus_root = _inside(project_root, args.nexus_root)
    output = _inside(project_root, args.output)

    rows: list[dict[str, Any]] = []
    if "vt" in args.sources:
        rows.extend(_convert_vt(nexus_root, args.include_nested, args.max_functions_per_case))
    if "cvecpe" in args.sources:
        rows.extend(_convert_cvecpe(nexus_root, args.include_nested, args.max_functions_per_case))
    if args.limit_total is not None:
        rows = rows[: args.limit_total]

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps(_summary(rows, output), ensure_ascii=False, indent=2, sort_keys=True))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--nexus-root", default="data/external/NexusRaven-V2/hf_datasets")
    parser.add_argument("--output", default="data/call_list_nexusraven_pool.jsonl")
    parser.add_argument("--sources", nargs="+", default=["vt", "cvecpe"], choices=["vt", "cvecpe"])
    parser.add_argument("--limit-total", type=int)
    parser.add_argument("--max-functions-per-case", type=int, default=8)
    parser.add_argument("--parallel-only", action="store_true")
    args = parser.parse_args()
    args.include_nested = not args.parallel_only
    return args


def _convert_vt(nexus_root: Path, include_nested: bool, max_functions_per_case: int | None) -> list[dict[str, Any]]:
    definitions = _load_definitions(nexus_root, VT_DEFINITION_FILES)
    schema = _make_ref_compatible_schema({"functions": definitions})
    rows = []
    for index, row in enumerate(pq.read_table(nexus_root / VT_BENCHMARK).to_pylist()):
        calls, nested_edges = _parse_call_expressions(row.get("fncall") or [])
        if not calls or (nested_edges and not include_nested):
            continue
        rows.append(
            {
                "case_id": f"nexusraven_call_list_vt_{index:04d}",
                "prompt": "user: " + str(row.get("generated_question", "")).strip(),
                "schema": _prune_schema_for_calls(schema, calls, max_functions_per_case),
                "gold": {"calls": calls},
                "metadata": {
                    "source_dataset": "NexusRaven-V2",
                    "nexus_domain": "VirusTotalMultiple",
                    "call_count": len(calls),
                    "nested_edges": nested_edges,
                    "call_graph_type": "nested" if nested_edges else "parallel",
                    "original_calls": row.get("fncall") or [],
                },
            }
        )
    return rows


def _convert_cvecpe(nexus_root: Path, include_nested: bool, max_functions_per_case: int | None) -> list[dict[str, Any]]:
    definitions = _load_definitions(nexus_root, CVECPE_DEFINITION_FILES)
    schema = _make_ref_compatible_schema({"functions": definitions})
    rows = []
    with (nexus_root / CVECPE_BENCHMARK).open("r", encoding="utf-8", newline="") as handle:
        for index, row in enumerate(csv.DictReader(handle)):
            expression = str(row.get("Output", "")).strip()
            calls, nested_edges = _parse_call_expressions([expression])
            if not calls or (nested_edges and not include_nested):
                continue
            rows.append(
                {
                    "case_id": f"nexusraven_call_list_cvecpe_{index:04d}",
                    "prompt": "user: " + str(row.get("Input", "")).strip(),
                    "schema": _prune_schema_for_calls(schema, calls, max_functions_per_case),
                    "gold": {"calls": calls},
                    "metadata": {
                        "source_dataset": "NexusRaven-V2",
                        "nexus_domain": "CVECPE_nested",
                        "call_count": len(calls),
                        "nested_edges": nested_edges,
                        "call_graph_type": "nested" if nested_edges else "parallel",
                        "original_calls": [expression],
                    },
                }
            )
    return rows


def _load_definitions(nexus_root: Path, relative_paths: list[str]) -> list[dict[str, Any]]:
    by_name: dict[str, dict[str, Any]] = {}
    for relative_path in relative_paths:
        for row in pq.read_table(nexus_root / relative_path).to_pylist():
            function = _schema_from_signature(str(row["function_calls"]), str(row.get("descriptions", "")))
            if function is not None:
                by_name[function["name"]] = function
    return [by_name[name] for name in sorted(by_name)]


def _schema_from_signature(signature: str, description: str) -> dict[str, Any] | None:
    try:
        module = ast.parse(f"def {signature}:\n    pass\n")
    except SyntaxError:
        return _schema_from_description(signature, description)
    func = module.body[0]
    if not isinstance(func, ast.FunctionDef):
        return None
    properties: dict[str, Any] = {}
    for index, arg in enumerate(func.args.args):
        arg_type = _json_type(arg.annotation)
        arg_description = f"Original parameter `{arg.arg}`."
        properties[arg.arg] = {"type": arg_type, "description": arg_description}
        properties[f"arg{index}"] = {"type": arg_type, "description": f"Positional alias for `{arg.arg}`."}
    return {
        "name": func.name,
        "description": description.strip(),
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": [],
            "additionalProperties": False,
        },
    }


def _schema_from_description(name: str, description: str) -> dict[str, Any] | None:
    name = name.strip()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        return None
    properties: dict[str, Any] = {}
    for index, (arg_name, arg_type) in enumerate(_description_args(description)):
        properties[arg_name] = {"type": arg_type, "description": f"Original parameter `{arg_name}`."}
        properties[f"arg{index}"] = {"type": arg_type, "description": f"Positional alias for `{arg_name}`."}
    return {
        "name": name,
        "description": description.strip(),
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": [],
            "additionalProperties": False,
        },
    }


def _description_args(description: str) -> list[tuple[str, str]]:
    args: list[tuple[str, str]] = []
    for line in description.splitlines():
        match = re.match(r"\s*-\s*([A-Za-z_][A-Za-z0-9_-]*)\s*[:,]\s*([^,()\s]+)", line)
        if not match:
            continue
        arg_name = match.group(1).replace("-", "_")
        arg_type = _normalize_json_type(match.group(2))
        args.append((arg_name, arg_type))
    return args


def _make_ref_compatible_schema(schema: dict[str, Any]) -> dict[str, Any]:
    converted = json.loads(json.dumps(schema, ensure_ascii=False))
    converted["metadata"] = {
        "source_dataset": "NexusRaven-V2",
        "supports_ref_call": True,
        "ref_call_format": {"ref_call": 0},
    }
    for function in converted.get("functions", []):
        parameters = function.get("parameters", {})
        properties = parameters.get("properties", {}) if isinstance(parameters, dict) else {}
        for spec in properties.values():
            if not isinstance(spec, dict):
                continue
            raw_type = _normalize_json_type(spec.get("type", "string"))
            if isinstance(raw_type, list):
                types = raw_type
            else:
                types = [raw_type]
            if "object" not in types:
                types.append("object")
            spec["type"] = types[0] if len(types) == 1 else types
    return converted


def _prune_schema_for_calls(
    schema: dict[str, Any],
    calls: list[dict[str, Any]],
    max_functions: int | None,
) -> dict[str, Any]:
    if max_functions is None:
        return json.loads(json.dumps(schema, ensure_ascii=False))
    functions = [function for function in schema.get("functions", []) if isinstance(function, dict)]
    gold_names = {str(call.get("name")) for call in calls}
    selected = [function for function in functions if function.get("name") in gold_names]
    selected_names = {function.get("name") for function in selected}
    target_count = max(max_functions, len(selected))
    for function in functions:
        if len(selected) >= target_count:
            break
        name = function.get("name")
        if name not in selected_names:
            selected.append(function)
            selected_names.add(name)
    pruned = json.loads(json.dumps(schema, ensure_ascii=False))
    pruned["functions"] = selected
    metadata = pruned.setdefault("metadata", {})
    if isinstance(metadata, dict):
        metadata["schema_pruned"] = True
        metadata["max_functions_per_case"] = max_functions
        metadata["full_domain_function_count"] = len(functions)
    return pruned


def _parse_call_expressions(expressions: list[str]) -> tuple[list[dict[str, Any]], int]:
    calls: list[dict[str, Any]] = []
    nested_edges = 0
    for expression in expressions:
        try:
            tree = ast.parse(str(expression).strip(), mode="eval")
        except SyntaxError:
            continue
        new_calls, new_edges = _flatten_call(tree.body, calls)
        calls.extend(new_calls)
        nested_edges += new_edges
    return calls, nested_edges


def _flatten_call(node: ast.AST, prior_calls: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        return [], 0
    calls: list[dict[str, Any]] = []
    arguments: dict[str, Any] = {}
    nested_edges = 0
    for index, arg in enumerate(node.args):
        if isinstance(arg, ast.Call):
            nested, edges = _flatten_call(arg, prior_calls + calls)
            calls.extend(nested)
            nested_edges += edges + 1
            arguments[f"arg{index}"] = {"ref_call": len(prior_calls) + len(calls) - 1}
        else:
            arguments[f"arg{index}"] = _literal_or_source(arg)
    for keyword in node.keywords:
        if keyword.arg is None:
            continue
        if isinstance(keyword.value, ast.Call):
            nested, edges = _flatten_call(keyword.value, prior_calls + calls)
            calls.extend(nested)
            nested_edges += edges + 1
            arguments[keyword.arg] = {"ref_call": len(prior_calls) + len(calls) - 1}
        else:
            arguments[keyword.arg] = _literal_or_source(keyword.value)
    calls.append({"name": node.func.id, "arguments": arguments})
    return calls, nested_edges


def _literal_or_source(node: ast.AST) -> Any:
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return ast.unparse(node)


def _json_type(annotation: ast.expr | None) -> str:
    if isinstance(annotation, ast.Name):
        return _normalize_json_type(annotation.id)
    if isinstance(annotation, ast.Subscript) and isinstance(annotation.value, ast.Name):
        return _normalize_json_type(annotation.value.id)
    return "string"


def _normalize_json_type(raw_type: Any) -> str:
    if isinstance(raw_type, list):
        raw_type = raw_type[0] if raw_type else "string"
    aliases = {
        "str": "string",
        "int": "integer",
        "float": "number",
        "double": "number",
        "bool": "boolean",
        "list": "array",
        "tuple": "array",
        "set": "array",
        "dict": "object",
    }
    return aliases.get(str(raw_type or "string").lower(), str(raw_type or "string"))


def _summary(rows: list[dict[str, Any]], output: Path) -> dict[str, Any]:
    nested = sum(1 for row in rows if row.get("metadata", {}).get("nested_edges", 0))
    return {
        "output": str(output),
        "cases": len(rows),
        "nested_cases": nested,
        "parallel_cases": len(rows) - nested,
        "gold_calls": sum(len(row.get("gold", {}).get("calls", [])) for row in rows),
    }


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
