#!/usr/bin/env python3
"""Reports which hazards a set of retire traces really exercised.

    coverage.py [--m] [--csr] [--min 10] trace.log...

Reads the simulator's --log files, so it counts executed instructions, not
generated ones. Exits 1 if any case was seen fewer than --min times. Distance
is counted in retired instructions: 1 means back to back.
"""

import argparse
import re
import sys
from collections import Counter

LINE = re.compile(
    r"3 0x([0-9a-f]+) \(0x([0-9a-f]+)\)(?: +x(\d+) +0x([0-9a-f]+))?.*?(?: mem 0x([0-9a-f]+))?(?: 0x[0-9a-f]+)?\s*$"
)
IRAM_END = 0x10000
WRITES = {0x37, 0x17, 0x6F, 0x67, 0x03, 0x13, 0x33}
READS1 = {0x67, 0x63, 0x03, 0x23, 0x13, 0x33}
READS2 = {0x63, 0x23, 0x33}
SIZE = {0: 1, 1: 2, 2: 4, 4: 1, 5: 2}
KIND = {0x03: "load", 0x23: "store", 0x63: "branch", 0x6F: "jal", 0x67: "jalr"}


class Insn:
    def __init__(self, pc, word, mem):
        self.pc, self.word, self.mem = pc, word, mem
        self.op, self.f3 = word & 0x7F, word >> 12 & 7
        self.rd = word >> 7 & 31 if self.op in WRITES else None
        self.rs1 = word >> 15 & 31 if self.op in READS1 else None
        self.rs2 = word >> 20 & 31 if self.op in READS2 else None
        self.kind = KIND.get(self.op, "alu")
        if self.op == 0x33 and word >> 25 == 1:
            self.kind = "div" if self.f3 & 4 else "mul"
        if self.op == 0x73 and self.f3:
            self.kind = "csr"
            self.rd = word >> 7 & 31
            self.rs1 = word >> 15 & 31 if self.f3 < 4 else None

    def uses(self, reg):
        return bool(reg) and reg in (self.rs1, self.rs2)


def expected(m, csr):
    producers = ["alu", "load"] + ["mul", "div"] * m + ["csr"] * csr
    cases = [f"{p} result used at distance {d}" for p in producers for d in (1, 2, 3)]
    cases += ["jal link used at distance 1..3", "jalr link used at distance 1..3"]
    for port in ("rs1", "rs2", "rs1 and rs2"):
        cases += [f"forward to {port}, distance {d}" for d in (1, 2)]
    for user in ("store data", "store address", "load address", "branch operand", "jalr base"):
        cases += [f"{p} -> {user}, distance {d}" for p in ("alu", "load") for d in (1, 2)]
    cases += [
        "newest of two writers wins",
        "write to x0, then x0 read at distance 1",
        "load to x0, then x0 read at distance 1",
        "matching rd field of a store or branch must not forward",
        "load after overlapping store at distance 1",
        "load after overlapping store at distance 2",
        "narrow store, then wider load of it",
        "load from instruction RAM",
        "store to instruction RAM",
        "instruction RAM access just before a taken branch or jump",
        "instruction RAM access just after a taken branch or jump",
        "back-to-back instruction RAM accesses",
        "taken branch or jump right after another",
        "load-use just before a taken branch",
        "FENCE.I",
        "patched instruction executed",
    ]
    cases += [f"branch {d} {t}" for d in ("backward", "forward") for t in ("taken", "not taken")]
    if m:
        cases += ["div right after div", "div used by div at distance 1", "load -> div, distance 1"]
        cases += ["divide by zero", "signed divide overflow"]
    if csr:
        cases += ["same CSR accessed back to back", "csr operand forwarded, distance 1"]
        cases += ["CSR access right after a load", "CSR access right after a store"]
    return cases


def read_trace(path):
    trace, regs = [], [0] * 32
    with open(path) as f:
        for line in f:
            match = LINE.search(line)
            if not match:
                sys.exit(f"{path}: cannot parse: {line.strip()}")
            pc, word, reg, value, mem = match.groups()
            i = Insn(int(pc, 16), int(word, 16), int(mem, 16) if mem else None)
            i.a, i.b = regs[i.rs1 or 0], regs[i.rs2 or 0]
            if reg:
                regs[int(reg)] = int(value, 16)
            trace.append(i)
    for i, following in zip(trace, trace[1:]):
        i.taken = following.pc != i.pc + 4
    if trace:
        trace[-1].taken = False
    return trace


