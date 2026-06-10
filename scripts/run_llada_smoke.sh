#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${DLM_PYTHON:-/ssd1/liaokunpeng/agent-py310-cu/bin/python3}"

export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0,1}"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HOME="$ROOT/cache/huggingface"
export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"
export HF_HUB_DISABLE_XET="${HF_HUB_DISABLE_XET:-1}"
export TRANSFORMERS_CACHE="$ROOT/cache/huggingface/transformers"
export HF_DATASETS_CACHE="$ROOT/cache/huggingface/datasets"
export PIP_CACHE_DIR="$ROOT/cache/pip"
export TMPDIR="$ROOT/cache/tmp"
mkdir -p "$HF_HOME" "$TRANSFORMERS_CACHE" "$HF_DATASETS_CACHE" "$PIP_CACHE_DIR" "$TMPDIR"

"$PY" "$ROOT/scripts/run_bfcl_subset.py" \
  --project-root "$ROOT" \
  --config configs/experiment_llada_smoke.json \
  --output-dir results/llada_smoke \
  --limit-cases "${LIMIT_CASES:-1}"
