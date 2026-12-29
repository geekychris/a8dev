#!/usr/bin/env bash
# Build Atari800 natively with the a8h harness (deterministic frame stepping,
# control socket, guest log, breakpoints, input recording). See
# emulator/patches/README.md.
#
# Output: third_party/atari800/build/atari800-a8h      headless (libatari800, no SDL)
#         third_party/atari800/build/atari800-a8h-sdl  window (SDL2), if SDL2 is found
#
# Needs: a C compiler and make; SDL2 for the window build. autoconf + automake
# build the pinned git commit; without them (or with A8_ATARI800_TARBALL=1) the
# checksummed release tarball, which ships ./configure, is built instead. zlib is
# optional: without it loadstate reads only uncompressed state files.
# A8_HEADLESS_ONLY=1 skips the window build.
#   macOS:  xcode-select --install; brew install autoconf automake sdl2
#   Debian: sudo apt install build-essential autoconf automake zlib1g-dev libsdl2-dev
#   Windows: MSYS2 (pacman -S base-devel autoconf automake mingw-w64-x86_64-{gcc,SDL2,zlib})
#            or WSL with the Debian packages; see docs/emulator-harness.md.
source "$(dirname "$0")/lib.sh"

step "Atari800 @ ${ATARI800_COMMIT:0:10} (7.2.1) + a8h harness"
have git  || die "git is required"
have make || die "make is required (macOS: xcode-select --install; Linux: build-essential)"
have cc   || die "a C compiler is required (macOS: xcode-select --install; Linux: build-essential)"
tarball=0
if [ "${A8_ATARI800_TARBALL:-}" = 1 ] || ! have autoreconf; then tarball=1; fi
want_sdl=1
if [ "${A8_HEADLESS_ONLY:-}" = 1 ]; then
  want_sdl=0
elif ! have sdl2-config; then
  warn "sdl2-config not found: building the headless emulator only (macOS: brew install sdl2; Debian: apt install libsdl2-dev)"; want_sdl=0
fi

# The source tree is fetched once and never built in; builds happen in a private
# copy, and the binaries are swapped in with a rename, so emulators that are
# running keep their old file.
mkdir -p "$THIRD_PARTY/atari800-build"
if [ "$tarball" = 0 ]; then
  git_checkout_pinned "$ATARI800_REPO" "$ATARI800_DIR" "$ATARI800_COMMIT"
  SRC="$THIRD_PARTY/atari800-build/src-tree"
  [ -d "$SRC/.git" ] || git clone -q "$ATARI800_DIR" "$SRC"
  git -C "$SRC" fetch -q "$ATARI800_DIR" "$ATARI800_COMMIT" 2>/dev/null || true
  git -C "$SRC" -c advice.detachedHead=false checkout -q -f "$ATARI800_COMMIT"
  git -C "$SRC" reset -q --hard
  git -C "$SRC" clean -q -fdx
else
  tgz="$THIRD_PARTY/atari800-build/$(basename "$ATARI800_TARBALL_URL")"
  if [ ! -f "$tgz" ]; then
    if have curl; then curl -fsSL -o "$tgz.part" "$ATARI800_TARBALL_URL"
    else python3 -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' "$ATARI800_TARBALL_URL" "$tgz.part"
    fi || die "download failed: $ATARI800_TARBALL_URL"
    mv -f "$tgz.part" "$tgz"
  fi
  if have sha256sum; then sum="$(sha256sum "$tgz")"; else sum="$(shasum -a 256 "$tgz")"; fi
  if [ "${sum%% *}" != "$ATARI800_TARBALL_SHA256" ]; then
    rm -f "$tgz"
    die "checksum mismatch for $(basename "$tgz"): got ${sum%% *}, expected $ATARI800_TARBALL_SHA256"
  fi
  SRC="$THIRD_PARTY/atari800-build/src-tarball"
  rm -rf "$SRC"; mkdir -p "$SRC"
  tar -xzf "$tgz" -C "$SRC" --strip-components=1
  # its own repository: inside the a8dev checkout `git apply` would otherwise skip every file
  git -C "$SRC" init -q
