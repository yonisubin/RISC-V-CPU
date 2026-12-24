import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import settle

IN, OUT, OE = 0x0, 0x4, 0x8


async def read(dut, addr):
    dut.addr_i.value = addr
    await settle()
    return int(dut.rdata_o.value)


@cocotb.test()
async def registers_and_pins(dut):
    rng = random.Random(4)
    dut.rst_ni.value = 0
    dut.we_i.value = dut.addr_i.value = dut.wdata_i.value = dut.gpio_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1
    assert dut.gpio_oe_o.value == 0

    model = {OUT: 0, OE: 0}
    pins = [0, 0]  # not yet visible, visible
    for _ in range(2000):
        addr, data, we = rng.choice([IN, OUT, OE, 0xC]), rng.getrandbits(32), rng.random() < 0.5
        pin = rng.getrandbits(16)
        dut.we_i.value = we
        dut.addr_i.value = addr
        dut.wdata_i.value = data
        dut.gpio_i.value = pin
        await FallingEdge(dut.clk_i)
        dut.we_i.value = 0
        pins = [pin, pins[0]]
        if we and addr in model:
            model[addr] = data & 0xFFFF
        assert await read(dut, IN) == pins[1]
        assert await read(dut, OUT) == int(dut.gpio_o.value) == model[OUT]
        assert await read(dut, OE) == int(dut.gpio_oe_o.value) == model[OE]
        assert await read(dut, 0xC) == 0
