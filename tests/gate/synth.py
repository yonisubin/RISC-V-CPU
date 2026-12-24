#!/usr/bin/env python3
"""Synthesises `soc` to flat SG13G2 standard cells: tests/gate/synth.py OUT.v

The parameters are the chip's own (50 MHz, 115200 baud). sram_wrap stays a black
box. retire_o has no pads, so it is disconnected first, as on the chip. Run it
with the Python that has pyosys ($RV_TOOLS/venv/bin/python3).
"""

import argparse
import os
from pathlib import Path

from pyosys import libyosys as ys

ROOT = Path(__file__).resolve().parents[2]
PDK = Path(os.environ.get("RV_TOOLS", "/opt/rv")) / "pdk/ihp-sg13g2/libs.ref/sg13g2_stdcell"
PERIOD_PS = 20_000


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--rtl", type=Path, default=ROOT / "rtl")
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)

    pkg = args.rtl / "core/rv_pkg.sv"
    sources = [pkg, *(f for d in ("core", "soc") for f in sorted((args.rtl / d).glob("*.sv")) if f != pkg)]
    lib = PDK / "lib/sg13g2_stdcell_slow_1p08V_125C.lib"

    design = ys.Design()

    def run(*command):
        ys.Pass.call(design, [str(c) for c in command])

    run("read_slang", "--top", "soc", "--blackboxed-module", "sram_wrap", *sources)
    run("delete", "-output", "soc/w:retire_o*")
    run("synth", "-top", "soc", "-flatten")
    run("check", "-assert")
    run("dfflibmap", "-liberty", lib)
    run("abc", "-liberty", lib, "-D", PERIOD_PS)
    run("hilomap", "-hicell", "sg13g2_tiehi", "L_HI", "-locell", "sg13g2_tielo", "L_LO")
    run("setundef", "-zero")
    run("opt_clean", "-purge")
    # Anything but library cells and the RAMs would not be a gate-level netlist.
    run("select", "-assert-none", "soc/t:$*")
    run("stat", "-liberty", lib)
    run("write_verilog", "-noattr", "-noexpr", "-nohex", "-nodec", args.output)


if __name__ == "__main__":
    main()
