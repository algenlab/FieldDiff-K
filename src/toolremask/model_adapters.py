from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from .types import GenerationResult


class ModelAdapter(ABC):
    def complete(self, prompt: str) -> GenerationResult:
        raise NotImplementedError("adapter does not support raw prompt completion")

    @abstractmethod
    def generate(self, prompt: str, schema: dict[str, Any]) -> GenerationResult:
        raise NotImplementedError

    @abstractmethod
    def full_regenerate(
        self,
        prompt: str,
        schema: dict[str, Any],
        feedback: str,
        previous: str,
    ) -> GenerationResult:
        raise NotImplementedError

    @abstractmethod
    def infill(
        self,
        prompt: str,
        schema: dict[str, Any],
        previous: str,
        spans: list[Any],
        feedback: str,
    ) -> GenerationResult:
        raise NotImplementedError


GenerationResult = GenerationResult
