from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from .model_adapters import ModelAdapter
from .text_repair import apply_text_remask, extract_last_json_object, extract_partial_tool_call
from .types import GenerationResult, RepairSpan


MASK_ID = 126336
MASK_TOKEN = "<|mdm_mask|>"
EOS_ID = 126081
EOT_ID = 126348


class LLaDAAdapter(ModelAdapter):
    def __init__(
        self,
        model_name: str = "GSAI-ML/LLaDA-8B-Instruct",
        device: str = "cuda",
        gen_length: int = 128,
        steps: int = 128,
        block_length: int = 32,
        temperature: float = 0.0,
    ):
        self.model_name = model_name
        self.device = device
        self.gen_length = gen_length
        self.steps = steps
        self.block_length = block_length
        self.temperature = temperature
        self._model = None
        self._tokenizer = None

    def generate(self, prompt: str, schema: dict[str, Any]) -> GenerationResult:
        llm_prompt = format_tool_prompt(prompt, schema)
        return self.complete(llm_prompt)

    def complete(self, prompt: str) -> GenerationResult:
        return self._complete(prompt)

    def full_regenerate(
        self,
        prompt: str,
        schema: dict[str, Any],
        feedback: str,
        previous: str,
    ) -> GenerationResult:
        llm_prompt = format_tool_prompt(prompt, schema, feedback=feedback, previous=previous)
        return self.complete(llm_prompt)

    def infill(
        self,
        prompt: str,
        schema: dict[str, Any],
        previous: str,
        spans: list[RepairSpan],
        feedback: str,
    ) -> GenerationResult:
        masked_partial = apply_text_remask(previous, spans, mask_token=MASK_TOKEN)
        llm_prompt = format_tool_prompt(prompt, schema, feedback=feedback, masked_partial=masked_partial)
        return self._infill_existing_masks(llm_prompt)

    def _load(self) -> tuple[Any, Any]:
        if self._model is None or self._tokenizer is None:
            tokenizer = AutoTokenizer.from_pretrained(self.model_name, trust_remote_code=True)
            if tokenizer.padding_side != "left":
                tokenizer.padding_side = "left"
            model = AutoModel.from_pretrained(
                self.model_name,
                trust_remote_code=True,
                torch_dtype=torch.bfloat16,
                low_cpu_mem_usage=True,
            ).to(self.device).eval()
            self._tokenizer = tokenizer
            self._model = model
        return self._model, self._tokenizer

    def _complete(self, prompt: str) -> GenerationResult:
        model, tokenizer = self._load()
        started = time.perf_counter()
        input_ids, attention_mask = _encode_prompt(tokenizer, prompt, self.device)
        out = diffusion_generate(
            model,
            input_ids,
            attention_mask=attention_mask,
            steps=self.steps,
            gen_length=self.gen_length,
            block_length=self.block_length,
            temperature=self.temperature,
        )
        decoded = tokenizer.batch_decode(out[:, input_ids.shape[1] :], skip_special_tokens=True)[0]
        return GenerationResult(text=extract_last_json_object(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)

    def _infill_existing_masks(self, prompt: str) -> GenerationResult:
        model, tokenizer = self._load()
        started = time.perf_counter()
        input_ids, attention_mask = _encode_prompt(tokenizer, prompt, self.device)
        mask_count = int((input_ids == MASK_ID).sum().item())
        if mask_count == 0:
            decoded = tokenizer.batch_decode(input_ids, skip_special_tokens=False)[0]
            return GenerationResult(text=extract_partial_tool_call(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)
        out = diffusion_infill(
            model,
            input_ids,
            attention_mask=attention_mask,
            steps=min(self.steps, max(mask_count, 1)),
            temperature=self.temperature,
        )
        decoded = tokenizer.batch_decode(out, skip_special_tokens=True)[0]
        return GenerationResult(text=extract_partial_tool_call(decoded) or decoded.strip(), latency_s=time.perf_counter() - started)


def format_tool_prompt(
    prompt: str,
    schema: dict[str, Any],
    feedback: str | None = None,
    previous: str | None = None,
    masked_partial: str | None = None,
) -> str:
    instructions = [
        "Return exactly one JSON object for the tool call.",
        'The object must have this form: {"name": "...", "arguments": {...}}.',
        "Do not include prose, markdown, or code fences.",
        "Tool schema:",
        json.dumps(schema, ensure_ascii=False, sort_keys=True),
        "User request:",
        prompt,
    ]
    if previous is not None:
        instructions.extend(["Previous invalid tool call:", previous])
    if feedback is not None:
        instructions.extend(["Validator feedback:", feedback])
    if masked_partial is not None:
        instructions.extend(
            [
                "Fill only the mask tokens in this partial tool call. Keep all visible JSON tokens unchanged.",
                "Partial tool call:",
                masked_partial,
            ]
        )
    messages = [{"role": "user", "content": "\n".join(instructions)}]
    return messages[0]["content"]


def _encode_prompt(tokenizer: Any, prompt: str, device: str) -> tuple[torch.Tensor, torch.Tensor]:
    if hasattr(tokenizer, "apply_chat_template"):
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=False)
    encoded = tokenizer(prompt, add_special_tokens=False, return_tensors="pt")
    return encoded["input_ids"].to(device), encoded["attention_mask"].to(device)


def add_gumbel_noise(logits: torch.Tensor, temperature: float) -> torch.Tensor:
    if temperature == 0:
        return logits
    logits = logits.to(torch.float64)
    noise = torch.rand_like(logits, dtype=torch.float64)
    gumbel_noise = (-torch.log(noise)) ** temperature
    return logits.exp() / gumbel_noise


def get_num_transfer_tokens(mask_index: torch.Tensor, steps: int) -> torch.Tensor:
    mask_num = mask_index.sum(dim=1, keepdim=True)
    base = mask_num // steps
    remainder = mask_num % steps
    num_transfer_tokens = torch.zeros(mask_num.size(0), steps, device=mask_index.device, dtype=torch.int64) + base
    for row in range(mask_num.size(0)):
        num_transfer_tokens[row, : remainder[row]] += 1
    return num_transfer_tokens


@torch.no_grad()
def diffusion_generate(
    model: Any,
    prompt: torch.Tensor,
    attention_mask: torch.Tensor | None,
    steps: int,
    gen_length: int,
    block_length: int,
    temperature: float,
) -> torch.Tensor:
    x = torch.full((prompt.shape[0], prompt.shape[1] + gen_length), MASK_ID, dtype=torch.long, device=model.device)
    x[:, : prompt.shape[1]] = prompt.clone()
    if attention_mask is not None:
        attention_mask = torch.cat(
            [attention_mask, torch.ones((prompt.shape[0], gen_length), dtype=attention_mask.dtype, device=model.device)],
            dim=-1,
        )
    prompt_index = x != MASK_ID
    assert gen_length % block_length == 0
    num_blocks = gen_length // block_length
    assert steps % num_blocks == 0
    per_block_steps = steps // num_blocks

    for block in range(num_blocks):
        block_slice = x[:, prompt.shape[1] + block * block_length : prompt.shape[1] + (block + 1) * block_length]
        num_transfer_tokens = get_num_transfer_tokens(block_slice == MASK_ID, per_block_steps)
        for step in range(per_block_steps):
            x = _denoise_step(model, x, attention_mask, prompt_index, temperature, num_transfer_tokens[:, step], block, prompt.shape[1], block_length)
    return x


@torch.no_grad()
def diffusion_infill(
    model: Any,
    input_ids: torch.Tensor,
    attention_mask: torch.Tensor | None,
    steps: int,
    temperature: float,
) -> torch.Tensor:
    x = input_ids.clone()
    frozen_index = x != MASK_ID
    num_transfer_tokens = get_num_transfer_tokens(x == MASK_ID, steps)
    for step in range(steps):
        x = _denoise_step(model, x, attention_mask, frozen_index, temperature, num_transfer_tokens[:, step])
    return x


def _denoise_step(
    model: Any,
    x: torch.Tensor,
    attention_mask: torch.Tensor | None,
    frozen_index: torch.Tensor,
    temperature: float,
    num_transfer_tokens: torch.Tensor,
    block: int | None = None,
    prompt_length: int | None = None,
    block_length: int | None = None,
) -> torch.Tensor:
    mask_index = x == MASK_ID
    logits = model(x, attention_mask=attention_mask).logits
    logits[:, :, EOS_ID] = -torch.inf
    logits_with_noise = add_gumbel_noise(logits, temperature)
    x0 = torch.argmax(logits_with_noise, dim=-1)
    p = F.softmax(logits, dim=-1)
    x0_p = torch.squeeze(torch.gather(p, dim=-1, index=torch.unsqueeze(x0, -1)), -1)
    if block is not None and prompt_length is not None and block_length is not None:
        x0_p[:, prompt_length + (block + 1) * block_length :] = -np.inf
    logits_with_noise[:, :, EOS_ID] = -torch.inf
    logits_with_noise[:, :, EOT_ID] = -torch.inf
    x0 = torch.where(mask_index, x0, x)
    confidence = torch.where(mask_index & ~frozen_index, x0_p, -torch.inf)
    transfer_index = torch.zeros_like(x0, dtype=torch.bool, device=x0.device)
    for row in range(confidence.shape[0]):
        k = int(num_transfer_tokens[row].item())
        if k <= 0:
            continue
        _, select_index = torch.topk(confidence[row], k=k)
        transfer_index[row, select_index] = True
    x[transfer_index] = x0[transfer_index]
    return x
