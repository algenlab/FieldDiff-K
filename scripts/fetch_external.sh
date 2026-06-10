#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXTERNAL="$ROOT/external"
mkdir -p "$EXTERNAL"

clone_or_update() {
  local url="$1"
  local dest="$2"
  if [[ -d "$dest/.git" ]]; then
    git -C "$dest" fetch --depth 1 origin
    git -C "$dest" checkout --detach FETCH_HEAD
  else
    git clone --depth 1 "$url" "$dest"
  fi
}

clone_or_update https://github.com/ML-GSAI/LLaDA.git "$EXTERNAL/LLaDA"
clone_or_update https://github.com/ShishirPatil/gorilla.git "$EXTERNAL/gorilla"
