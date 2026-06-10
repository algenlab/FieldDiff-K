from toolremask.causal_adapter import format_causal_tool_prompt, normalize_causal_model_path, render_causal_chat_prompt


class RecordingTokenizer:
    def __init__(self):
        self.kwargs = None

    def apply_chat_template(self, messages, **kwargs):
        self.messages = messages
        self.kwargs = kwargs
        return "rendered prompt"


def test_format_causal_tool_prompt_requires_single_json_object():
    prompt = format_causal_tool_prompt(
        user_prompt="Find weather.",
        schema={"functions": [{"name": "get_weather", "parameters": {"type": "object"}}]},
    )

    assert "Return exactly one JSON object" in prompt
    assert '{"name": "...", "arguments": {...}}' in prompt
    assert "Find weather." in prompt


def test_render_causal_chat_prompt_disables_qwen3_thinking():
    tokenizer = RecordingTokenizer()

    rendered = render_causal_chat_prompt(tokenizer, "Return JSON.")

    assert rendered == "rendered prompt"
    assert tokenizer.messages == [{"role": "user", "content": "Return JSON."}]
    assert tokenizer.kwargs["add_generation_prompt"] is True
    assert tokenizer.kwargs["tokenize"] is False
    assert tokenizer.kwargs["enable_thinking"] is False


def test_format_causal_tool_prompt_includes_feedback_for_self_correction():
    prompt = format_causal_tool_prompt(
        user_prompt="Find weather.",
        schema={"functions": []},
        feedback="Missing required arguments: date",
        previous='{"name":"get_weather","arguments":{}}',
    )

    assert "Previous invalid tool call" in prompt
    assert "Missing required arguments: date" in prompt


def test_normalize_causal_model_path_resolves_models_prefix(tmp_path):
    root = tmp_path / "DLM"
    model_dir = root / "models" / "qwen"
    model_dir.mkdir(parents=True)

    assert normalize_causal_model_path("models/qwen", root) == str(model_dir.resolve())
    assert normalize_causal_model_path("Qwen/Qwen2.5-7B-Instruct", root) == "Qwen/Qwen2.5-7B-Instruct"
