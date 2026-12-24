import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import CORNERS, M32, settle

M64 = (1 << 64) - 1
WRITE, SET, CLEAR = 1, 2, 3
MSTATUS, MISA, MIE, MTVEC, MSCRATCH, MEPC = 0x300, 0x301, 0x304, 0x305, 0x340, 0x341
MCAUSE, MTVAL, MIP, MCYCLE, MINSTRET = 0x342, 0x343, 0x344, 0xB00, 0xB02
HIGH = 0x80  # address offset of the upper half of a counter

ZERO = {0x310, 0x320, *range(0xF11, 0xF16), *range(0x323, 0x340)}
ZERO |= {*range(0xB03, 0xB20), *range(0xB83, 0xBA0)}
# Bits a write can change
STORED = {
    MSTATUS: 0x88,
    MIE: 0x888,
    MTVEC: 0xFFFFFFFD,
    MSCRATCH: M32,
    MEPC: 0xFFFFFFFC,
    MCAUSE: M32,
    MTVAL: M32,
}
COUNTERS = {base + high for base in (0xB00, 0xB02, 0xC00, 0xC01, 0xC02) for high in (0, HIGH)}
KNOWN = ZERO | STORED.keys() | COUNTERS | {MISA, MIP}

IDLE = dict(
    addr=0, op=0, wdata=0, we=0, commit=0, trap=0, trap_pc=0, trap_cause=0, trap_tval=0,
    mret=0, retire=0, mtime=0, irq_software=0, irq_timer=0, irq_external=0,
)  # fmt: skip


class Model:
    def __init__(self):
        self.regs = dict.fromkeys(STORED, 0)
        self.cycle = self.instret = 0

    def read(self, i):
        addr = i["addr"]
        if addr in self.regs:
            return self.regs[addr] | (0x1800 if addr == MSTATUS else 0)
        if addr == MISA:
            return 1 << 30 | 1 << 8 | 1 << 12
        if addr == MIP:
            return i["irq_software"] << 3 | i["irq_timer"] << 7 | i["irq_external"] << 11
        if addr in COUNTERS:
            value = [self.cycle, i["mtime"], self.instret][addr & 3]
            return value >> 32 if addr & HIGH else value & M32
        return 0

    def outputs(self, i):
        illegal = i["addr"] not in KNOWN or (i["we"] and i["addr"] >= 0xC00)
        mtvec, cause = self.regs[MTVEC], i["trap_cause"]
        vector = mtvec & ~3
        if mtvec & 1 and cause >> 31:
            vector += 4 * (cause & 0x7FFFFFFF)
        ready = self.read({**i, "addr": MIP}) & self.regs[MIE]
        out = {
            "rdata": self.read(i),
            "illegal": illegal,
            "trap_vector": vector & M32,
            "mepc": self.regs[MEPC],
            "wfi_wake": ready != 0,
            "irq_pending": ready != 0 and self.regs[MSTATUS] >> 3 & 1,
        }
        if ready:
            code = next(c for c in (11, 3, 7) if ready >> c & 1)
            out["irq_cause"] = 1 << 31 | code
        return out

    def clock(self, i):
        regs, addr = self.regs, i["addr"]
        old = self.read(i)
        new = {SET: old | i["wdata"], CLEAR: old & ~i["wdata"]}.get(i["op"], i["wdata"])
        write = i["commit"] and i["we"] and not i["trap"]
        cycle, instret = self.cycle + 1, self.instret + i["retire"]

        if i["trap"]:
            regs[MSTATUS] = (regs[MSTATUS] >> 3 & 1) << 7
            regs[MEPC] = i["trap_pc"] & ~3
            regs[MCAUSE] = i["trap_cause"]
            regs[MTVAL] = i["trap_tval"]
        elif i["mret"]:
            regs[MSTATUS] = 0x80 | (regs[MSTATUS] >> 7 & 1) << 3
        elif write and addr in STORED:
            regs[addr] = new & STORED[addr]

        def merge(counter):
            return new << 32 | counter & M32 if addr & HIGH else counter >> 32 << 32 | new

        if write and addr & ~HIGH == MCYCLE:
            cycle = merge(self.cycle)
        if write and addr & ~HIGH == MINSTRET:
            instret = merge(self.instret)
        self.cycle, self.instret = cycle & M64, instret & M64


class Bench:
    def __init__(self, dut):
        self.dut = dut
        self.model = Model()

    async def reset(self):
        self.dut.rst_ni.value = 0
        self.apply(IDLE)
        cocotb.start_soon(Clock(self.dut.clk_i, 20, unit="ns").start())
        await FallingEdge(self.dut.clk_i)
        self.dut.rst_ni.value = 1

    def apply(self, inputs):
        for name, value in inputs.items():
            getattr(self.dut, f"{name}_i").value = value

    async def step(self, **changes):
        """One clock cycle: check every output, then advance. Returns rdata."""
        inputs = {**IDLE, **changes}
        self.apply(inputs)
        await settle()
        for name, want in self.model.outputs(inputs).items():
            got = int(getattr(self.dut, f"{name}_o").value)
            assert got == int(want), f"{name}: got {got:#x}, want {int(want):#x}, inputs {inputs}"
        rdata = int(self.dut.rdata_o.value)
        await FallingEdge(self.dut.clk_i)
        self.model.clock(inputs)
        return rdata

    async def access(self, addr, op=SET, wdata=0, we=1, **more):
        """A CSR instruction, which also retires."""
        return await self.step(addr=addr, op=op, wdata=wdata, we=we, commit=1, retire=1, **more)

    async def read(self, addr, **more):
        return await self.access(addr, we=0, **more)


