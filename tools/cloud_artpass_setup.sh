#!/usr/bin/env bash
# Set up a Linux cloud environment for the middle of an art pass: the Blender renders, the grade and strokes,
# the layer cut and the occlusion audit. The cloud lane of studies/village-cave-campaign/README.md
# ("Splitting an art pass"); none of it reads the game install.
#
#   From the cloud environment's setup script (it runs as root on Ubuntu 24.04 before Claude Code starts). A setup
#   script holds at most 100 lines of at most 200 bytes each, and this file is longer, so do NOT paste it there.
#   Either call it from the checkout (the setup script starts in the directory that holds the checkouts; the
#   `|| echo` keeps a session without the repository, or a failed download, from failing to start):
#       bash Dream-World-IX/tools/cloud_artpass_setup.sh || echo "WARNING: art-pass setup failed"
#   or give the environment a short inline version of the steps below. The owner's "Dream-World-IX" environment
#   does that (23 lines; studies/village-cave-campaign/README.md, "Once: the cloud environment").
#   From a checkout (as root, or with sudo):
#       bash tools/cloud_artpass_setup.sh
#   In a session, to see what is there without installing anything:
#       bash tools/cloud_artpass_setup.sh --check
#
# What it installs:
#   Blender ${BLENDER_VERSION} for Linux x64 under /opt, linked as /usr/local/bin/blender, and BLENDER set to it in
#   /etc/profile.d/ff9-blender.sh and /etc/environment (blockout/run.py also finds `blender` on the PATH);
#   the X11/GL client libraries Blender's binary links even when it runs headless (-b);
#   numpy (below 2.5), scipy and Pillow for the study's CPython steps (wire, cams, finish, occlusion, check).
#   The lane also runs on numpy 2.5, which removed 2-D np.cross (blockout/planlib.py now writes it out by hand);
#   the pin keeps a cloud image's newer numpy (2.5.3 on the first run) at the version the lane was measured on.
# There is no GPU: Cycles renders on the CPU (blockout/bl_block.py looks for a HIP GPU and keeps the CPU when it
# finds none; the render log says "render device: CPU: no HIP GPU found").
#
# NETWORK. download.blender.org answers scripted downloads with a browser challenge (HTTP 403), so this script
# fetches from Blender's official mirrors (MIRRORS) and checks the file against the sha256 the release publishes
# (pinned below for 5.1.1). Those mirrors are NOT on the cloud environment's default (Limited) allowlist: add one
# of their hosts to the environment's allowed domains, or give it Full network access. PyPI and the Ubuntu
# archive are on the default allowlist. On the first cloud run mirrors.ocf.berkeley.edu and ftp.nluug.nl were
# refused and mirror.clarkson.edu served the file, so clarkson is tried first (the owner's environment allows it).
set -euo pipefail

BLENDER_VERSION="${BLENDER_VERSION:-5.1.1}"                # the owner's local Blender: the same renderer, the same noise
PINNED_VERSION="5.1.1"
PINNED_SHA256="6f9fff89fef154ef7974d1a1c4b916ab4bc1f5618bcb48d5befee1bd0a7c7f2a"   # blender-5.1.1-linux-x64.tar.xz
MIRRORS=(
  "https://mirror.clarkson.edu/blender"
  "https://mirrors.ocf.berkeley.edu/blender"
  "https://ftp.nluug.nl/pub/graphics/blender"
  "https://ftp.halifax.rwth-aachen.de/blender"
)
PREFIX="/opt"
LINK="/usr/local/bin/blender"
APT_LIBS=(xz-utils ca-certificates curl libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6
          libice6 libgl1 libegl1)
PY_DEPS=("numpy<2.5" scipy pillow)

