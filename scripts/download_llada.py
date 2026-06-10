from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from huggingface_hub import snapshot_download


def main() -> None:
    args = parse_args()
    project_root = Path(args.project_root).resolve()
    cache_dir = project_root / "cache/huggingface"
    local_dir = project_root / "models" / args.model_name.replace("/", "__")
    cache_dir.mkdir(parents=True, exist_ok=True)
    local_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(cache_dir))
    os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "0")
    path = snapshot_download(
        repo_id=args.model_name,
        cache_dir=str(cache_dir),
        local_dir=str(local_dir),
        local_dir_use_symlinks=False,
        resume_download=True,
        max_workers=args.max_workers,
        allow_patterns=[
            "config.json",
            "configuration_llada.py",
            "generation_config.json",
            "model*.safetensors",
            "model.safetensors.index.json",
            "modeling_llada.py",
            "special_tokens_map.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "tokenizer.model",
            "vocab.json",
            "merges.txt",
            "added_tokens.json",
        ],
    )
    print(json.dumps({"model_name": args.model_name, "path": path, "cache_dir": str(cache_dir)}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--model-name", default="GSAI-ML/LLaDA-8B-Instruct")
    parser.add_argument("--max-workers", type=int, default=2)
    return parser.parse_args()


if __name__ == "__main__":
    main()
