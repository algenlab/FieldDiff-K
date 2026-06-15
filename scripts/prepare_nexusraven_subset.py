from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


DOMAIN_FILES = {
    "VirusTotal": {
        "benchmark": "VirusTotalBenchmark/data/train-00000-of-00001.parquet",
        "definitions": "Function_Call_Definitions/VirusTotal/train-00000-of-00001-6c7cee6e92722346.parquet",
    },
    "OTX": {
        "benchmark": "OTXAPIBenchmark/data/train-00000-of-00001.parquet",
        "definitions": "Function_Call_Definitions/OTX/train-00000-of-00001-f0410e44f5a7bc2d.parquet",
    },
}


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    nexus_root = _inside(project_root, args.nexus_root)
    output = _inside(project_root, args.output)

    records: list[dict[str, Any]] = []
    for domain in args.domains.split(","):
        domain = domain.strip()
        if not domain:
            continue
        records.extend(_convert_domain(nexus_root, domain, args.limit_per_domain))

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for record in records[: args.limit_total if args.limit_total else None]:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"cases": min(len(records), args.limit_total or len(records)), "output": str(output)}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--nexus-root", default="data/external/NexusRaven-V2/hf_datasets")
    parser.add_argument("--domains", default="VirusTotal,OTX")
    parser.add_argument("--limit-per-domain", type=int, default=50)
    parser.add_argument("--limit-total", type=int, default=100)
    parser.add_argument("--output", default="data/nexusraven_singlecall_smoke.jsonl")
    return parser.parse_args()


def _convert_domain(nexus_root: Path, domain: str, limit: int) -> list[dict[str, Any]]:
    files = DOMAIN_FILES[domain]
    definitions = _load_definitions(nexus_root / files["definitions"])
    benchmark_rows = pq.read_table(nexus_root / files["benchmark"]).to_pylist()
    converted: list[dict[str, Any]] = []
    for index, row in enumerate(benchmark_rows):
        if len(converted) >= limit:
            break
        call = _parse_single_literal_call(str(row.get("Output", "")))
        if call is None:
            continue
        function_name, arguments = call
        if function_name not in {item["name"] for item in definitions}:
            continue
        converted.append(
            {
                "case_id": f"nexusraven_{domain.lower()}_{index:04d}",
                "prompt": "user: " + str(row.get("Input", "")).strip(),
                "functions": definitions,
                "gold": {"name": function_name, "arguments": arguments},
                "metadata": {
                    "source_dataset": "NexusRaven-V2",
                    "nexus_domain": domain,
                    "original_output": str(row.get("Output", "")),
                },
            }
        )
    return converted


def _load_definitions(path: Path) -> list[dict[str, Any]]:
    functions = []
    for row in pq.read_table(path).to_pylist():
        function = _schema_from_signature(str(row["function_calls"]), str(row.get("descriptions", "")))
        if function:
            functions.append(function)
    return functions


def _schema_from_signature(signature: str, description: str) -> dict[str, Any] | None:
    try:
        module = ast.parse(f"def {signature}:\n    pass\n")
    except SyntaxError:
        return None
    func = module.body[0]
    if not isinstance(func, ast.FunctionDef):
        return None
    defaults = [None] * (len(func.args.args) - len(func.args.defaults)) + list(func.args.defaults)
    properties: dict[str, Any] = {}
    required: list[str] = []
    for arg, default in zip(func.args.args, defaults):
        properties[arg.arg] = {"type": _json_type(arg.annotation)}
        if default is None:
            required.append(arg.arg)
    return {
        "name": func.name,
        "description": description.strip(),
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


def _parse_single_literal_call(text: str) -> tuple[str, dict[str, Any]] | None:
    text = text.strip()
    if text.startswith("Call:"):
        text = text.removeprefix("Call:").strip()
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError:
        return None
    if not isinstance(tree.body, ast.Call) or not isinstance(tree.body.func, ast.Name):
        return None
    arguments: dict[str, Any] = {}
    for index, arg in enumerate(tree.body.args):
        try:
            value = ast.literal_eval(arg)
        except (ValueError, SyntaxError):
            return None
        if value is not None:
            arguments[f"arg{index}"] = value
    for keyword in tree.body.keywords:
        if keyword.arg is None:
            return None
        try:
            value = ast.literal_eval(keyword.value)
        except (ValueError, SyntaxError):
            return None
        if value is not None:
            arguments[keyword.arg] = value
    return tree.body.func.id, arguments


def _json_type(annotation: ast.expr | None) -> str:
    if isinstance(annotation, ast.Name):
        name = annotation.id.lower()
        if name == "str":
            return "string"
        if name == "int":
            return "integer"
        if name == "float":
            return "number"
        if name == "bool":
            return "boolean"
        if name in {"list", "tuple", "set"}:
            return "array"
        if name == "dict":
            return "object"
    return "string"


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
