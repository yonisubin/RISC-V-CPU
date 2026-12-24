import random

import cocotb
from common import operand_pairs, settle, signed

CONDITIONS = {
    0b000: lambda a, b: a == b,
    0b001: lambda a, b: a != b,
    0b100: lambda a, b: signed(a) < signed(b),
    0b101: lambda a, b: signed(a) >= signed(b),
    0b110: lambda a, b: a < b,
    0b111: lambda a, b: a >= b,
}


@cocotb.test()
async def matches_model(dut):
    rng = random.Random(2)
    for funct3, model in CONDITIONS.items():
        dut.funct3_i.value = funct3
        for a, b in operand_pairs(rng, 2000):
            dut.rs1_i.value = a
            dut.rs2_i.value = b
            await settle()
            assert bool(dut.taken_o.value) == model(a, b), f"funct3 {funct3:03b} {a:#x} {b:#x}"
