import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import M32, operand_pairs, signed

# Keyed by funct3[1:0]
OPS = {
    0b00: lambda a, b: a * b,
    0b01: lambda a, b: signed(a) * signed(b) >> 32,
    0b10: lambda a, b: signed(a) * b >> 32,
    0b11: lambda a, b: a * b >> 32,
}


@cocotb.test()
async def matches_model(dut):
    rng = random.Random(8)
    dut.rst_ni.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1
    for op, model in OPS.items():
        dut.op_i.value = op
        for a, b in operand_pairs(rng, 3000):
            dut.a_i.value = a
            dut.b_i.value = b
            await FallingEdge(dut.clk_i)  # one rising edge after the operands
            assert int(dut.result_o.value) == model(a, b) & M32, f"op {op:02b} {a:#x} {b:#x}"
