from __future__ import annotations

from typing import Any

from .model_adapters import ModelAdapter
from .types import GenerationResult


class OfflineReplayAdapter(ModelAdapter):
    def __init__(self, outputs: dict[str, str], method: str, latency_s: float = 0.001):
        self.outputs = outputs
        self.method = method
        self.latency_s = latency_s

    def complete(self, prompt: str) -> GenerationResult:
        return GenerationResult(text=self.outputs.get(self.method, self.outputs.get("vanilla", "{}")), latency_s=self.latency_s)

    def generate(self, prompt: str, schema: dict[str, Any]) -> GenerationResult:
        return GenerationResult(text=self.outputs.get("vanilla", "{}"), latency_s=self.latency_s)

    def full_regenerate(
        self,
        prompt: str,
        schema: dict[str, Any],
        feedback: str,
        previous: str,
    ) -> GenerationResult:
        return GenerationResult(text=self.outputs.get("full_regen", self.outputs.get("vanilla", "{}")), latency_s=self.latency_s)

    def infill(
        self,
        prompt: str,
        schema: dict[str, Any],
        previous: str,
        spans: list[Any],
        feedback: str,
    ) -> GenerationResult:
        return GenerationResult(text=self.outputs.get(self.method, self.outputs.get("vanilla", previous)), latency_s=self.latency_s)
