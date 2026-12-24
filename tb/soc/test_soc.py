"""Builds and runs the SoC tests: pytest tb/soc/test_soc.py

`bus` replaces the core with a bus master driven by the test. The boot tests run
the bootloader on a core: `boot_ref` on the single-cycle reference core,
`boot` on the real one.
"""

import subprocess
import sys
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "rtl/core/rv_pkg.sv"
SOC = sorted((ROOT / "rtl/soc").glob("*.sv"))
CORE = [p for p in sorted((ROOT / "rtl/core").glob("*.sv")) if p != PKG]
REAL_CORE = ROOT / "rtl/core/core.sv"
# Also searched by the tests inside the simulator.
sys.path[:0] = [str(ROOT / "sw/boot"), str(ROOT / "tb/unit")]

# 16 clocks per bit and per microsecond keep the simulation short.
PARAMETERS = {"CLK_HZ": 16_000_000, "BAUD": 1_000_000}


def hello(march):
    """Builds hello for the clock and baud rate above; returns its .bin."""
    subprocess.run(
        [
            *("make", "-f", "sw/sw.mk", "hello", "SW_CONSOLE=uart", f"SW_MARCH={march}"),
            *("BUILD=build/soc", f"SW_CPU_HZ={PARAMETERS['CLK_HZ']}", f"SW_OPT=-O2 -DUART_BAUD={PARAMETERS['BAUD']}"),
        ],
        cwd=ROOT,
        check=True,
    )
    return ROOT / f"build/soc/sw/{march}-uart/hello.bin"


def run(name, core, module, env=None):
    build_dir = ROOT / "build" / "soc" / name
    runner = get_runner("verilator")
    runner.build(
        sources=[PKG, *core, *SOC],
        hdl_toplevel="soc",
        parameters=PARAMETERS,
        build_dir=build_dir,
        build_args=["-Wall", "--assert", "-O3"],
        always=True,
    )
    runner.test(
        hdl_toplevel="soc",
        test_module=module,
        test_dir=Path(__file__).parent,
        build_dir=build_dir,
        extra_env=env or {},
        results_xml=build_dir / "results.xml",
    )


def test_rom_matches_source():
    from mkrom import render

    subprocess.run(["make", "-f", "sw/boot/boot.mk", "BUILD=build/soc", "build/soc/boot/boot.elf"], cwd=ROOT, check=True)
    assert (ROOT / "rtl/soc/boot_rom.sv").read_text() == render(ROOT / "build/soc/boot/boot.elf")


def test_bus():
    run("bus", [ROOT / "tb/soc/stub/core.sv"], "bus_tests")


def test_boot_ref():
    core = [p for p in CORE if p != REAL_CORE]
    # The reference core leaves out what only the pipeline uses.
    core = [p for p in core if p.stem in ("alu", "branch", "decoder", "immgen", "load_align", "regfile", "store_align")]
    run("boot_ref", [*core, ROOT / "tb/ref/core_single.sv", ROOT / "tb/soc/ref/core.sv"], "boot_tests", {"HELLO": str(hello("rv32i"))})


@pytest.mark.skipif(not REAL_CORE.exists(), reason="no rtl/core/core.sv yet")
def test_boot():
    run("boot", CORE, "boot_tests", {"HELLO": str(hello("rv32im_zicsr_zifencei"))})
