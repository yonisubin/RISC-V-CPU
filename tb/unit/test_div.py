import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import CORNERS, M32, operand_pairs, settle, signed

DIV, DIVU, REM, REMU = range(4)
LATENCY = 32  # cycles from the start cycle to the done cycle


def model(op, a, b):
    if op in (DIV, REM):
        a, b = signed(a), signed(b)
    if b == 0:
        quotient, remainder = -1, a
    else:  # truncate towards zero; signed overflow wraps by itself
        quotient = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
        remainder = a - quotient * b
    return (quotient if op in (DIV, DIVU) else remainder) & M32


async def reset(dut):
    dut.rst_ni.value = 0
    dut.start_i.value = dut.flush_i.value = 0
    dut.op_i.value = dut.a_i.value = dut.b_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1
    await FallingEdge(dut.clk_i)


def drive(dut, op, a, b, start=1):
    dut.start_i.value = start
    dut.op_i.value = op
    dut.a_i.value = a
    dut.b_i.value = b


async def divide(dut, rng, op, a, b, hold):
    """One division, starting now; returns in the cycle after done."""
    drive(dut, op, a, b)
    await settle()
    assert dut.busy_o.value == 0 and dut.done_o.value == 0
    for cycle in range(1, LATENCY + 1):
        await FallingEdge(dut.clk_i)
        # The operands are only sampled at the start.
        drive(dut, rng.randrange(4), rng.getrandbits(32), rng.getrandbits(32), start=hold)
        await settle()
        assert dut.busy_o.value == 1
        assert dut.done_o.value == (cycle == LATENCY), f"cycle {cycle}"
    got, want = int(dut.result_o.value), model(op, a, b)
    assert got == want, f"op {op:02b} {a:#x} {b:#x}: got {got:#x}, want {want:#x}"
    await FallingEdge(dut.clk_i)


async def expect_idle(dut, cycles):
    dut.start_i.value = 0
    for _ in range(cycles):
        await settle()
        assert dut.busy_o.value == 0 and dut.done_o.value == 0
        await FallingEdge(dut.clk_i)


@cocotb.test()
async def special_cases(dut):
    rng = random.Random(9)
    await reset(dut)
    # Literal values from the ISA manual, independent of the model.
    for op, a, b, want in [
        (DIV, 0x80000000, M32, 0x80000000),
        (REM, 0x80000000, M32, 0),
        (DIV, 0x80000000, 0, M32),
        (DIV, 7, 0, M32),
        (DIVU, 7, 0, M32),
        (REM, 0xFFFFFFF9, 0, 0xFFFFFFF9),
        (REMU, 0xFFFFFFF9, 0, 0xFFFFFFF9),
        (DIV, 0xFFFFFFF9, 2, 0xFFFFFFFD),
        (REM, 0xFFFFFFF9, 2, 0xFFFFFFFF),
        (REM, 7, 0xFFFFFFFE, 1),
    ]:
        assert model(op, a, b) == want
        await divide(dut, rng, op, a, b, hold=1)


@cocotb.test()
async def matches_model(dut):
    rng = random.Random(10)
    await reset(dut)
    for op in range(4):
        for a, b in operand_pairs(rng, 1000):
            await divide(dut, rng, op, a, b, hold=rng.randrange(2))
            if rng.random() < 0.2:
                await expect_idle(dut, rng.randrange(1, 4))


@cocotb.test()
async def held_start_does_not_restart(dut):
    rng = random.Random(11)
    await reset(dut)
    await divide(dut, rng, DIVU, 100, 7, hold=1)
    await expect_idle(dut, 40)


@cocotb.test()
async def flush_aborts_at_any_point(dut):
    rng = random.Random(12)
    await reset(dut)
    for cycle in range(LATENCY + 1):  # 0 = together with the start
        drive(dut, DIV, rng.choice(CORNERS), 3)
        for _ in range(cycle):
            await FallingEdge(dut.clk_i)
        dut.flush_i.value = 1
        await FallingEdge(dut.clk_i)
        dut.flush_i.value = 0
        if cycle % 2:
            await expect_idle(dut, 35)
        await divide(dut, rng, rng.randrange(4), rng.getrandbits(32), rng.randrange(1, 999), hold=1)


@cocotb.test()
async def reset_aborts(dut):
    await reset(dut)
    drive(dut, DIV, 100, 7)
    for _ in range(5):
        await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 0  # asynchronous
    await settle()
    assert dut.busy_o.value == 0
    dut.start_i.value = 0
    dut.rst_ni.value = 1
    await expect_idle(dut, 40)
