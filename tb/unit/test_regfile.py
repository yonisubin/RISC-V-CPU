import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import settle

BYPASS = os.environ["REGFILE_BYPASS"] == "1"


@cocotb.test()
async def random_traffic_matches_model(dut):
    rng = random.Random(5)
    dut.rst_ni.value = 0
    dut.we_i.value = 0
    dut.rd_addr_i.value = dut.rd_data_i.value = 0
    dut.rs1_addr_i.value = dut.rs2_addr_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1

    regs = [0] * 32
    for _ in range(20000):
        we, rd, data = rng.random() < 0.7, rng.randrange(32), rng.getrandbits(32)
        # Often read the register being written, to exercise the bypass.
        reads = [rng.choice([rd, rng.randrange(32)]) for _ in range(2)]
        dut.we_i.value = we
        dut.rd_addr_i.value = rd
        dut.rd_data_i.value = data
        dut.rs1_addr_i.value, dut.rs2_addr_i.value = reads
        await settle()
        for port, addr in zip((dut.rs1_data_o, dut.rs2_data_o), reads):
            want = data if BYPASS and we and addr == rd and addr != 0 else regs[addr]
            assert int(port.value) == want, f"x{addr}"
        await FallingEdge(dut.clk_i)
        if we and rd:
            regs[rd] = data

    dut.we_i.value = 0
    dut.rst_ni.value = 0
    for addr in range(32):
        dut.rs1_addr_i.value = addr
        await settle()
        assert dut.rs1_data_o.value == 0
