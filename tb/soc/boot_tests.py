"""Boots the SoC from ROM with random RAM contents and loads a program over the
serial pins, as a host would."""

import os
import random
import struct

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, with_timeout
from uart_load import SYNC, frame, frames
from uart_model import Receiver, send

BIT = 16
HELLO = os.environ["HELLO"]
TEXT = b"hello world -2 00abc 1.500\r\n"


async def power_up(dut, seed):
    rng = random.Random(seed)
    for ram in (dut.u_mem.u_imem, dut.u_mem.u_dmem):
        for word in ram.mem:
            word.value = rng.getrandbits(32)
    dut.uart_rx_i.value = 1
    dut.gpio_i.value = 0
    dut.rst_ni.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    host = Receiver(dut.clk_i, dut.uart_tx_o, BIT)
    await ClockCycles(dut.clk_i, 3, rising=False)
    dut.rst_ni.value = 1
    await expect(host, b"R")
    return host


async def expect(host, want, timeout_ms=1):
    got = b""
    while len(got) < len(want):
        got += bytes([await with_timeout(host.get(), timeout_ms, "ms")])
    assert got == want


async def load(dut, host, data, reply=b"K", timeout_ms=1):
    await send(dut.clk_i, dut.uart_rx_i, data, BIT)
    await expect(host, reply, timeout_ms)


async def run_hello(dut, host):
    for data in frames(HELLO):
        await load(dut, host, data)
    await expect(host, TEXT, timeout_ms=50)
    await ClockCycles(dut.clk_i, 100 * BIT)  # nothing more once it has ended
    assert host.empty()


def ram_bytes(ram, offset, count):
    words = [int(ram.mem[i].value) for i in range(offset // 4, (offset + count + 3) // 4)]
    return struct.pack(f"<{len(words)}I", *words)[offset % 4 :][:count]


@cocotb.test()
async def hello_world(dut):
    host = await power_up(dut, seed=1)
    await run_hello(dut, host)


@cocotb.test()
async def any_address_and_length(dut):
    rng = random.Random(2)
    host = await power_up(dut, seed=2)
    imem, dmem = dut.u_mem.u_imem, dut.u_mem.u_dmem
    for base, ram, offset, count in [
        (0x0000_0000, imem, 0x0001, 1),
        (0x0000_0000, imem, 0x1003, 6),
        (0x1000_0000, dmem, 0x0102, 300),
        (0x0000_0000, imem, 0xFFFF, 1),
        (0x1000_0000, dmem, 0xFFF0, 16),  # up to the last byte
    ]:
        lo, hi = max(offset - 4, 0), min(offset + count + 4, 0x10000)
        before = ram_bytes(ram, lo, hi - lo)
        data = rng.randbytes(count)
        await load(dut, host, frame(base + offset, data))
        want = before[: offset - lo] + data + before[offset - lo + count :]
        assert ram_bytes(ram, lo, hi - lo) == want, f"{base + offset:#x}"


@cocotb.test()
async def recovers_from_bad_frames(dut):
    host = await power_up(dut, seed=3)
    good = frame(0x1000_0000, b"abcdefgh")
    flipped = bytearray(good)
    flipped[12] ^= 0x10

    await send(dut.clk_i, dut.uart_rx_i, b"\x00noise\xff", BIT)
    await load(dut, host, good)
    for bad in [
        bytes(flipped),
        good[:-6],  # stops in the middle
        frame(0x0001_0000, b"boot ROM"),
        frame(0x2000_0000, b"UART"),
        frame(0x0000_FFFE, b"past the end"),
        frame(0x1000_FFFF, bytes([SYNC]) * 40),  # nothing inside may pass for a frame
        bytes([SYNC]) + struct.pack("<II", 0x1000_0000, 0xFFFF_FFFF) + b"xyz",
    ]:
        await load(dut, host, bad, reply=b"E", timeout_ms=60)
    await load(dut, host, good)
