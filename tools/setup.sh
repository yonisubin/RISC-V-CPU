#!/usr/bin/env bash
# Installs the toolchain at pinned versions. Safe to re-run.
#
#   tools/setup.sh [sim] [spike] [asic] [formal]     (default: the first three)
#
# Target directory: $RV_TOOLS, default /opt/rv. Needs Ubuntu 24.04 or similar,
# and Python 3.10 or newer.
set -euo pipefail

RV_TOOLS=${RV_TOOLS:-/opt/rv}
VERILATOR=5.54.0
COCOTB=2.1.0
PYTEST=9.2.0
XDIST=3.9.0
RISCV_TESTS_REV=d11abcf43810c3f3abcb3e033d4b7de165cd07e7
LIBRELANE=3.1.0
KLAYOUT=0.30.14
KLAYOUT_SHA256=7a9ce3a5001894dc6a4bd61057b7cf8f95e76152e0e754d2c4cf7fa8bcc4ddf0
SPIKE_REV=78cc59e5ef665e37cb397f14d32713a85f56bde3
SPIKE_PATCH=1   # change this when the edits to Spike below change
PDK_REV=e73adb4045731ddec21634146d536380057f6a26   # revision pinned by LibreLane
OSS_CAD=2026-12-01   # yosys, sby and solvers for tests/formal; 2.5 GB unpacked
OSS_CAD_SHA256=0c8a46ef2026f4672916534f2c417c55eb378988ad5961bb01b9c09ff7c1bb93
RISCV_FORMAL_REV=c992aa61fdfe0846c5ed90324c596202a1c69b76

SUDO=; [ "$(id -u)" = 0 ] || SUDO=sudo
VENV=$RV_TOOLS/venv

# fetch <url> <revision> <directory>: shallow checkout of one commit
fetch() {
  [ -d "$3/.git" ] || git init -q "$3"
  git -C "$3" fetch -q --depth 1 --filter=blob:none "$1" "$2"
  git -C "$3" checkout -q --force FETCH_HEAD
}

base() {
  [ -w "$RV_TOOLS" ] || { $SUDO mkdir -p "$RV_TOOLS"; $SUDO chown "$(id -u)" "$RV_TOOLS"; }
  $SUDO apt-get update -qq
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
    git curl make g++ perl python3-venv device-tree-compiler \
    gcc-riscv64-unknown-elf picolibc-riscv64-unknown-elf >/dev/null
  [ -x "$VENV/bin/python3" ] || python3 -m venv "$VENV"
}

sim() {
  "$VENV/bin/pip" install -q "verilator==$VERILATOR" "cocotb==$COCOTB" "pytest==$PYTEST" "pytest-xdist==$XDIST"
  # The package only provides `verilator-cli`, which looks up `verilator` on
  # PATH. These wrappers must call the real binaries: a link to verilator-cli
  # would make it launch itself forever.
  local root b
  root=$("$VENV/bin/python3" -c 'import verilator, os; print(os.path.dirname(verilator.__file__))')
  for b in verilator verilator_coverage; do
    printf '#!/bin/sh\nexport VERILATOR_ROOT=%s\nexec %s/bin/%s "$@"\n' \
      "$root" "$root" "$b" >"$VENV/bin/$b"
    chmod +x "$VENV/bin/$b"
  done
  mkdir -p "$RV_TOOLS/src"
  fetch https://github.com/riscv-software-src/riscv-tests "$RISCV_TESTS_REV" "$RV_TOOLS/src/riscv-tests"
  git -C "$RV_TOOLS/src/riscv-tests" submodule update -q --init --depth 1 env
  "$VENV/bin/verilator" --version
}

