"""Builds and runs each block's cocotb tests. Run with `make unit`."""

import os
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[2]

# name: (sources, parameters)
UNITS = {
    "counter": (["asic/smoke/counter.sv"], {"WIDTH": 8}),
    "sram_wrap": (["rtl/soc/sram_wrap.sv"], {"WORDS": 256}),
}


@pytest.mark.parametrize("name", UNITS)
def test_unit(name):
    sources, parameters = UNITS[name]
    build_dir = ROOT / "build" / "unit" / name
    runner = get_runner(os.environ.get("SIM", "verilator"))
    runner.build(
        sources=[ROOT / s for s in sources],
        hdl_toplevel=name,
        parameters=parameters,
        build_dir=build_dir,
        build_args=["-Wall", "--assert"],
        always=True,
    )
    runner.test(
        hdl_toplevel=name,
        test_module=f"test_{name}",
        test_dir=Path(__file__).parent,
        build_dir=build_dir,
        results_xml=build_dir / "results.xml",
    )
