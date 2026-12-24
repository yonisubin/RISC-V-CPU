#!/usr/bin/env python3
"""Generates random RV32I programs that stress a pipeline.

Programs always terminate and never trap, but are otherwise nasty: few
registers, so nearly every instruction depends on a recent one; loads feeding
branches, addresses and jumps; branches that go either way; junk after jumps
that must never take effect; accesses to both RAMs; self-modifying code.

Reserved registers: x24 backward-branch budget, x25 inner loop count, x26 data
RAM pointer, x27 instruction RAM data pointer, x28 outer loop count.
"""

import random
import sys

POOL = [0, 1, 2, 3, 4, 5, 6, 7, 8]
R_OPS = "add sub sll slt sltu xor srl sra or and".split()
I_OPS = "addi slti sltiu xori ori andi".split()
SHIFTS = "slli srli srai".split()
BRANCHES = "beq bne blt bge bltu bgeu".split()
LOADS = {"lb": 1, "lbu": 1, "lh": 2, "lhu": 2, "lw": 4}
STORES = {"sb": 1, "sh": 2, "sw": 4}
CORNERS = [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFE, 0xFFFFFFFF, 0x800, 0xFFF]
DATA_BYTES = 2048


class Generator:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.lines: list[str] = []
        self.labels = 0
        self.recent = [1]
        self.funcs: list[str] = []

    def emit(self, text):
        self.lines.append(f"    {text}")

    def label(self):
        self.labels += 1
        return f"L{self.labels}"

    def place(self, label):
        self.lines.append(f"{label}:")

    # Destination registers are remembered so sources can hit them soon after.
    def rd(self):
        r = self.rng.choice(POOL)
        self.recent = [r, *self.recent[:2]]
        return f"x{r}"

    def rs(self):
        r = self.rng.choice(self.recent if self.rng.random() < 0.6 else POOL)
        return f"x{r}"

    def imm12(self):
        return self.rng.choice([self.rng.randint(-2048, 2047), 0, 1, -1, 2047, -2048])

    def alu(self):
        a, b = self.rs(), self.rs()
        kind = self.rng.randrange(10)
        if kind < 5:
            self.emit(f"{self.rng.choice(R_OPS)} {self.rd()}, {a}, {b}")
        elif kind < 8:
            self.emit(f"{self.rng.choice(I_OPS)} {self.rd()}, {a}, {self.imm12()}")
        elif kind == 8:
            self.emit(f"{self.rng.choice(SHIFTS)} {self.rd()}, {a}, {self.rng.randrange(32)}")
        else:
            self.emit(f"{self.rng.choice(['lui', 'auipc'])} {self.rd()}, {self.rng.getrandbits(20)}")

    def base(self):
        return self.rng.choice(["x26", "x26", "x27"])

    def mem(self):
        op, size = self.rng.choice([*LOADS.items(), *STORES.items(), *STORES.items()])
        value = self.rs()
        if self.rng.random() < 0.5:  # few addresses, so stores and loads collide
            span = self.rng.choice([16, DATA_BYTES])
            addr = f"{self.rng.randrange(0, span, size) - DATA_BYTES // 2}({self.base()})"
        else:  # address computed from a random value just before use
            base, src, t = self.base(), self.rs(), self.rng.choice(["x9", "x10"])
            self.emit(f"andi {t}, {src}, {DATA_BYTES // 2 - 1 & ~(size - 1)}")
            self.emit(f"add {t}, {t}, {base}")
            for _ in range(self.rng.randrange(3)):
                self.alu()
            value, addr = self.rs(), f"0({t})"
        self.emit(f"{op} {self.rd() if op in LOADS else value}, {addr}")

    def junk(self):
        """Instructions on a path that is never taken."""
        for _ in range(self.rng.randrange(4)):
            self.emit(
                self.rng.choice(
                    [
                        f".word {self.rng.getrandbits(32):#x}",
                        ".word 0",
                        "ecall",
                        f"sw x{self.rng.choice(POOL)}, 0(x26)",
                        f"sw x{self.rng.choice(POOL)}, 0(x27)",
                        "lw x1, 1(x0)",
                        "jal x0, _start",
                        "fence.i",
                    ]
                )
            )

    def simple(self, n):
        for _ in range(n):
            self.rng.choices([self.alu, self.mem], [3, 2])[0]()

    def branch(self, target):
        """A conditional branch, sometimes on a value loaded just before it."""
        if self.rng.random() < 0.3:
            offset = self.rng.randrange(0, 64, 4)
            self.emit(f"{self.rng.choice(['lw', 'lb', 'lhu'])} {self.rd()}, {offset}({self.base()})")
        self.emit(f"{self.rng.choice(BRANCHES)} {self.rs()}, {self.rs()}, {target}")

    def forward_branch(self):
        skip = self.label()
        self.branch(skip)
        self.simple(self.rng.randrange(5))
        self.place(skip)

    def backward_branch(self):
        """Taken or not depending on data, with a budget so it terminates."""
        top, out = self.label(), self.label()
        self.place(top)
        self.simple(self.rng.randint(1, 4))
        self.emit("addi x24, x24, -1")
        self.emit(f"bltz x24, {out}")
        self.branch(top)
        self.place(out)

    def loop(self):
        top = self.label()
        self.emit(f"li x25, {self.rng.randint(1, 5)}")
        self.place(top)
        for _ in range(self.rng.randint(1, 3)):
            self.rng.choice([lambda: self.simple(2), self.forward_branch])()
        self.emit("addi x25, x25, -1")
        self.emit(f"bnez x25, {top}")

    def jump(self):
        over, kind = self.label(), self.rng.randrange(4)
        link = self.rng.choice(["x0", self.rd()])
        if kind == 0:
            self.emit(f"jal {link}, {over}")
        elif kind == 1:  # jalr target forwarded from the previous instruction
            offset = self.rng.randrange(-64, 64)
            self.emit(f"la x9, {over}{-offset:+d}")
            self.emit(f"jalr {link}, {offset}(x9)")
        elif kind == 2:  # jalr target straight from a load, bit 0 set
            self.emit(f"la x9, {over}+1")
            self.emit("sw x9, 0(x26)")
            self.emit("lw x10, 0(x26)")
            self.emit(f"jalr {link}, 0(x10)")
        else:
            self.emit(f"jal x11, {self.rng.choice(self.funcs)}")
            return
        self.junk()
        self.place(over)

    def self_modify(self):
        """Writes `addi rd, rs, <random>` over a later instruction."""
        slot, rd = self.label(), self.rng.choice(POOL)
        code = self.rng.choice(POOL) << 15 | rd << 7 | 0x13
        self.emit(f"srli x9, {self.rs()}, 20")
        self.emit("slli x9, x9, 20")
        self.emit(f"li x10, {code:#x}")
        self.emit("or x9, x9, x10")
        self.emit(f"la x10, {slot}")
        self.emit("sw x9, 0(x10)")
        self.emit("fence.i")
        self.simple(self.rng.randrange(3))
        self.place(slot)
        self.emit("nop")

    def program(self, blocks: int, iterations: int) -> str:
        self.funcs = [f"func{i}" for i in range(4)]
        self.lines.append(".option norelax\n.section .text.init\n.globl _start, tohost\n_start:")
        for r in range(1, 32):
            value = self.rng.choice([self.rng.getrandbits(32), self.rng.choice(CORNERS)])
            self.emit(f"li x{r}, {value:#x}")
        self.emit(f"la x26, dmem_data+{DATA_BYTES // 2}")
        self.emit(f"la x27, imem_data+{DATA_BYTES // 2}")
        self.emit(f"li x28, {iterations}")
        self.place("outer")
        self.emit("li x24, 60")
        actions = [
            (lambda: self.simple(4), 6),
            (self.forward_branch, 4),
            (self.backward_branch, 2),
            (self.loop, 1),
            (self.jump, 3),
            (self.self_modify, 0.4),
            (lambda: self.emit(self.rng.choice(["fence", "fence.i"])), 0.2),
        ]
        for _ in range(blocks):
            self.rng.choices([a for a, _ in actions], [w for _, w in actions])[0]()
        self.emit("addi x28, x28, -1")
        self.emit("beqz x28, finish")
        self.emit("la x9, outer")
        self.emit("jr x9")
        self.place("finish")
        self.emit("li x9, 1")
        self.emit("la x10, tohost")
        self.emit("sw x9, 0(x10)")
        self.emit("j .")
        for f in self.funcs:
            self.place(f)
            self.simple(self.rng.randint(1, 6))
            self.emit("jr x11")
            self.junk()
        for name, section in (("imem_data", ".text"), ("dmem_data", ".data")):
            self.lines.append(f"    {section}\n    .balign 4\n{name}:")
            for _ in range(DATA_BYTES // 4):
                self.emit(f".word {self.rng.getrandbits(32):#x}")
        self.lines.append("tohost: .word 0")
        return "\n".join(self.lines) + "\n"


if __name__ == "__main__":
    print(Generator(int(sys.argv[1])).program(blocks=400, iterations=20), end="")
