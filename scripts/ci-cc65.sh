#!/usr/bin/env bash
# Build the pinned cc65 (CC65_COMMIT in lib.sh) from source into .ci-tools/cc65,
# without Docker. Idempotent. Used by Jenkins pr-check (see cloudstack.build.yaml).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

PREFIX="$A8_ROOT/.ci-tools/cc65"
STAMP="$PREFIX/.commit"
if [ -x "$PREFIX/bin/cl65" ] && [ "$(cat "$STAMP" 2>/dev/null || true)" = "$CC65_COMMIT" ]; then
  ok "cc65 ${CC65_COMMIT:0:10} already built in $PREFIX"
  exit 0
fi
have gcc && have make && have git || die "cc65 source build needs gcc, make and git"

SRC="$A8_ROOT/.ci-tools/src/cc65"
step "cc65 ${CC65_COMMIT:0:10} from source"
git_checkout_pinned https://github.com/cc65/cc65.git "$SRC" "$CC65_COMMIT"
make -C "$SRC" -j"$(ncpu)" PREFIX="$PREFIX" >/dev/null
make -C "$SRC" install PREFIX="$PREFIX" >/dev/null
echo "$CC65_COMMIT" > "$STAMP"
ok "$("$PREFIX/bin/cc65" --version 2>&1 | head -1)"
