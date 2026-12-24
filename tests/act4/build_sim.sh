#!/usr/bin/env bash
# Builds the two simulators for the certification tests: the pipelined core with
# the chip's 64 KiB RAMs, and the same with 256 KiB RAMs for the tests that need
# more. Both have the test interrupt register in sim/tb_top.sv.
#
#   tests/act4/build_sim.sh [output directory]     (default: build/act4)
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:-build/act4}
export PATH=${RV_TOOLS:-/opt/rv}/venv/bin:$PATH

core=(rtl/core/rv_pkg.sv $(ls rtl/core/*.sv | grep -v rv_pkg.sv))
soc=($(ls rtl/soc/*.sv | grep -v -e /soc.sv -e /memory.sv))

# build <name> <memory module> <KiB per RAM>
build() {
  mkdir -p "$out/$1"
  # The harness has the RAM size as a constant
  sed "s/kMemBytes = 64 \* 1024;/kMemBytes = $3 * 1024;/" tb/sim/sim_main.cpp >"$out/$1/sim_main.cpp"
  grep -q "kMemBytes = $3 \* 1024;" "$out/$1/sim_main.cpp"
  verilator --cc --exe --build -j 2 -Wall --assert -O3 --top-module tb_top --Mdir "$out/$1" \
    -CFLAGS "-std=c++17 -O2 -I$PWD/tb/sim" \
    "${core[@]}" "${soc[@]}" "$2" tests/act4/sim/tb_top.sv "$PWD/$out/$1/sim_main.cpp" \
    >"$out/$1/build.log" 2>&1 || { cat "$out/$1/build.log"; exit 1; }
}
mkdir -p "$out"
out=$(realpath --relative-to=. "$out")
build sim rtl/soc/memory.sv 64
build sim-256k tests/act4/sim/256k/memory.sv 256
echo "$out/sim/Vtb_top $out/sim-256k/Vtb_top"