def forwarding(i, prev, hit):
    # Each source gets its value from the newest earlier writer only.
    found = {}
    for port, reg in (("rs1", i.rs1), ("rs2", i.rs2)):
        writers = [(d, p) for d, p in enumerate(prev, 1) if reg and p.rd == reg]
        if writers:
            found[port] = writers[0]
            hit["newest of two writers wins"] += len(writers) > 1
    for d, p in set(found.values()):
        link = p.kind in ("jal", "jalr")
        hit[f"{p.kind} link used at distance 1..3" if link else f"{p.kind} result used at distance {d}"] += 1
    if len(found) == 2 and found["rs1"][0] == found["rs2"][0]:
        hit[f"forward to rs1 and rs2, distance {found['rs1'][0]}"] += 1
    else:
        for port, (d, _) in found.items():
            hit[f"forward to {port}, distance {d}"] += 1
    for port, (d, p) in found.items():
        user = {
            "store": "store data" if port == "rs2" else "store address",
            "load": "load address",
            "jalr": "jalr base",
            "branch": "branch operand",
        }.get(i.kind)
        if user:
            hit[f"{p.kind} -> {user}, distance {d}"] += 1


def scan(path, hit):
    trace, written = read_trace(path), set()
    for n, i in enumerate(trace):
        prev = trace[max(0, n - 3) : n][::-1]  # newest first
        forwarding(i, prev, hit)
        hit["FENCE.I"] += i.op == 0x0F and i.f3 == 1
        hit["patched instruction executed"] += i.pc in written
        in_iram = i.mem is not None and i.mem < IRAM_END
        if in_iram and i.kind == "store":
            written.add(i.mem & ~3)
        if i.kind == "branch":
            direction = "backward" if i.word >> 31 else "forward"
            hit[f"branch {direction} {'taken' if i.taken else 'not taken'}"] += 1
        if in_iram:
            hit[f"{i.kind} {'from' if i.kind == 'load' else 'to'} instruction RAM"] += 1
        if i.kind == "load":
            for d, p in enumerate(prev[:2], 1):
                if p.kind == "store" and p.mem < i.mem + SIZE[i.f3] and i.mem < p.mem + SIZE[p.f3]:
                    hit[f"load after overlapping store at distance {d}"] += 1
                    hit["narrow store, then wider load of it"] += SIZE[p.f3] < SIZE[i.f3]
        if i.kind == "div":
            hit["divide by zero"] += i.b == 0
            hit["signed divide overflow"] += not i.f3 & 1 and (i.a, i.b) == (0x80000000, 0xFFFFFFFF)
        if not prev:
            continue

        p = prev[0]
        p_iram = p.mem is not None and p.mem < IRAM_END
        if 0 in (i.rs1, i.rs2) and p.rd == 0:
            hit["write to x0, then x0 read at distance 1"] += 1
            hit["load to x0, then x0 read at distance 1"] += p.kind == "load"
        if p.kind in ("store", "branch"):
            hit["matching rd field of a store or branch must not forward"] += i.uses(p.word >> 7 & 31)
        hit["taken branch or jump right after another"] += i.taken and p.taken
        hit["instruction RAM access just before a taken branch or jump"] += i.taken and p_iram
        hit["instruction RAM access just after a taken branch or jump"] += in_iram and p.taken
        hit["back-to-back instruction RAM accesses"] += in_iram and p_iram
        if len(prev) > 1 and prev[1].kind == "load" and p.uses(prev[1].rd):
            hit["load-use just before a taken branch"] += i.taken
        if i.kind == "div":
            hit["div right after div"] += p.kind == "div"
            hit["div used by div at distance 1"] += p.kind == "div" and i.uses(p.rd)
            hit["load -> div, distance 1"] += p.kind == "load" and i.uses(p.rd)
        if i.kind == "csr":
            hit["same CSR accessed back to back"] += p.kind == "csr" and p.word >> 20 == i.word >> 20
            hit["csr operand forwarded, distance 1"] += i.uses(p.rd)
            if p.kind in ("load", "store"):
                hit[f"CSR access right after a {p.kind}"] += 1
    return len(trace)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--m", action="store_true", help="expect M extension cases")
    p.add_argument("--csr", action="store_true", help="expect CSR cases")
    p.add_argument("--min", type=int, default=10)
    p.add_argument("logs", nargs="+")
    args = p.parse_args()
    hit = Counter()
    total = sum(scan(path, hit) for path in args.logs)
    cases = expected(args.m, args.csr)
    low = [c for c in cases if hit[c] < args.min]
    for c in cases:
        print(f"{'LOW ' if c in low else 'ok  '} {hit[c]:8d}  {c}")
    print(f"{len(cases) - len(low)} of {len(cases)} hazard cases covered, {total} instructions")
    return 1 if low else 0


if __name__ == "__main__":
    sys.exit(main())
