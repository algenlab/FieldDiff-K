from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import json
from typing import Any


class FieldPhase(str, Enum):
    FUNCTION_SELECTION = "function_selection"
    ARGUMENT_REPAIR = "argument_repair"


@dataclass(frozen=True)
class ArgumentSpec:
    path: str
    name: str
    json_type: str | list[str]
    required: bool = False
    description: str | None = None
    enum_values: list[Any] | None = None


@dataclass(frozen=True)
class FunctionSpec:
    name: str
    arguments: dict[str, ArgumentSpec]
    description: str | None = None


@dataclass(frozen=True)
class SchemaFieldSpecs:
    functions: list[FunctionSpec]

    def function_names(self) -> list[str]:
        return [function.name for function in self.functions]

    def function_for(self, name: str | None) -> FunctionSpec | None:
        if name is None:
            return None
        return next((function for function in self.functions if function.name == name), None)

    def arguments_for(self, name: str | None) -> dict[str, ArgumentSpec]:
        function = self.function_for(name)
        return dict(function.arguments) if function is not None else {}


@dataclass
class FieldValue:
    path: str
    value: Any | None = None
    status: str = "masked"
    score: float = 0.0
    source: str = "initial"
    errors: list[str] = field(default_factory=list)


@dataclass
class FieldState:
    schema: dict[str, Any]
    specs: SchemaFieldSpecs
    phase: FieldPhase
    function_name: str | None
    fields: dict[str, FieldValue]
    initial_arguments: dict[str, Any] = field(default_factory=dict)
    function_candidates: list[tuple[str, float]] = field(default_factory=list)
    round_index: int = 0
    history: list[dict[str, Any]] = field(default_factory=list)
    feedback: str = ""


def build_field_specs(schema: dict[str, Any]) -> SchemaFieldSpecs:
    functions = []
    for raw_function in schema.get("functions", schema.get("tools", [])):
        function = raw_function.get("function", raw_function) if isinstance(raw_function, dict) else {}
        name = function.get("name")
        if not isinstance(name, str):
            continue
        parameters = function.get("parameters", {}) if isinstance(function.get("parameters", {}), dict) else {}
        required = set(parameters.get("required", []) or [])
        properties = parameters.get("properties", {}) if isinstance(parameters.get("properties", {}), dict) else {}
        arguments = {}
        for arg_name, spec in properties.items():
            if not isinstance(arg_name, str):
                continue
            spec = spec if isinstance(spec, dict) else {}
            path = f"arguments.{arg_name}"
            arguments[path] = ArgumentSpec(
                path=path,
                name=arg_name,
                json_type=_normalize_type(spec.get("type", "string")),
                required=arg_name in required,
                description=spec.get("description") if isinstance(spec.get("description"), str) else None,
                enum_values=spec.get("enum") if isinstance(spec.get("enum"), list) else None,
            )
        functions.append(
            FunctionSpec(
                name=name,
                arguments=arguments,
                description=function.get("description") if isinstance(function.get("description"), str) else None,
            )
        )
    return SchemaFieldSpecs(functions=functions)


def initialize_field_state(schema: dict[str, Any], initial_text: str | None, feedback: str = "") -> FieldState:
    specs = build_field_specs(schema)
    function_name, arguments = _parse_initial_tool_call(initial_text)
    known_function = specs.function_for(function_name)
    if known_function is None:
        return FieldState(
            schema=schema,
            specs=specs,
            phase=FieldPhase.FUNCTION_SELECTION,
            function_name=None,
            fields={},
            initial_arguments=arguments,
            feedback=feedback,
        )

    fields = {}
    for path, spec in known_function.arguments.items():
        has_value = spec.name in arguments
        fields[path] = FieldValue(
            path=path,
            value=arguments.get(spec.name),
            status="frozen" if has_value else "masked",
            score=1.0 if has_value else 0.0,
            source="initial" if has_value else "controller",
        )
    return FieldState(
        schema=schema,
        specs=specs,
        phase=FieldPhase.ARGUMENT_REPAIR,
        function_name=function_name,
        fields=fields,
        initial_arguments=arguments,
        feedback=feedback,
    )


def serialize_field_state(state: FieldState) -> str:
    arguments = {}
    for path, spec in state.specs.arguments_for(state.function_name).items():
        field_value = state.fields.get(path)
        if field_value is None or field_value.value is None:
            continue
        arguments[spec.name] = field_value.value
    payload = {"name": state.function_name or "", "arguments": arguments}
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def state_dedup_key(state: FieldState) -> str:
    return json.dumps(json.loads(serialize_field_state(state)), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def masked_field_paths(state: FieldState) -> list[str]:
    return [path for path, value in state.fields.items() if value.status == "masked"]


def frozen_field_paths(state: FieldState) -> list[str]:
    return [path for path, value in state.fields.items() if value.status == "frozen"]


def _parse_initial_tool_call(initial_text: str | None) -> tuple[str | None, dict[str, Any]]:
    if not initial_text:
        return None, {}
    try:
        payload = json.loads(initial_text)
    except json.JSONDecodeError:
        return None, {}
    if not isinstance(payload, dict):
        return None, {}
    name = payload.get("name")
    arguments = payload.get("arguments")
    return name if isinstance(name, str) else None, arguments if isinstance(arguments, dict) else {}


def _normalize_type(raw_type: Any) -> str | list[str]:
    if isinstance(raw_type, list):
        normalized = [_normalize_type(item) for item in raw_type if item]
        flattened = [item for item in normalized if isinstance(item, str)]
        deduped = list(dict.fromkeys(flattened))
        return deduped or "string"
    aliases = {"float": "number", "double": "number", "dict": "object"}
    return aliases.get(str(raw_type or "string"), str(raw_type or "string"))
