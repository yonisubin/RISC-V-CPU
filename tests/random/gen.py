#!/usr/bin/env python3
"""Generates random RV32 programs aimed at the pipeline's hazards.

    gen.py --seed 7 [--length 4000] [--m] [--csr] [--data imem] > prog.S

Every program ends by writing 1 to `tohost`, so it runs unchanged on the
simulator and on Spike. Loops have a fixed trip count and every other branch
goes forward, so it always gets there. Each program starts by loading all
registers, because Spike's boot ROM leaves some of them non-zero.

Without --m and --csr only RV32I and FENCE.I are used. --csr sticks to CSRs
whose value cannot depend on timing: Spike does not model the pipeline, so
mcycle, time and mip would never match.
"""

import argparse
import random

ALU_R = "add sub sll slt sltu xor srl sra or and".split()
ALU_I = "addi slti sltiu xori ori andi".split()
SHIFT_I = "slli srli srai".split()
MUL = "mul mulh mulhsu mulhu".split()
DIV = "div divu rem remu".split()
LOADS = {"lb": 1, "lbu": 1, "lh": 2, "lhu": 2, "lw": 4}
STORES = {"sb": 1, "sh": 2, "sw": 4}
BRANCHES = "beq bne blt bge bltu bgeu".split()
CORNERS = [0, 1, 2, 31, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFE, 0xFFFFFFFF]

# Reserved registers: never a random destination.
DBASE, IBASE, COUNT, PTR = "x28", "x29", "x30", "x31"
FREE = 28  # x0..x27 are general


