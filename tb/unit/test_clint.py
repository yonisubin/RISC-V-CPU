import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import M32, settle

MSIP, CMP, CMPH, TIME, TIMEH = 0x0, 0x4000, 0x4004, 0xBFF8, 0xBFFC
DIV = 4  # clocks per microsecond, set in test_units.py


async def start(dut):
    dut.rst_ni.value = 0
    dut.we_i.value = 0
    dut.addr_i.value = dut.wdata_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 250, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1


async def write(dut, addr, data):
    dut.we_i.value = 1
    dut.addr_i.value = addr
    dut.wdata_i.value = data
    await FallingEdge(dut.clk_i)
    dut.we_i.value = 0


async def read(dut, addr):
    dut.addr_i.value = addr
    await settle()
    return int(dut.rdata_o.value)


@cocotb.test()
async def mtime_counts_microseconds(dut):
    await start(dut)
    for clocks in range(1, 100):
        await FallingEdge(dut.clk_i)
        assert await read(dut, TIME) == clocks // DIV
        assert int(dut.mtime_o.value) == clocks // DIV


@cocotb.test()
async def registers(dut):
    await start(dut)
    assert await read(dut, CMP) == await read(dut, CMPH) == M32
    assert dut.irq_timer_o.value == 0
    await write(dut, CMP, 0x12345678)
    await write(dut, CMPH, 0x9ABCDEF0)
    assert await read(dut, CMP) == 0x12345678
    assert await read(dut, CMPH) == 0x9ABCDEF0

    await write(dut, MSIP, M32)
    assert await read(dut, MSIP) == 1 and dut.irq_software_o.value == 1
    await write(dut, MSIP, 0)
    assert await read(dut, MSIP) == 0 and dut.irq_software_o.value == 0

    await write(dut, 0x4008, M32)  # not a register
    assert await read(dut, 0x4008) == 0
    assert await read(dut, CMP) == 0x12345678


@cocotb.test()
async def carry_and_timer_interrupt(dut):
    await start(dut)
    await write(dut, CMP, 1)
    await write(dut, CMPH, 1)
    await write(dut, TIMEH, 0)
    await write(dut, TIME, M32)
    fired = None
    for _ in range(3 * DIV):
        await FallingEdge(dut.clk_i)
        now = int(dut.mtime_o.value)
        assert now in (M32, 1 << 32, (1 << 32) + 1, (1 << 32) + 2)
        assert int(dut.irq_timer_o.value) == (now >= (1 << 32) + 1)
        fired = fired or dut.irq_timer_o.value == 1
    assert fired
    await write(dut, CMPH, 2)
    assert dut.irq_timer_o.value == 0


@cocotb.test()
async def write_to_one_half_keeps_the_other(dut):
    """Whatever the tick is doing in that cycle."""
    await start(dut)
    for _ in range(DIV):
        await write(dut, TIMEH, 7)
        await write(dut, TIME, 100)
        assert int(dut.mtime_o.value) == (7 << 32) + 100
        await FallingEdge(dut.clk_i)
