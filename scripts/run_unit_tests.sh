#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${DLM_PYTHON:-/ssd1/liaokunpeng/agent-py310-cu/bin/python3}"

export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HOME="$ROOT/cache/huggingface"
export TRANSFORMERS_CACHE="$ROOT/cache/huggingface/transformers"
export HF_DATASETS_CACHE="$ROOT/cache/huggingface/datasets"
export PIP_CACHE_DIR="$ROOT/cache/pip"
export TMPDIR="$ROOT/cache/tmp"
mkdir -p "$HF_HOME" "$TRANSFORMERS_CACHE" "$HF_DATASETS_CACHE" "$PIP_CACHE_DIR" "$TMPDIR"

"$PY" -m pytest "$ROOT/tests" -q