class Generator:
    def __init__(self, seed, length, m, csr, data):
        self.r = random.Random(seed)
        self.length, self.m, self.csr, self.data = length, m, csr, data
        self.out, self.count, self.label = [], 0, 0
        self.recent = []  # latest destinations, newest first
        self.in_loop = False

    # --- helpers
    def emit(self, op, *args):
        self.out.append(f"    {op} " + ", ".join(str(a) for a in args))
        self.count += 1

    def new_label(self):
        self.label += 1
        return f"L{self.label}"

    def place(self, label):
        self.out.append(f"{label}:")

    def src(self):
        """Usually one of the last three results, to exercise forwarding."""
        if self.recent and self.r.random() < 0.7:
            return self.r.choice(self.recent[:3])
        return f"x{self.r.randrange(FREE)}"

    def dst(self):
        p = self.r.random()
        if p < 0.06:
            d = "x0"
        elif self.recent and p < 0.2:
            d = self.r.choice(self.recent[:3])  # two writers in flight
        else:
            d = f"x{self.r.randrange(FREE)}"
        self.recent = [d] + self.recent[:5]
        return d

    def imm(self):
        return self.r.choice([self.r.randrange(-2048, 2048), self.r.randrange(-4, 5), -2048, 2047])

    def address(self, size, base=None):
        """An aligned slot in one of the two buffers. Few slots, so that loads
        often hit recent stores."""
        base = base or (IBASE if self.r.random() < 0.25 else DBASE)
        span = 32 if self.r.random() < 0.6 else 2048
        return f"{self.r.randrange(-span, span) // size * size}({base})"

    # --- single instructions
    def alu(self):
        p = self.r.random()
        if p < 0.55:
            a, b = self.src(), self.src()
            self.emit(self.r.choice(ALU_R), self.dst(), a, b)
        elif p < 0.8:
            a = self.src()
            self.emit(self.r.choice(ALU_I), self.dst(), a, self.imm())
        elif p < 0.92:
            a = self.src()
            self.emit(self.r.choice(SHIFT_I), self.dst(), a, self.r.randrange(32))
        else:
            self.emit(self.r.choice(["lui", "auipc"]), self.dst(), self.r.getrandbits(20))

    def load(self):
        op = self.r.choice(list(LOADS))
        self.emit(op, self.dst(), self.address(LOADS[op]))

    def store(self):
        op = self.r.choice(list(STORES))
        self.emit(op, self.src(), self.address(STORES[op]))

    def muldiv(self):
        a, b = self.src(), self.src()
        self.emit(self.r.choice(MUL + DIV), self.dst(), a, b)

    def simple(self):
        kinds = [self.alu] * 6 + [self.load] * 2 + [self.store] * 2
        self.r.choice(kinds + [self.muldiv] * (2 if self.m else 0))()

    # --- hazard sequences
    def dependent_pair(self):
        """A result used 1, 2 or 3 instructions later, by rs1, rs2 or both."""
        self.r.choice([self.alu, self.load] + ([self.muldiv] if self.m else []))()
        d = self.recent[0]
        for _ in range(self.r.randrange(3)):
            self.alu()
        a, b = self.r.choice([(d, self.src()), (self.src(), d), (d, d)])
        self.r.choice(
            [
                lambda: self.emit(self.r.choice(ALU_R), self.dst(), a, b),
                lambda: self.emit("sw", d, self.address(4)),
                lambda: self.branch(a, b),
            ]
        )()

    def pointer_chase(self):
        """The base register itself arrives by forwarding or from a load."""
        base = self.r.choice([DBASE, IBASE])
        if self.r.random() < 0.5:
            self.emit("addi", PTR, base, self.r.randrange(-64, 64) * 4)
        else:
            slot = self.r.randrange(-8, 8) * 4
            self.emit("sw", base, f"{slot}({DBASE})")
            for _ in range(self.r.randrange(2)):
                self.alu()
            self.emit("lw", PTR, f"{slot}({DBASE})")
        for _ in range(self.r.randrange(2)):
            self.alu()
        if self.r.random() < 0.5:
            self.emit("lw", self.dst(), f"{self.r.randrange(-8, 8) * 4}({PTR})")
        else:
            self.emit("sw", self.src(), f"{self.r.randrange(-8, 8) * 4}({PTR})")

    def store_load(self):
        """A load straight after a store that overlaps it."""
        base = self.r.choice([DBASE, IBASE])
        word = self.r.randrange(-8, 8) * 4
        st, ld = self.r.choice(list(STORES)), self.r.choice(list(LOADS))
        self.emit(st, self.src(), f"{word + self.r.randrange(0, 4, STORES[st])}({base})")
        for _ in range(self.r.randrange(2)):
            self.alu()
        self.emit(ld, self.dst(), f"{word + self.r.randrange(0, 4, LOADS[ld])}({base})")

    def wrong_path(self):
        """Instructions that must be flushed: they would trap or leave a mark."""
        for _ in range(self.r.randrange(1, 4)):
            p = self.r.random()
            if p < 0.3:
                self.out.append(f"    .word {self.r.choice([0, 0xFFFFFFFF, 0x00100073, 0x73]):#x}")
            elif p < 0.5:
                self.emit("sw", self.src(), self.address(4))
            elif p < 0.6:
                self.emit("lw", "x0", "1(x0)")  # misaligned
            else:
                self.emit("addi", f"x{self.r.randrange(1, FREE)}", "x0", self.imm())

    def branch(self, a=None, b=None):
        a, b = a or self.src(), b or self.src()
        target = self.new_label()
        self.emit(self.r.choice(BRANCHES), a, b, target)
        for _ in range(self.r.randrange(4)):
            self.simple()
        self.place(target)

    def decided_branch(self):
        """A branch whose direction is known, so its wrong path can be hostile."""
        target = self.new_label()
        self.emit(self.r.choice(["beq", "bge", "bgeu"]), *[self.src()] * 2, target)
        self.wrong_path()
        self.place(target)

    def jump(self):
        target = self.new_label()
        if self.r.random() < 0.5:
            self.emit("jal", self.dst(), target)
        else:
            self.emit("la", PTR, target)
            if self.r.random() < 0.3:
                self.emit("sw", PTR, f"0({DBASE})")
                self.emit("lw", PTR, f"0({DBASE})")
            for _ in range(self.r.randrange(3)):
                self.alu()
            self.emit("jalr", self.dst(), f"{self.r.randrange(2)}({PTR})")  # bit 0 is ignored
        self.wrong_path()
        self.place(target)

    def loop(self):
        if self.in_loop:
            return
        self.in_loop = True
        self.emit("li", COUNT, self.r.randrange(2, 7))
        top = self.new_label()
        self.place(top)
        # A very short body puts the branch right behind its counter.
        for _ in range(self.r.choice([0, 1, 2, 5, 10])):
            self.step()
        self.emit("addi", COUNT, COUNT, -1)
        self.emit(*self.r.choice([("bnez", COUNT, top), ("blt", "x0", COUNT, top)]))
        self.in_loop = False

    def patch_code(self):
        """Overwrites an instruction, then runs it after FENCE.I."""
        target = self.new_label()
        self.emit("la", PTR, target)
        d = f"x{self.r.randrange(1, FREE)}"
        word = (self.imm() & 0xFFF) << 20 | int(d[1:]) << 7 | 0x13  # addi d, x0, imm
        other = f"x{self.r.choice([i for i in range(1, FREE) if i != int(d[1:])])}"
        self.emit("li", other, f"{word:#x}")
        self.emit("sw", other, f"0({PTR})")
        self.emit("fence.i")
        self.place(target)
        self.emit("addi", d, d, 1)
        self.recent = [d, other] + self.recent[:4]

    def div_dependent(self):
        a, b = self.src(), self.src()
        if self.r.random() < 0.1:  # overflow, too rare to happen by chance
            a, b = self.r.sample([f"x{i}" for i in range(1, FREE)], 2)
            self.emit("lui", a, 0x80000)
            self.emit("addi", b, "x0", -1)
        self.emit(self.r.choice(DIV), self.dst(), a, b)
        d = self.recent[0]
        self.r.choice(
            [
                lambda: self.emit(self.r.choice(ALU_R), self.dst(), d, self.src()),
                lambda: self.emit(self.r.choice(DIV), self.dst(), self.src(), d),
                lambda: self.emit("sw", d, self.address(4)),
                lambda: self.branch(d, self.src()),
            ]
        )()

    def csr_op(self):
        csr = self.r.choice(["mscratch"] * 4 + ["mepc", "mtval", "mcause", "misa", "mhartid"])
        read_only = csr in ("misa", "mhartid")
        if csr == "mcause":  # legal values only; others are implementation-defined
            self.emit("csrrwi", self.dst(), csr, self.r.choice([0, 2, 3, 11]))
        elif read_only:
            self.emit("csrr", self.dst(), csr)
        elif self.r.random() < 0.6:
            s = self.src()
            self.emit(self.r.choice(["csrrw", "csrrs", "csrrc"]), self.dst(), csr, s)
        else:
            op = self.r.choice(["csrrwi", "csrrsi", "csrrci"])
            self.emit(op, self.dst(), csr, self.r.randrange(32))
        if self.r.random() < 0.6:
            self.emit(self.r.choice(ALU_R), self.dst(), self.recent[0], self.src())

    # --- program
    def step(self):
        kinds = (
            [self.simple] * 8
            + [self.dependent_pair] * 6
            + [self.store_load, self.pointer_chase] * 2
            + [self.branch, self.decided_branch, self.jump] * 2
            + [self.loop, self.loop, self.patch_code]
            + [self.div_dependent] * (3 if self.m else 0)
            + [self.csr_op] * (4 if self.csr else 0)
        )
        self.r.choice(kinds)()

    def program(self):
        r = self.r
        head = ["    .option norelax", "    .globl _start, tohost, fromhost"]
        head += ["    .section .text.init", "_start:"]
        for i in range(1, FREE):
            v = r.choice([r.getrandbits(32), r.choice(CORNERS), r.randrange(64)])
            head.append(f"    li x{i}, {v:#x}")
        head += [f"    la {DBASE}, dbuf + 2048", f"    la {IBASE}, ibuf + 2048"]
        head += [f"    li {COUNT}, 0", f"    la {PTR}, dbuf"]
        if self.csr:
            head += [f"    csrw {c}, x0" for c in ("mscratch", "mepc", "mtval", "mcause")]
        while self.count < self.length:
            self.step()

        def words(n):
            for _ in range(n // 8):
                yield "    .word " + ", ".join(f"{r.getrandbits(32):#x}" for _ in range(8))

        # Reports with registers that no random instruction has to preserve.
        tail = ["    li x1, 1", "    la x2, tohost", "    sw x1, 0(x2)", "1:  j 1b"]
        tail += ["    .balign 64", "ibuf:", *words(1024)]
        tail += ["    .section .tohost, \"aw\", @progbits", "    .balign 8"]
        tail += ["tohost: .dword 0", "fromhost: .dword 0"]
        section = ".data" if self.data == "dmem" else ".text"
        tail += [f"    {section}", "    .balign 64", "dbuf:", *words(1024)]
        return "\n".join(head + self.out + tail) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--length", type=int, default=4000, help="instructions before loops repeat")
    p.add_argument("--m", action="store_true", help="include the M extension")
    p.add_argument("--csr", action="store_true", help="include CSR instructions")
    p.add_argument("--data", choices=["dmem", "imem"], default="dmem")
    a = p.parse_args()
    print(Generator(a.seed, a.length, a.m, a.csr, a.data).program(), end="")


if __name__ == "__main__":
    main()
