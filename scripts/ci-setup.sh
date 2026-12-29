#!/usr/bin/env bash
# Jenkins pr-check setup: a venv with a8dev + test deps, a native cc65 and the
# headless patched Atari800 (release tarball: the pods have no autotools).
# Writes only inside the checkout (.venv, .ci-tools, .pip-cache, third_party), never $HOME.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
cd "$A8_ROOT"

export PIP_CACHE_DIR="$A8_ROOT/.pip-cache"
export PIP_DISABLE_PIP_VERSION_CHECK=1
step "python venv"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -e 'tools/a8dev[test]'
ok "a8dev installed"

"$A8_ROOT/scripts/ci-cc65.sh"
A8_ATARI800_TARBALL=1 A8_HEADLESS_ONLY=1 "$A8_ROOT/scripts/build-emulator.sh"
