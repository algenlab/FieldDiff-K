from types import SimpleNamespace

import torch

from toolremask.dream_adapter import (
    DREAM_MASK_TOKEN,
    dream_diffusion_infill,
    format_dream_tool_prompt,
    normalize_dream_model_path,
    seed_torch,
)


def test_format_dream_tool_prompt_uses_dream_mask_token_for_partial_call():
    prompt = format_dream_tool_prompt(
        prompt="Find weather.",
        schema={"functions": [{"name": "get_weather", "parameters": {"type": "object"}}]},
        feedback="Missing required arguments: date",
        masked_partial='{"name":"get_weather","arguments":{"date":"<|mask|>"}}',
    )

    assert "Fill only the mask tokens" in prompt
    assert DREAM_MASK_TOKEN in prompt
    assert "Missing required arguments: date" in prompt


def test_normalize_dream_model_path_resolves_models_prefix(tmp_path):
    root = tmp_path / "DLM"
    model_dir = root / "models" / "dream"
    model_dir.mkdir(parents=True)

    assert normalize_dream_model_path("models/dream", root) == str(model_dir.resolve())
    assert normalize_dream_model_path("Dream-org/Dream-v0-Instruct-7B", root) == "Dream-org/Dream-v0-Instruct-7B"


def test_seed_torch_makes_dream_sampling_reproducible():
    seed_torch(123)
    first = torch.rand(4)
    seed_torch(123)
    second = torch.rand(4)

    assert torch.equal(first, second)


class FakeDreamModel:
    device = torch.device("cpu")

    def __call__(self, input_ids, attention_mask=None):
        logits = torch.zeros((*input_ids.shape, 8), dtype=torch.float32)
        logits[..., 7] = 10.0
        return SimpleNamespace(logits=logits)


def test_dream_diffusion_infill_replaces_only_mask_tokens():
    input_ids = torch.tensor([[3, 1, 4, 1, 5]], dtype=torch.long)

    output = dream_diffusion_infill(
        model=FakeDreamModel(),
        input_ids=input_ids,
        steps=2,
        temperature=0.0,
        mask_token_id=1,
    )

    assert output.tolist() == [[3, 7, 4, 7, 5]]


def test_dream_diffusion_infill_returns_input_when_no_masks():
    input_ids = torch.tensor([[3, 4, 5]], dtype=torch.long)

    output = dream_diffusion_infill(
        model=FakeDreamModel(),
        input_ids=input_ids,
        steps=2,
        temperature=0.0,
        mask_token_id=1,
    )

    assert torch.equal(output, input_ids)
