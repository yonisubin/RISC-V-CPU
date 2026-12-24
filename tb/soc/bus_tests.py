"""Wiring, address decode and arbitration, driven from the core's side."""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, with_timeout
from common import settle
from test_boot_rom import WORDS as ROM
from uart_model import Receiver, send

BIT = 16
IRAM, ROM_BASE, DRAM = 0x0000_0000, 0x0001_0000, 0x1000_0000
CLINT, UART, GPIO = 0x0200_0000, 0x2000_0000, 0x2000_1000


async def start(dut):
    core = dut.u_core
    for s in (core.ireq_q, core.iaddr_q, core.dreq_q, core.mreq_q, core.we_q, core.be_q, core.addr_q, core.wdata_q):
        s.value = 0
    dut.uart_rx_i.value = 1
    dut.gpio_i.value = 0
    dut.rst_ni.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    dut.rst_ni.value = 1
    await ClockCycles(dut.clk_i, 3, rising=False)
    return core


async def mmio(dut, addr, data=None):
    """Write `data`, or read if there is none."""
    core = dut.u_core
    core.mreq_q.value = 1
    core.we_q.value = data is not None
    core.be_q.value = 0xF
    core.addr_q.value = addr
    core.wdata_q.value = data or 0
    await settle()
    assert core.dmem_mmio_i.value == 1 and core.dmem_err_i.value == 0
    assert core.mmio_ready_i.value == 1
    value = int(core.mmio_rdata_i.value)
    await FallingEdge(dut.clk_i)
    core.mreq_q.value = 0
    return value


@cocotb.test()
async def memories_match_model(dut):
    """Random traffic on both ports, often to the same memory."""
    rng = random.Random(7)
    core = await start(dut)
    ram = {IRAM: [None] * 64, DRAM: [None] * 64}

    def load(addr):
        if ROM_BASE <= addr < ROM_BASE + 0x1000:
            return ROM.get((addr - ROM_BASE) >> 2, 0)
        base = addr & 0xF000_0000
        return ram[base][(addr - base) >> 2]

    for base in ram:  # contents are unknown at first
        for i in range(64):
            core.dreq_q.value, core.we_q.value, core.be_q.value = 1, 1, 0xF
            core.addr_q.value = base + 4 * i
            core.wdata_q.value = ram[base][i] = rng.getrandbits(32)
            await FallingEdge(dut.clk_i)

    blocked = 0
    for _ in range(20000):
        iaddr = rng.choice([IRAM + 4 * rng.randrange(64), ROM_BASE + 4 * rng.randrange(1024)])
        daddr = rng.choice([IRAM, DRAM]) + 4 * rng.randrange(64)
        ireq, dreq, we, be, wdata = rng.random() < 0.8, rng.random() < 0.6, rng.random() < 0.5, rng.randrange(16), 0
        if rng.random() < 0.3:
            daddr, we = ROM_BASE + 4 * rng.randrange(1024), False
        wdata = rng.getrandbits(32)
        core.ireq_q.value, core.iaddr_q.value = ireq, iaddr
        core.dreq_q.value, core.we_q.value, core.be_q.value = dreq, we, be
        core.addr_q.value, core.wdata_q.value = daddr, wdata
        await settle()
        assert core.dmem_err_i.value == 0 and core.dmem_mmio_i.value == 0
        gnt = core.imem_gnt_i.value == 1
        assert gnt == (not (dreq and daddr < DRAM))
        blocked += ireq and not gnt
        fetched = load(iaddr)
        await FallingEdge(dut.clk_i)
        if ireq and gnt:
            assert core.imem_err_i.value == 0
            assert int(core.imem_rdata_i.value) == fetched
        if dreq and we:
            base = daddr & 0xF000_0000
            mask = sum(0xFF << 8 * i for i in range(4) if be >> i & 1)
            word = (daddr - base) >> 2
            ram[base][word] = ram[base][word] & ~mask | wdata & mask
        elif dreq:
            assert int(core.dmem_rdata_i.value) == load(daddr)
    assert blocked > 1000


