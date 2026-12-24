import random
import re
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

SOURCE = Path(__file__).resolve().parents[2] / "rtl/soc/boot_rom.sv"
WORDS = {int(a, 16): int(d, 16) for a, d in re.findall(r"10'h(\w+): rdata_o = 32'h(\w+);", SOURCE.read_text())}


@cocotb.test()
async def reads_like_a_synchronous_ram(dut):
    rng = random.Random(6)
    dut.rst_ni.value = 0
    dut.req_i.value = dut.addr_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1
    assert WORDS

    want = WORDS[0]
    for addr in [*range(1024), *(rng.randrange(1024) for _ in range(1000))]:
        req = rng.random() < 0.8
        dut.req_i.value = req
        dut.addr_i.value = addr
        await FallingEdge(dut.clk_i)
        if req:
            want = WORDS.get(addr, 0)
        assert int(dut.rdata_o.value) == want
