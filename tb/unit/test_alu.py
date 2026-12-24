import random

import cocotb
from common import M32, operand_pairs, settle, signed

# Keyed by {funct7[5], funct3}
OPS = {
    0b0000: lambda a, b: a + b,
    0b1000: lambda a, b: a - b,
    0b0001: lambda a, b: a << (b & 31),
    0b0010: lambda a, b: signed(a) < signed(b),
    0b0011: lambda a, b: a < b,
    0b0100: lambda a, b: a ^ b,
    0b0101: lambda a, b: a >> (b & 31),
    0b1101: lambda a, b: signed(a) >> (b & 31),
    0b0110: lambda a, b: a | b,
    0b0111: lambda a, b: a & b,
}


@cocotb.test()
async def matches_model(dut):
    rng = random.Random(1)
    for op, model in OPS.items():
        dut.op_i.value = op
        for a, b in operand_pairs(rng, 2000):
            dut.a_i.value = a
            dut.b_i.value = b
            await settle()
            assert int(dut.result_o.value) == int(model(a, b)) & M32, f"op {op:04b} {a:#x} {b:#x}"


@cocotb.test()
async def every_shift_amount(dut):
    for op in (0b0001, 0b0101, 0b1101):
        for a in (0x80000001, 0x7FFFFFFE, M32):
            for b in range(64):  # only the low five bits count
                dut.op_i.value = op
                dut.a_i.value = a
                dut.b_i.value = b
                await settle()
                assert int(dut.result_o.value) == OPS[op](a, b) & M32, (op, hex(a), b)