@cocotb.test()
async def every_address(dut):
    b = Bench(dut)
    await b.reset()
    for addr in range(4096):
        await b.step(addr=addr)
        await b.step(addr=addr, we=1, op=WRITE)
    for addr in sorted(KNOWN):
        for op, data in ((WRITE, M32), (CLEAR, 0x5555AAAA), (SET, 0x0F0F0F0F), (WRITE, 0)):
            await b.access(addr, op, data)
            await b.read(addr)


@cocotb.test()
async def reset_and_fixed_values(dut):
    b = Bench(dut)
    await b.reset()
    assert await b.read(MCYCLE) == 0
    assert await b.read(MSTATUS) == 0x1800
    assert await b.read(MISA) == 0x40001100
    await b.access(MSTATUS, WRITE, M32)
    assert await b.read(MSTATUS) == 0x1888
    dut.rst_ni.value = 0  # asynchronous
    dut.addr_i.value = MSTATUS
    await settle()
    assert int(dut.rdata_o.value) == 0x1800


@cocotb.test()
async def minstret_counts_like_spike(dut):
    b = Bench(dut)
    await b.reset()
    for _ in range(5):
        await b.step(retire=1)
    assert await b.read(MINSTRET) == 5  # does not count itself
    assert await b.read(MINSTRET) == 6
    await b.access(MINSTRET, WRITE, 100)
    assert await b.read(MINSTRET) == 100  # the write replaced its own increment
    await b.access(MINSTRET + HIGH, WRITE, 7)
    assert await b.read(MINSTRET) == 101  # so does a write to the upper half
    assert await b.read(0xC82) == 7
    await b.step()
    assert await b.read(0xC02) == 103


@cocotb.test()
async def counters_carry_and_wrap(dut):
    b = Bench(dut)
    await b.reset()
    for base in (MCYCLE, MINSTRET):
        for high in (0, M32):
            await b.access(base + HIGH, WRITE, high)
            await b.access(base, WRITE, M32)
            assert await b.read(base) == M32
            assert await b.read(base + HIGH) == (high + 1) & M32


@cocotb.test()
async def trap_entry_and_return(dut):
    b = Bench(dut)
    await b.reset()
    await b.access(MTVEC, WRITE, 0x1003)  # reserved mode bit 1 is dropped
    assert await b.read(MTVEC) == 0x1001
    await b.access(MSTATUS, WRITE, 0x8)
    # The trap wins over a write in the same cycle.
    await b.access(
        MSCRATCH, WRITE, 5, trap=1, trap_pc=0x204, trap_cause=0x80000007, trap_tval=0x33
    )
    for addr, want in ((MSCRATCH, 0), (MSTATUS, 0x1880), (MEPC, 0x204), (MCAUSE, 0x80000007)):
        assert await b.read(addr) == want
    assert await b.read(MTVAL) == 0x33
    await b.step(mret=1)
    assert await b.read(MSTATUS) == 0x1888

    for cause, want in ((0x8000000B, 0x102C), (0x80000003, 0x100C), (11, 0x1000)):
        dut.trap_cause_i.value = cause
        await settle()
        assert int(dut.trap_vector_o.value) == want


@cocotb.test()
async def every_interrupt_combination(dut):
    b = Bench(dut)
    await b.reset()
    for mie in (0, 8):
        await b.access(MSTATUS, WRITE, mie)
        for enabled in range(8):
            mask = (enabled & 1) << 3 | (enabled >> 1 & 1) << 7 | (enabled >> 2) << 11
            await b.access(MIE, WRITE, mask)
            for lines in range(8):
                await b.step(
                    irq_software=lines & 1, irq_timer=lines >> 1 & 1, irq_external=lines >> 2
                )


@cocotb.test()
async def random_traffic_matches_model(dut):
    rng = random.Random(13)
    b = Bench(dut)
    await b.reset()
    known = sorted(KNOWN)
    busy = [*STORED, MCYCLE, MCYCLE + HIGH, MINSTRET, MINSTRET + HIGH]

    def word():
        return rng.choice([rng.getrandbits(32), rng.choice(CORNERS), 1 << rng.randrange(32)])

    for _ in range(20000):
        trap, mret = rng.random() < 0.1, rng.random() < 0.1
        irq_cause = 1 << 31 | rng.choice([3, 7, 11])
        await b.step(
            addr=rng.choice([rng.choice(busy), rng.choice(known), rng.randrange(4096)]),
            op=rng.choice([WRITE, SET, CLEAR]),
            wdata=word(),
            we=rng.randrange(2),
            commit=not mret and rng.random() < 0.7,
            trap=trap,
            trap_pc=word(),
            trap_cause=rng.choice([irq_cause, rng.randrange(16)]),
            trap_tval=word(),
            mret=mret,
            retire=rng.randrange(2),
            mtime=rng.getrandbits(64),
            irq_software=rng.randrange(2),
            irq_timer=rng.randrange(2),
            irq_external=rng.randrange(2),
        )
