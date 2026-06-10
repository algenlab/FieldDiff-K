from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from .llada_adapter import add_gumbel_noise, format_tool_prompt, get_num_transfer_tokens
from .model_adapters import ModelAdapter
from .text_repair import apply_text_remask, extract_last_json_object, extract_partial_tool_call
from .types import GenerationResult, RepairSpan


DREAM_MASK_TOKEN = "<|mask|>"


class DreamAdapter(ModelAdapter):
    def __init__(
        self,
        model_name: str = "Dream-org/Dream-v0-Instruct-7B",
        device: str = "cuda",
        max_new_tokens: int = 192,
        steps: int = 128,
        temperature: float = 0.0,
        seed: int | None = 0,
    ):
        self.model_name = model_name
        self.device = device
        self.max_new_tokens = max_new_tokens
        self.steps = steps
        self.temperature = temperature
        self.seed = seed
        self._model = None
        self._tokenizer = None

    def generate(self, prompt: str, schema: dict[str, Any]) -> GenerationResult:
        return self.complete(format_dream_tool_prompt(prompt, schema))

    def complete(self, prompt: str) -> GenerationResult:
        return self._complete(prompt)

    def full_regenerate(
        self,
        prompt: str,
        schema: dict[str, Any],
        feedback: str,
        previous: str,
    ) -> GenerationResult:
        return self.complete(format_dream_tool_prompt(prompt, schema, feedback=feedback, previous=previous))

    def infill(
        self,
        prompt: str,
        schema: dict[str, Any],
        previous: str,
        spans: list[RepairSpan],
        feedback: str,
    ) -> GenerationResult:
        masked_partial = apply_text_remask(previous, spans, mask_token=DREAM_MASK_TOKEN)
        llm_prompt = format_dream_tool_prompt(prompt, schema, feedback=feedback, masked_partial=masked_partial)
        return self._infill_existing_masks(llm_prompt)

    def _load(self) -> tuple[Any, Any]:
        if self._model is None or self._tokenizer is None:
            tokenizer = AutoTokenizer.from_pretrained(self.model_name, trust_remote_code=True)
            model = AutoModel.from_pretrained(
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
        seed_torch(self.seed)
        input_ids, attention_mask = _encode_dream_prompt(tokenizer, prompt, self.device)
        out = model.diffusion_generate(
            input_ids,
            attention_mask=attention_mask,
            max_new_tokens=self.max_new_tokens,
            steps=self.steps,
            temperature=self.temperature,
            mask_token_id=_mask_token_id(tokenizer, model),
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
        decoded = tokenizer.batch_decode(out[:, input_ids.shape[1] :], skip_special_tokens=True)[0]
        return GenerationResult(text=extract_last_json_object(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)

    def _infill_existing_masks(self, prompt: str) -> GenerationResult:
        model, tokenizer = self._load()
        started = time.perf_counter()
        seed_torch(self.seed)
        input_ids, _ = _encode_dream_prompt(tokenizer, prompt, self.device)
        mask_token_id = _mask_token_id(tokenizer, model)
        mask_count = int((input_ids == mask_token_id).sum().item())
        if mask_count == 0:
            decoded = tokenizer.batch_decode(input_ids, skip_special_tokens=False)[0]
            return GenerationResult(text=extract_partial_tool_call(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)
        out = dream_diffusion_infill(
            model=model,
            input_ids=input_ids,
            steps=min(self.steps, max(mask_count, 1)),
            temperature=self.temperature,
            mask_token_id=mask_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
        decoded = tokenizer.batch_decode(out, skip_special_tokens=True)[0]
        return GenerationResult(text=extract_partial_tool_call(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)


def format_dream_tool_prompt(
    prompt: str,
    schema: dict[str, Any],
    feedback: str | None = None,
    previous: str | None = None,
    masked_partial: str | None = None,
) -> str:
    return format_tool_prompt(prompt, schema, feedback=feedback, previous=previous, masked_partial=masked_partial)


def normalize_dream_model_path(model_name: str, project_root: str | Path) -> str:
    if model_name.startswith("models/"):
        return str((Path(project_root).resolve() / model_name).resolve())
    return model_name


def seed_torch(seed: int | None) -> None:
    if seed is None:
        return
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _encode_dream_prompt(tokenizer: Any, prompt: str, device: str) -> tuple[torch.Tensor, torch.Tensor]:
    if hasattr(tokenizer, "apply_chat_template"):
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=False)
    encoded = tokenizer(prompt, add_special_tokens=False, return_tensors="pt")
    return encoded["input_ids"].to(device), encoded["attention_mask"].to(device)


@torch.no_grad()
def dream_diffusion_infill(
    model: Any,
    input_ids: torch.Tensor,
    steps: int,
    temperature: float,
    mask_token_id: int,
    eos_token_id: int | None = None,
) -> torch.Tensor:
    x = input_ids.clone()
    if not torch.any(x == mask_token_id):
        return x
    frozen_index = x != mask_token_id
    num_transfer_tokens = get_num_transfer_tokens(x == mask_token_id, max(steps, 1))
    for step in range(max(steps, 1)):
        mask_index = x == mask_token_id
        if not torch.any(mask_index):
            break
        logits = model(x, attention_mask=None).logits
        logits = torch.cat([logits[:, :1], logits[:, :-1]], dim=1)
        if eos_token_id is not None:
            logits[:, :, eos_token_id] = -torch.inf
        logits_with_noise = add_gumbel_noise(logits, temperature)
        x0 = torch.argmax(logits_with_noise, dim=-1)
        probabilities = F.softmax(logits, dim=-1)
        confidence = torch.squeeze(torch.gather(probabilities, dim=-1, index=torch.unsqueeze(x0, -1)), -1)
        x0 = torch.where(mask_index, x0, x)
        confidence = torch.where(mask_index & ~frozen_index, confidence, -torch.inf)
        transfer_index = torch.zeros_like(x0, dtype=torch.bool, device=x0.device)
        for row in range(confidence.shape[0]):
            k = int(num_transfer_tokens[row, step].item())
            if k <= 0:
                continue
            _, select_index = torch.topk(confidence[row], k=k)
            transfer_index[row, select_index] = True
        x[transfer_index] = x0[transfer_index]
    return x


def _mask_token_id(tokenizer: Any, model: Any) -> int:
    token_id = getattr(tokenizer, "mask_token_id", None)
    if token_id is None:
        token_id = getattr(getattr(model, "config", None), "mask_token_id", None)
    if token_id is None:
        raise ValueError("Dream tokenizer/model does not define mask_token_id")
    return int(token_id)
