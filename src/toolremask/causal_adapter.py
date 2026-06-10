from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from .model_adapters import ModelAdapter
from .text_repair import extract_last_json_object
from .types import GenerationResult, RepairSpan


class CausalLMAdapter(ModelAdapter):
    def __init__(
        self,
        model_name: str,
        device: str = "cuda",
        max_new_tokens: int = 192,
        temperature: float = 0.0,
    ):
        self.model_name = model_name
        self.device = device
        self.max_new_tokens = max_new_tokens
        self.temperature = temperature
        self._model = None
        self._tokenizer = None

    def generate(self, prompt: str, schema: dict[str, Any]) -> GenerationResult:
        return self.complete(format_causal_tool_prompt(prompt, schema))

    def complete(self, prompt: str) -> GenerationResult:
        return self._complete(prompt)

    def full_regenerate(
        self,
        prompt: str,
        schema: dict[str, Any],
        feedback: str,
        previous: str,
    ) -> GenerationResult:
        return self.complete(format_causal_tool_prompt(prompt, schema, feedback=feedback, previous=previous))

    def infill(
        self,
        prompt: str,
        schema: dict[str, Any],
        previous: str,
        spans: list[RepairSpan],
        feedback: str,
    ) -> GenerationResult:
        # AR models cannot freeze spans and denoise local masks natively; use self-correction regeneration.
        return self.full_regenerate(prompt, schema, feedback=feedback, previous=previous)

    def _load(self) -> tuple[Any, Any]:
        if self._model is None or self._tokenizer is None:
            tokenizer = AutoTokenizer.from_pretrained(self.model_name, trust_remote_code=True)
            model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                trust_remote_code=True,
                torch_dtype=torch.bfloat16,
                low_cpu_mem_usage=True,
            ).to(self.device).eval()
            if tokenizer.pad_token_id is None:
                tokenizer.pad_token = tokenizer.eos_token
            self._tokenizer = tokenizer
            self._model = model
        return self._model, self._tokenizer

    def _complete(self, prompt: str) -> GenerationResult:
        model, tokenizer = self._load()
        started = time.perf_counter()
        text = render_causal_chat_prompt(tokenizer, prompt)
        encoded = tokenizer(text, return_tensors="pt").to(self.device)
        do_sample = self.temperature > 0
        with torch.no_grad():
            output = model.generate(
                **encoded,
                max_new_tokens=self.max_new_tokens,
                do_sample=do_sample,
                temperature=self.temperature if do_sample else None,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id,
            )
        new_tokens = output[:, encoded["input_ids"].shape[1] :]
        decoded = tokenizer.batch_decode(new_tokens, skip_special_tokens=True)[0]
        return GenerationResult(text=extract_last_json_object(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)


def render_causal_chat_prompt(tokenizer: Any, prompt: str) -> str:
    if not hasattr(tokenizer, "apply_chat_template"):
        return prompt
    messages = [{"role": "user", "content": prompt}]
    try:
        return tokenizer.apply_chat_template(
            messages,
            add_generation_prompt=True,
            tokenize=False,
            enable_thinking=False,
        )
    except TypeError:
        return tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)


def format_causal_tool_prompt(
    user_prompt: str,
    schema: dict[str, Any],
    feedback: str | None = None,
    previous: str | None = None,
) -> str:
    parts = [
        "Return exactly one JSON object for the tool call.",
        'The object must have this form: {"name": "...", "arguments": {...}}.',
        "Do not include prose, markdown, code fences, or extra keys.",
        "Tool schema:",
        json.dumps(schema, ensure_ascii=False, sort_keys=True),
        "User request:",
        user_prompt,
    ]
    if previous is not None:
        parts.extend(["Previous invalid tool call:", previous])
    if feedback is not None:
        parts.extend(["Validator feedback:", feedback])
    return "\n".join(parts)


def normalize_causal_model_path(model_name: str, project_root: str | Path) -> str:
    if model_name.startswith("models/"):
        return str((Path(project_root).resolve() / model_name).resolve())
    return model_name