SUDO=""
if [ "$(id -u)" != "0" ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi

say() { printf '%s\n' "$*"; }

series() { echo "$1" | cut -d. -f1,2; }                       # 5.1.1 -> 5.1

blender_dir() { echo "${PREFIX}/blender-${BLENDER_VERSION}-linux-x64"; }

check() {
  local ok=0 bl
  bl="${BLENDER:-}"
  [ -n "$bl" ] || bl="$(command -v blender || true)"
  if [ -z "$bl" ] || [ ! -x "$bl" ]; then
    say "MISSING blender (not on the PATH, BLENDER unset)"; ok=1
  else
    say "blender: $bl ($("$bl" --version 2>/dev/null | head -n 1))"
    local real missing
    real="$(readlink -f "$bl")"
    missing="$(ldd "$real" 2>/dev/null | grep 'not found' || true)"
    if [ -n "$missing" ]; then say "MISSING libraries for blender:"; say "$missing"; ok=1; fi
    if "$bl" -b --factory-startup --python-expr \
        "import bpy, numpy, OpenImageIO; print('BLENDER_PY_OK', bpy.app.version_string, numpy.__version__)" \
        2>/dev/null | grep -q BLENDER_PY_OK; then
      say "blender runs headless, with numpy and OpenImageIO"
    else
      say "BROKEN blender -b does not run (try: $bl -b --factory-startup --python-expr 'import bpy')"; ok=1
    fi
  fi
  say "BLENDER=${BLENDER:-<unset; run.py falls back to blender on the PATH>}"
  if python3 -c 'import sys; assert sys.version_info >= (3, 11), sys.version' 2>/dev/null; then
    say "python3: $(python3 -c 'import sys; print(sys.version.split()[0])')"
  else
    say "MISSING python3 >= 3.11 (the kit reads TOML with tomllib)"; ok=1
  fi
  local m miss=""
  for m in numpy scipy PIL; do
    python3 -c "import $m" 2>/dev/null || miss="$miss ${m/PIL/Pillow}"
  done
  if [ -z "$miss" ]; then
    say "python3 has numpy $(python3 -c 'import numpy; print(numpy.__version__)'), scipy, Pillow"
  else
    local pipargs
    pipargs="$(printf "'%s' " "${PY_DEPS[@]}")"
    say "MISSING for python3:$miss (python3 -m pip install ${pipargs% })"; ok=1
  fi
  say "cpus: $(nproc)  memory: $(free -g 2>/dev/null | awk '/^Mem:/ {print $2 " GB"}')  disk free: $(df -h / | awk 'NR==2 {print $4}')"
  return $ok
}

install_libs() {
  if command -v apt-get >/dev/null 2>&1; then
    say "apt: ${APT_LIBS[*]}"
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get update -qq || say "note: apt-get update failed; trying the install anyway"
    if ! $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "${APT_LIBS[@]}"; then
      say "note: one or more packages would not install; installing them one by one"
      for p in "${APT_LIBS[@]}"; do
        $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "$p" \
          || say "note: no package $p (the check below says whether blender misses it)"
      done
    fi
  else
    say "note: no apt-get; install Blender's X11/GL client libraries by hand if the check reports them missing"
  fi
}

install_blender() {
  local dir tarball sha s tmp
  dir="$(blender_dir)"
  if [ -x "$dir/blender" ]; then
    say "blender ${BLENDER_VERSION} already in $dir"
  else
    tarball="blender-${BLENDER_VERSION}-linux-x64.tar.xz"
    sha="${BLENDER_SHA256:-}"
    if [ -z "$sha" ] && [ "$BLENDER_VERSION" = "$PINNED_VERSION" ]; then sha="$PINNED_SHA256"; fi
    tmp="$(mktemp -d)"
    for m in "${MIRRORS[@]}"; do
      s="$m/release/Blender$(series "$BLENDER_VERSION")"
      if [ -z "$sha" ]; then                                   # another version: the release's own list
        sha="$(curl -fsSL --max-time 30 "$s/blender-${BLENDER_VERSION}.sha256" 2>/dev/null \
                 | awk -v f="$tarball" '$2 == f {print $1}')" || sha=""
      fi
      say "downloading $s/$tarball"
      if curl -fL --retry 3 --connect-timeout 20 -o "$tmp/$tarball" "$s/$tarball"; then break; fi
      say "note: $m did not serve it; trying the next mirror"
      rm -f "$tmp/$tarball"
    done
    [ -s "$tmp/$tarball" ] || { say "FAILED: no mirror served $tarball (is a mirror host on the allowed domains?)"; exit 1; }
    [ -n "$sha" ] || { say "FAILED: no sha256 for $tarball (set BLENDER_SHA256)"; exit 1; }
    echo "$sha  $tmp/$tarball" | sha256sum -c - || { say "FAILED: $tarball does not match its sha256"; exit 1; }
    $SUDO mkdir -p "$PREFIX"
    $SUDO tar -xJf "$tmp/$tarball" -C "$PREFIX"
    rm -rf "$tmp"
    [ -x "$dir/blender" ] || { say "FAILED: $dir/blender is not there after unpacking"; exit 1; }
  fi
  $SUDO ln -sfn "$dir/blender" "$LINK"
  printf 'export BLENDER=%s\n' "$LINK" | $SUDO tee /etc/profile.d/ff9-blender.sh >/dev/null
  if ! grep -q '^BLENDER=' /etc/environment 2>/dev/null; then
    printf 'BLENDER=%s\n' "$LINK" | $SUDO tee -a /etc/environment >/dev/null
  fi
  export BLENDER="$LINK"
  say "blender -> $LINK; BLENDER=$LINK (also put BLENDER=$LINK in the environment's variables to be sure)"
}

install_python_deps() {
  say "pip: ${PY_DEPS[*]}"
  if ! $SUDO python3 -m pip install -q "${PY_DEPS[@]}" 2>/dev/null; then
    # Ubuntu 24.04's system Python refuses pip without this (PEP 668); a throwaway VM is what it is for
    $SUDO python3 -m pip install -q --break-system-packages "${PY_DEPS[@]}"
  fi
}

case "${1:-}" in
  --check) check; exit $? ;;
  ""|--install) ;;
  *) say "usage: $0 [--check]"; exit 2 ;;
esac

install_libs
install_blender
install_python_deps
say "---- check"
check
