# LLaDA Smoke Download Diagnostic

Date: 2026-06-08

Command attempted:

```bash
CUDA_VISIBLE_DEVICES=0,1 LIMIT_CASES=1 paper/DLM/scripts/run_llada_smoke.sh
```

Observed behavior:

- `CUDA_VISIBLE_DEVICES` was restricted to `0,1`.
- Hugging Face tokenizer/config/modeling remote code files downloaded into `paper/DLM/cache/huggingface`.
- The process entered the 8B checkpoint download stage and remained there for several minutes.
- Cache size was about 76 MB when checked, indicating full weights had not been downloaded.
- GPU memory remained idle, so model execution had not started.
- The run was terminated manually to avoid an unbounded stalled download.

Next action:

- Keep the LLaDA adapter and smoke script.
- Use a more reliable model download path or a smaller DLM checkpoint if available.
- Do not treat this diagnostic as a completed LLaDA experiment.

Second attempt:

```bash
HF_ENDPOINT=https://hf-mirror.com HF_HUB_DISABLE_XET=1 HF_HOME=paper/DLM/cache/huggingface TMPDIR=paper/DLM/cache/tmp /ssd1/liaokunpeng/agent-py310-cu/bin/python3 paper/DLM/scripts/download_llada.py --project-root paper/DLM --max-workers 2
```

Observed behavior:

- Download resumed through `hf-mirror.com` with Xet disabled.
- Local model directory grew to roughly 551 MB after about 5 minutes.
- No complete safetensors shard was available yet.
- The run was terminated because completing the 8B checkpoint at the observed speed would take too long for this execution slice.
