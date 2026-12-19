#!/usr/bin/env bash
# Jenkins pr-check setup: a venv with a8dev + test deps, and a native cc65.
# Writes only inside the checkout (.venv, .ci-tools, .pip-cache), never $HOME.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
cd "$A8_ROOT"

export PIP_CACHE_DIR="$A8_ROOT/.pip-cache"
export PIP_DISABLE_PIP_VERSION_CHECK=1
step "python venv"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -e tools/a8dev pytest httpx
ok "a8dev installed"

"$A8_ROOT/scripts/ci-cc65.sh"