spike() {
  if [ -x "$RV_TOOLS/spike/bin/spike" ] && [ "$(cat "$RV_TOOLS/spike/REV" 2>/dev/null)" = "$SPIKE_REV-$SPIKE_PATCH" ]; then
    echo "spike: up to date"
    return
  fi
  local src=$RV_TOOLS/src/spike
  mkdir -p "$src"
  fetch https://github.com/riscv-software-src/riscv-isa-sim "$SPIKE_REV" "$src"
  # Spike places its boot ROM and UART where this design has RAM, with no option
  # to move them. (The debug module at 0 is removed at run time with --no-dm.)
  sed -i -e 's/^\(#define DEFAULT_RSTVEC *\).*/\10x70000000/' \
    -e 's/^\(#define NS16550_BASE *\).*/\10x60000000/' "$src/riscv/platform.h"
  git -C "$src" submodule update -q --init --depth 1 --recursive
  mkdir -p "$src/build"
  (cd "$src/build" && ../configure --prefix="$RV_TOOLS/spike" && make -j"$(nproc)" install) \
    >"$src/build.log" 2>&1 || { tail -20 "$src/build.log"; return 1; }
  echo "$SPIKE_REV-$SPIKE_PATCH" >"$RV_TOOLS/spike/REV"
  echo "spike: installed"
}

asic() {
  "$VENV/bin/pip" install -q "librelane[tools]==$LIBRELANE"
  # For gate-level simulation
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq iverilog >/dev/null
  # The Python package has no application, which the PDK's DRC deck needs.
  if [ "$(klayout -zz -v 2>/dev/null)" != "KLayout $KLAYOUT" ]; then
    local deb
    deb=$(mktemp --suffix=.deb)
    curl -fsSL -o "$deb" "https://www.klayout.org/downloads/Ubuntu-24/klayout_$KLAYOUT-1_amd64.deb"
    echo "$KLAYOUT_SHA256  $deb" | sha256sum -c --quiet
    chmod 644 "$deb"
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$deb" >/dev/null
    rm -f "$deb"
  fi
  local pdk=$RV_TOOLS/pdk
  [ -d "$pdk/.git" ] || git init -q "$pdk"
  git -C "$pdk" sparse-checkout set ihp-sg13g2/libs.ref \
    ihp-sg13g2/libs.tech/{librelane,klayout,magic,netgen,openroad,parasitics}
  fetch https://github.com/IHP-GmbH/IHP-Open-PDK "$PDK_REV" "$pdk"
  # KLayout needs these two to draw IHP's cells, such as the seal ring.
  git -C "$pdk" submodule update -q --init --depth 1 \
    ihp-sg13g2/libs.tech/klayout/python/{pycell4klayout-api,pypreprocessor}
  "$VENV/bin/librelane" --version | head -1
}

# Kept off PATH: the suite has its own yosys and verilator, which must not
# shadow the pinned ones. tests/formal/run.py calls it by full path.
formal() {
  if [ "$(cat "$RV_TOOLS/oss-cad-suite/VERSION" 2>/dev/null)" != "${OSS_CAD//-/}" ]; then
    local tgz
    tgz=$(mktemp --suffix=.tgz)
    curl -fsSL -o "$tgz" "https://github.com/YosysHQ/oss-cad-suite-build/releases/download/$OSS_CAD/oss-cad-suite-linux-x64-${OSS_CAD//-/}.tgz"
    echo "$OSS_CAD_SHA256  $tgz" | sha256sum -c --quiet
    rm -rf "$RV_TOOLS/oss-cad-suite"
    tar xzf "$tgz" -C "$RV_TOOLS"
    rm -f "$tgz"
  fi
  mkdir -p "$RV_TOOLS/src"
  fetch https://github.com/YosysHQ/riscv-formal "$RISCV_FORMAL_REV" "$RV_TOOLS/src/riscv-formal"
  "$RV_TOOLS/oss-cad-suite/bin/sby" --version
}

[ $# -gt 0 ] || set -- sim spike asic
for t in "$@"; do
  case $t in sim | spike | asic | formal) ;; *) echo "unknown component: $t" >&2; exit 2 ;; esac
done
base
for t in "$@"; do "$t"; done
