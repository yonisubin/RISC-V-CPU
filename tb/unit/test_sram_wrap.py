import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge


async def access(dut, addr, we=0, be=0, wdata=0, req=1):
    dut.req_i.value = req
    dut.we_i.value = we
    dut.be_i.value = be
    dut.addr_i.value = addr
    dut.wdata_i.value = wdata
    await FallingEdge(dut.clk_i)
    return int(dut.rdata_o.value)


@cocotb.test()
async def random_accesses_match_model(dut):
    rng = random.Random(1)
    words = 1 << len(dut.addr_i)
    dut.req_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)

    model = [rng.getrandbits(32) for _ in range(words)]
    for a, v in enumerate(model):
        await access(dut, a, we=1, be=0xF, wdata=v)
    last = await access(dut, 0)
    assert last == model[0]

    for _ in range(5000):
        a, d, be = rng.randrange(words), rng.getrandbits(32), rng.randrange(16)
        op = rng.choice(["read", "write", "idle"])
        got = await access(dut, a, we=op != "read", be=be, wdata=d, req=op != "idle")
        if op == "read":
            last = model[a]
        elif op == "write":
            mask = sum(0xFF << (8 * i) for i in range(4) if be >> i & 1)
            model[a] = (model[a] & ~mask) | (d & mask)
        assert got == last, op  # read data must hold through writes and idles

    for a, v in enumerate(model):
        assert await access(dut, a) == v
