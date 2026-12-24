import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, with_timeout
from common import settle
from uart_model import Receiver, send

DATA, STATUS, DIV, CTRL = 0x0, 0x4, 0x8, 0xC
RX_VALID, TX_READY, OVERRUN, FRAME_ERR = 1, 2, 4, 8
BIT = 16


async def start(dut, div=BIT):
    dut.rst_ni.value = 0
    dut.we_i.value = dut.re_i.value = 0
    dut.addr_i.value = dut.wdata_i.value = 0
    dut.rx_i.value = 1
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1
    if div:
        await write(dut, DIV, div)


async def write(dut, addr, data):
    dut.we_i.value = 1
    dut.addr_i.value = addr
    dut.wdata_i.value = data
    await FallingEdge(dut.clk_i)
    dut.we_i.value = 0


async def read(dut, addr):
    dut.re_i.value = 1
    dut.addr_i.value = addr
    await settle()
    data = int(dut.rdata_o.value)
    await FallingEdge(dut.clk_i)
    dut.re_i.value = 0
    return data


async def transmit(dut, data):
    for byte in data:
        while not await read(dut, STATUS) & TX_READY:
            pass
        await write(dut, DATA, byte)


@cocotb.test()
async def reset_state(dut):
    await start(dut, div=None)
    assert await read(dut, DIV) == 434
    assert await read(dut, STATUS) == TX_READY
    assert await read(dut, CTRL) == 0
    assert await read(dut, DATA) == 0
    assert dut.tx_o.value == 1 and dut.irq_o.value == 0


@cocotb.test()
async def transmits(dut):
    rng = random.Random(1)
    await start(dut)
    for div in (8, BIT, 27):
        await write(dut, DIV, div)
        far = Receiver(dut.clk_i, dut.tx_o, div)
        want = [0x00, 0xFF, 0x55, 0xAA, *(rng.randrange(256) for _ in range(30))]
        await transmit(dut, want)
        await write(dut, DATA, 0x99)  # busy: ignored
        for byte in want:
            assert await with_timeout(far.get(), 1, "ms") == byte
        await ClockCycles(dut.clk_i, 20 * div, rising=False)
        assert far.empty()
        far.stop()


@cocotb.test()
async def bit_time_is_exactly_the_divisor(dut):
    await start(dut, div=None)
    await write(dut, DATA, 0x55)
    assert dut.tx_o.value == 0
    level, clocks = 0, 0
    for bit in range(9):
        while int(dut.tx_o.value) == level:
            clocks += 1
            await FallingEdge(dut.clk_i)
        assert clocks == 434, bit
        level, clocks = 1 - level, 0


@cocotb.test()
async def receives_at_baud_rates_3_percent_off(dut):
    rng = random.Random(2)
    await start(dut, div=100)
    for div in (97, 100, 103):
        want = [0x00, 0xFF, *(rng.randrange(256) for _ in range(14))]
        await send(dut.clk_i, dut.rx_i, want, div)  # back to back, fills the FIFO
        await ClockCycles(dut.clk_i, 10, rising=False)
        assert [await read(dut, DATA) for _ in want] == want
        assert await read(dut, STATUS) == TX_READY


@cocotb.test()
async def fifo_streams_and_keeps_order(dut):
    rng = random.Random(3)
    await start(dut, div=8)
    want = [rng.randrange(256) for _ in range(200)]
    task = cocotb.start_soon(send(dut.clk_i, dut.rx_i, want, 8))
    got = []
    while len(got) < len(want):
        await ClockCycles(dut.clk_i, rng.randrange(1, 900), rising=False)
        while await read(dut, STATUS) & RX_VALID:
            got.append(await read(dut, DATA))
    await task
    assert got == want
    assert not await read(dut, STATUS) & OVERRUN


@cocotb.test()
async def overrun_drops_the_newest_byte(dut):
    await start(dut)
    await send(dut.clk_i, dut.rx_i, range(16), BIT)
    await ClockCycles(dut.clk_i, 5, rising=False)
    assert await read(dut, STATUS) == RX_VALID | TX_READY
    await send(dut.clk_i, dut.rx_i, [99], BIT)
    await ClockCycles(dut.clk_i, 5, rising=False)
    assert await read(dut, STATUS) == RX_VALID | TX_READY | OVERRUN
    await write(dut, STATUS, FRAME_ERR)  # the other flag
    assert await read(dut, STATUS) & OVERRUN
    await write(dut, STATUS, OVERRUN)
    assert [await read(dut, DATA) for _ in range(17)] == [*range(16), 0]
    assert await read(dut, STATUS) == TX_READY


@cocotb.test()
async def bad_frames(dut):
    await start(dut)
    # Glitch shorter than half a bit
    dut.rx_i.value = 0
    await ClockCycles(dut.clk_i, BIT // 2 - 3, rising=False)
    dut.rx_i.value = 1
    await ClockCycles(dut.clk_i, 12 * BIT, rising=False)
    assert await read(dut, STATUS) == TX_READY
    # A long break is one framing error, not a stream of zero bytes
    dut.rx_i.value = 0
    await ClockCycles(dut.clk_i, 50 * BIT, rising=False)
    assert await read(dut, STATUS) == TX_READY | FRAME_ERR
    await write(dut, STATUS, FRAME_ERR)
    assert await read(dut, STATUS) == TX_READY
    dut.rx_i.value = 1
    await ClockCycles(dut.clk_i, BIT, rising=False)
    await send(dut.clk_i, dut.rx_i, [0x42], BIT)
    await ClockCycles(dut.clk_i, 5, rising=False)
    assert await read(dut, DATA) == 0x42


@cocotb.test()
async def interrupt_while_data_waits(dut):
    await start(dut)
    await send(dut.clk_i, dut.rx_i, [1, 2], BIT)
    await ClockCycles(dut.clk_i, 5, rising=False)
    assert dut.irq_o.value == 0
    await write(dut, CTRL, 1)
    assert dut.irq_o.value == 1
    await read(dut, DATA)
    assert dut.irq_o.value == 1
    await read(dut, DATA)
    assert dut.irq_o.value == 0