@cocotb.test()
async def faults_at_region_edges(dut):
    core = await start(dut)
    ok, bad, mmio_ok = "ok", "bad", "mmio"
    regions = {
        # address: load, store, fetch
        0x0000_0000: (ok, ok, ok),
        0x0000_FFFC: (ok, ok, ok),
        0x0001_0000: (ok, bad, ok),
        0x0001_0FFC: (ok, bad, ok),
        0x0001_1000: (bad, bad, bad),
        0x0002_0000: (bad, bad, bad),
        0x01FF_FFFC: (bad, bad, bad),
        0x0200_0000: (mmio_ok, mmio_ok, bad),
        0x0200_FFFC: (mmio_ok, mmio_ok, bad),
        0x0201_0000: (bad, bad, bad),
        0x0FFF_FFFC: (bad, bad, bad),
        0x1000_0000: (ok, ok, bad),
        0x1000_FFFC: (ok, ok, bad),
        0x1001_0000: (bad, bad, bad),
        0x1FFF_FFFC: (bad, bad, bad),
        0x2000_0000: (mmio_ok, mmio_ok, bad),
        0x2000_1FFC: (mmio_ok, mmio_ok, bad),
        0x2000_2000: (bad, bad, bad),
        0x8000_0000: (bad, bad, bad),
        0xFFFF_FFFC: (bad, bad, bad),
    }
    for addr, (load, store, fetch) in regions.items():
        for we, want in ((0, load), (1, store)):
            core.we_q.value = we
            core.addr_q.value = addr
            await settle()
            assert core.dmem_err_i.value == (want == bad), f"{addr:#x} we={we}"
            assert core.dmem_mmio_i.value == (want == mmio_ok), f"{addr:#x} we={we}"
        core.ireq_q.value, core.iaddr_q.value = 1, addr
        await FallingEdge(dut.clk_i)
        assert core.imem_err_i.value == (fetch == bad), f"{addr:#x} fetch"


@cocotb.test()
async def peripherals_are_wired_up(dut):
    core = await start(dut)
    # GPIO
    await mmio(dut, GPIO + 4, 0xFFFFA5C3)
    await mmio(dut, GPIO + 8, 0x0FF0)
    assert dut.gpio_o.value == 0xA5C3 and dut.gpio_oe_o.value == 0x0FF0
    assert await mmio(dut, GPIO + 4) == 0xA5C3
    dut.gpio_i.value = 0x1234
    await ClockCycles(dut.clk_i, 2, rising=False)
    assert await mmio(dut, GPIO) == 0x1234

    # CLINT
    assert core.irq_timer_i.value == 0
    await mmio(dut, CLINT + 0xBFFC, 5)
    assert await mmio(dut, CLINT + 0xBFFC) == int(core.mtime_i.value) >> 32 == 5
    await mmio(dut, CLINT + 0x4004, 5)
    await mmio(dut, CLINT + 0x4000, 0)
    assert core.irq_timer_i.value == 1 and core.irq_software_i.value == 0
    await mmio(dut, CLINT + 0x4004, 6)
    assert core.irq_timer_i.value == 0
    await mmio(dut, CLINT, 1)
    assert core.irq_software_i.value == 1
    before = int(core.mtime_i.value)
    await ClockCycles(dut.clk_i, 160, rising=False)
    assert int(core.mtime_i.value) == before + 10

    # UART
    assert await mmio(dut, UART + 8) == BIT
    far = Receiver(dut.clk_i, dut.uart_tx_o, BIT)
    await mmio(dut, UART, 0x5A)
    assert await with_timeout(far.get(), 100, "us") == 0x5A
    await mmio(dut, UART + 0xC, 1)
    assert core.irq_external_i.value == 0
    await send(dut.clk_i, dut.uart_rx_i, [0x11, 0x22], BIT)
    await ClockCycles(dut.clk_i, 5, rising=False)
    assert core.irq_external_i.value == 1

    # Only an MMIO read of the data register takes a byte.
    await mmio(dut, UART, 0)
    await mmio(dut, GPIO)
    core.addr_q.value, core.we_q.value = UART, 0
    await ClockCycles(dut.clk_i, 3, rising=False)
    assert [await mmio(dut, UART) for _ in range(3)] == [0x11, 0x22, 0]
    assert core.irq_external_i.value == 0