fi
cp "$A8_ROOT"/emulator/ext/a8h.[ch] "$SRC/src/"
for p in "$A8_ROOT"/emulator/patches/*.patch; do
  git -C "$SRC" apply --whitespace=nowarn "$p" || die "patch failed: $(basename "$p")"
  ok "applied $(basename "$p")"
done
log="$THIRD_PARTY/atari800-build/build.log"
: >"$log"
grep -q A8H "$SRC/src/cpu.c" || die "the a8h patches did not apply to $SRC"
if [ "$tarball" = 0 ]; then
  ( cd "$SRC" && autoreconf -fi ) >>"$log" 2>&1 || { tail -30 "$log"; die "autoreconf failed (full log: $log)"; }
fi

# zlib is optional: it is only needed to read gzip state files
zlib_cpp=""; zlib_lib=""
probe="$THIRD_PARTY/atari800-build/zlib-probe"
if printf '#include <zlib.h>\nint main(void){gzFile g = gzopen("x", "rb"); return g ? gzclose(g) : 0;}\n' \
    | cc -x c - -o "$probe" -lz >>"$log" 2>&1; then
  zlib_cpp="-DA8H_ZLIB"; zlib_lib="-lz"
else
  warn "zlib not found: building without it (loadstate reads only uncompressed state files)"
fi
rm -f "$probe"

# --disable-download: Atari800 7.x can fetch ROMs from the net; the harness
# only ever uses the built-in AltirraOS / Altirra BASIC (a8h.h refuses to build otherwise).
common=(--disable-download --without-mp3 --without-readline --disable-netsio --disable-riodevice
        --disable-pbi_xld --disable-voicebox --disable-pbi_bb --disable-pbi_mio --disable-onscreenkeyboard
        --disable-crashmenu --disable-monitorbreakpoints)
export CPPFLAGS="${CPPFLAGS:-} -DA8H${zlib_cpp:+ $zlib_cpp}"
# libatari800 leaves NEW_CYCLE_EXACT off; the SDL build has it on. Both must
# emulate the same machine (a window recording replays headless).
headless_cpp="-DNEW_CYCLE_EXACT"
# configure --target=libatari800 appends -Werror to CFLAGS; GCC (Linux) then
# stops at a harmless "ULONG redefined" warning that clang's
# -Wno-macro-redefined hides. make CFLAGS=... below replaces the configured
# CFLAGS (without -Werror) in every Makefile, automake ones included.
headless_cflags="-O2 -g -Wno-macro-redefined -Wno-unknown-warning-option"

# headless: the libatari800 target (no SDL, no window) + the a8h main loop
B="$THIRD_PARTY/atari800-build/headless"
rm -rf "$B"; mkdir -p "$B"
( cd "$B" && CPPFLAGS="$CPPFLAGS $headless_cpp" LIBS="$zlib_lib" CFLAGS="-O2 -g -Wno-macro-redefined -Wno-unknown-warning-option" "$SRC/configure" --target=libatari800 "${common[@]}" ) >>"$log" 2>&1 \
  || { tail -30 "$log"; die "configure (headless) failed (full log: $log)"; }
make -C "$B" -j"$(ncpu)" CFLAGS="$headless_cflags" >>"$log" 2>&1 || { tail -30 "$log"; die "build (headless) failed (full log: $log)"; }
cc -O2 -I"$B/src" -I"$SRC/src" -DA8H $zlib_cpp -DNEW_CYCLE_EXACT -DHAVE_CONFIG_H -o "$B/atari800-a8h" \
  "$A8_ROOT/emulator/ext/a8h_headless_main.c" "$B/src/libatari800.a" -lm $zlib_lib >>"$log" 2>&1 \
  || { tail -30 "$log"; die "link (headless) failed (full log: $log)"; }
ok "headless emulator built"

# window: the SDL2 target, same harness
if [ "$want_sdl" = 1 ]; then
  W="$THIRD_PARTY/atari800-build/sdl"
  rm -rf "$W"; mkdir -p "$W"
  ( cd "$W" && CFLAGS="-O2 -g" "$SRC/configure" --target=default --with-video=sdl2 --with-sound=sdl2 --without-opengl "${common[@]}" ) >>"$log" 2>&1 \
    || { tail -30 "$log"; die "configure (SDL2) failed (full log: $log)"; }
  make -C "$W" -j"$(ncpu)" >>"$log" 2>&1 || { tail -30 "$log"; die "build (SDL2) failed (full log: $log)"; }
  ok "window emulator built"
fi

install_bin() {   # copy next to the live binary, then rename over it (same filesystem)
  local from="$1" to="$2" tmp="$2.new.$$"
  mkdir -p "$(dirname "$to")"
  cp "$from" "$tmp" && chmod +x "$tmp" && mv -f "$tmp" "$to" || { rm -f "$tmp"; die "could not install $to"; }
  ok "installed $to"
}
install_bin "$B/atari800-a8h" "$ATARI800_BIN"
[ "$want_sdl" = 1 ] && install_bin "$W/src/atari800" "$ATARI800_SDL_BIN"
mkdir -p "$ATARI800_DIR/build"
cp "$log" "$ATARI800_DIR/build/build.log"
"$ATARI800_BIN" -help >/dev/null 2>&1 || true
ok "done (running emulators keep the old binaries)"
