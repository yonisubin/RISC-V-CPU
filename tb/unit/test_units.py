"""Builds and runs each block's cocotb tests. Run with `make unit`."""

from dataclasses import dataclass, field
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[2]
PKG = "rtl/core/rv_pkg.sv"


@dataclass
class Unit:
    top: str
    sources: list[str]
    module: str = ""  # test module, test_<top> unless given
    parameters: dict = field(default_factory=dict)
    env: dict = field(default_factory=dict)


def regfile(bypass: int) -> Unit:
    return Unit(
        "regfile",
        ["rtl/core/regfile.sv"],
        parameters={"BYPASS": f"1'b{bypass}"},
        env={"REGFILE_BYPASS": str(bypass)},
    )


UNITS = {
    "counter": Unit("counter", ["asic/smoke/counter.sv"], parameters={"WIDTH": 8}),
    "sram_wrap": Unit("sram_wrap", ["rtl/soc/sram_wrap.sv"], parameters={"WORDS": 256}),
    "alu": Unit("alu", [PKG, "rtl/core/alu.sv"]),
    "branch": Unit("branch", ["rtl/core/branch.sv"]),
    "decoder": Unit(
        "decoder_tb",
        [PKG, "rtl/core/decoder.sv", "rtl/core/immgen.sv", "tb/unit/decoder_tb.sv"],
        module="test_decoder",
    ),
    "regfile": regfile(bypass=1),
    "regfile_no_bypass": regfile(bypass=0),
    "store_align": Unit("store_align", ["rtl/core/store_align.sv"]),
    "load_align": Unit("load_align", ["rtl/core/load_align.sv"]),
    "mul": Unit("mul", ["rtl/core/mul.sv"]),
    "div": Unit("div", ["rtl/core/div.sv"]),
    "csr": Unit("csr", ["rtl/core/csr.sv"]),
    "rst_sync": Unit("rst_sync", ["rtl/soc/rst_sync.sv"]),
    "clint": Unit("clint", ["rtl/soc/clint.sv"], parameters={"CLK_HZ": 4_000_000}),
    "uart": Unit("uart", ["rtl/soc/uart.sv"]),
    "gpio": Unit("gpio", ["rtl/soc/gpio.sv"]),
    "boot_rom": Unit("boot_rom", ["rtl/soc/boot_rom.sv"]),
}


@pytest.mark.parametrize("name", UNITS)
def test_unit(name):
    unit = UNITS[name]
    build_dir = ROOT / "build" / "unit" / name
    runner = get_runner("verilator")
    runner.build(
        sources=[ROOT / s for s in unit.sources],
        hdl_toplevel=unit.top,
        parameters=unit.parameters,
        build_dir=build_dir,
        build_args=["-Wall", "--assert"],
        always=True,
    )
    runner.test(
        hdl_toplevel=unit.top,
        test_module=unit.module or f"test_{unit.top}",
        test_dir=Path(__file__).parent,
        build_dir=build_dir,
        extra_env=unit.env,
        results_xml=build_dir / "results.xml",
    )
