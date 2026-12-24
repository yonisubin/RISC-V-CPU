#!/usr/bin/env bash
# Installs what the architecture certification tests (ACT4) need, at pinned
# versions: the test framework, the Sail reference model, GCC 15 (the framework
# refuses the older one in Ubuntu 24.04) and uv, which installs the framework's
# Python packages from its lock file. Safe to re-run; needs 2 GB of disk space
# and `tools/setup.sh sim` to have run first. x86-64 only.
#
#   tests/act4/setup.sh
#
# Target directory: $RV_TOOLS, default /opt/rv.
set -euo pipefail

RV_TOOLS=${RV_TOOLS:-/opt/rv}
ACT4_REV=c7ca1b7778ec622f915c7b0f176683897492c044
SAIL=0.17.1                # the version this ACT4 revision requires
SAIL_SHA256=840cc6e51834ad9ef2906bb96f948aee6d5e18ddbe6d40fc30310c58b9d8893d
GCC=15.2.0-1               # xPack build; the framework needs GCC 15 or later
GCC_SHA256=aaaa8060c914851a3e5ee1ba82cc3d6f80972f90638a05c6e823a37557a33758
UV=0.13.17                 # the version in the framework's .mise.toml

VENV=$RV_TOOLS/venv

# fetch <url> <revision> <directory>: shallow checkout of one commit
fetch() {
  [ -d "$3/.git" ] || git init -q "$3"
  git -C "$3" fetch -q --depth 1 --filter=blob:none "$1" "$2"
  git -C "$3" checkout -q FETCH_HEAD
}

# unpack <url> <sha256> <directory>: verified download of a .tar.gz
unpack() {
  local tgz
  tgz=$(mktemp --suffix=.tar.gz)
  curl -fsSL -o "$tgz" "$1"
  echo "$2  $tgz" | sha256sum -c --quiet
  rm -rf "$3"
  mkdir -p "$3"
  tar xzf "$tgz" -C "$3" --strip-components=1
  rm -f "$tgz"
}

act4() {
  if [ "$("$RV_TOOLS/sail/bin/sail_riscv_sim" --version 2>/dev/null)" != "$SAIL" ]; then
    unpack "https://github.com/riscv/sail-riscv/releases/download/$SAIL/sail-riscv-Linux-x86_64.tar.gz" \
      "$SAIL_SHA256" "$RV_TOOLS/sail"
  fi
  if [ "$(cat "$RV_TOOLS/gcc15/VERSION" 2>/dev/null)" != "$GCC" ]; then
    unpack "https://github.com/xpack-dev-tools/riscv-none-elf-gcc-xpack/releases/download/v$GCC/xpack-riscv-none-elf-gcc-$GCC-linux-x64.tar.gz" \
      "$GCC_SHA256" "$RV_TOOLS/gcc15"
    echo "$GCC" >"$RV_TOOLS/gcc15/VERSION"
  fi
  local src=$RV_TOOLS/src/riscv-arch-test
  mkdir -p "$src"
  fetch https://github.com/riscv/riscv-arch-test "$ACT4_REV" "$src"
  "$VENV/bin/pip" install -q "uv==$UV"
  # --frozen: exactly the versions in uv.lock. The environment is separate from
  # $VENV, so the framework's packages cannot disturb the other tools.
  UV_PROJECT_ENVIRONMENT=$RV_TOOLS/act4-venv "$VENV/bin/uv" sync -q --frozen \
    --all-packages --no-dev --python "$VENV/bin/python3" --project "$src"
  # Generate the test sources, about 2 minutes. Vector tests are left out only
  # to save time: they can never apply to this core. The framework chooses among
  # the rest when run.py builds them.
  if [ "$(cat "$src/tests/GENERATED" 2>/dev/null)" != "$ACT4_REV" ]; then
    local vector
    vector=$(cd "$src/testplans" && ls V.csv Zv*.csv | sed 's/\.csv$//' | paste -sd,)
    (cd "$src" && "$RV_TOOLS/act4-venv/bin/testgen" testplans -o tests --jobs "$(nproc)" --exclude "$vector")
    echo "$ACT4_REV" >"$src/tests/GENERATED"
  fi
  echo "sail $("$RV_TOOLS/sail/bin/sail_riscv_sim" --version), act4 $(git -C "$src" rev-parse --short HEAD)"
}

[ -x "$VENV/bin/python3" ] || { echo "run tools/setup.sh sim first" >&2; exit 1; }
act4
