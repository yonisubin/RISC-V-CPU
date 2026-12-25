"""Checks that rtl/tech/sram_wrap.sv behaves like rtl/soc/sram_wrap.sv.

The macro version uses the PDK's own Verilog model of the SRAM. Run with
    python3 -m pytest asic/tests/test_sram_macro.py
"""

import os
import random
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[2]
PDK = Path(os.environ.get("RV_TOOLS", "/opt/rv")) / "pdk/ihp-sg13g2"
SRAM = PDK / "libs.ref/sg13g2_sram/verilog"
WORDS = 16384


def test_sram_macro():
    build = ROOT / "build/unit/sram_macro"
    build.mkdir(parents=True, exist_ok=True)
    model = build / "sram_wrap_model.sv"
    text = (ROOT / "rtl/soc/sram_wrap.sv").read_text()
    assert text.count("module sram_wrap ") == 1
    model.write_text(text.replace("module sram_wrap ", "module sram_wrap_model "))

    runner = get_runner("verilator")
    runner.build(
        sources=[
            model,
            SRAM / "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
            SRAM / "RM_IHPSG13_1P_2048x32_c2_bm_bist.v",
            ROOT / "rtl/tech/sram_wrap.sv",
            ROOT / "asic/tests/sram_compare_tb.sv",
        ],
        hdl_toplevel="sram_compare_tb",
        defines={"FUNCTIONAL": 1},
        build_dir=build,
        build_args=["--no-timing", "-Wno-fatal"],
        always=True,
    )
    runner.test(
        hdl_toplevel="sram_compare_tb",
        test_module="test_sram_macro",
        test_dir=Path(__file__).parent,
        build_dir=build,
        results_xml=build / "results.xml",
    )


@cocotb.test()
async def matches_model(dut):
    rng = random.Random(1)
    dut.req_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    expected = [None] * WORDS
    last = None

    async def access(op, addr, be=0xF, data=0):
        nonlocal last
        dut.req_i.value = op != "idle"
        # Idle cycles drive arbitrary values on the other inputs.
        dut.we_i.value = op == "write" if op != "idle" else rng.randrange(2)
        dut.be_i.value = be
        dut.addr_i.value = addr
        dut.wdata_i.value = data
        await FallingEdge(dut.clk_i)
        if op == "read":
            last = expected[addr]
        elif op == "write":
            mask = sum(0xFF << (8 * i) for i in range(4) if be >> i & 1)
            expected[addr] = ((expected[addr] or 0) & ~mask) | (data & mask)
        if last is not None:
            model, macro = int(dut.rdata_model_o.value), int(dut.rdata_macro_o.value)
            assert model == macro == last, f"{op} {addr:#x} be={be:#x}"

    for a in range(WORDS):
        await access("write", a, data=rng.getrandbits(32))
    # Few low addresses, so that banks and words collide often.
    hot = [bank << 11 | word for bank in range(8) for word in (0, 1, 1023, 2047)]
    for _ in range(100_000):
        a = rng.choice(hot) if rng.random() < 0.5 else rng.randrange(WORDS)
        op = rng.choices(["read", "write", "idle"], [4, 4, 2])[0]
        await access(op, a, rng.randrange(16), rng.getrandbits(32))
    for a in range(WORDS):
        await access("read", a)
