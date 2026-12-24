#!/usr/bin/env python3
"""Checks that each faulting instruction is caught with the right cause.

Until traps can be taken (M4) the core stops at the faulting instruction, and
the simulator reports the cause and pc. Each case marks that instruction with
the label `fault`. Cases with cause None must run to completion instead.
"""

import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "traps"

CASES = {
    "jal_misaligned": (0, "fault: .word 0x002000ef"),  # jal ra, +2
    "jalr_misaligned": (0, "la t0, ok; fault: jalr ra, 2(t0)"),
    "jalr_bit0_ignored": (None, "la t0, ok; jalr ra, 1(t0)"),
    "branch_misaligned": (0, "fault: .word 0x00000163"),  # beq x0, x0, +2
    "branch_misaligned_not_taken": (None, ".word 0x00001163"),  # bne x0, x0, +2
    "fetch_fault": (1, "li t0, 0x40000000; .equ fault, 0x40000000; jr t0"),
    "fetch_from_data_ram": (1, "li t0, 0x10000000; .equ fault, 0x10000000; jr t0"),
    "fetch_past_end_of_ram": (1, "li t0, 0x10000; .equ fault, 0x10000; jr t0"),
    "illegal_zeros": (2, "fault: .word 0"),
    "illegal_ones": (2, "fault: .word 0xffffffff"),
    "illegal_compressed": (2, "fault: .word 0x00010001"),
    "ebreak": (3, "fault: ebreak"),
    "ecall": (11, "fault: ecall"),
    "load_fault": (5, "li t0, 0x40000000; fault: lw t1, 0(t0)"),
    "store_fault": (7, "li t0, 0x40000000; fault: sw t1, 0(t0)"),
    "load_past_end_of_ram": (5, "li t0, 0x10010000; fault: lbu t1, 0(t0)"),
    "store_last_byte_of_ram": (None, "li t0, 0x1000ffff; sb t1, 0(t0)"),
    "misaligned_beats_fault": (4, "li t0, 0x40000001; fault: lw t1, 0(t0)"),
}
for op, size in {"lh": 2, "lhu": 2, "lw": 4, "sh": 2, "sw": 4}.items():
    for offset in range(1, size):
        cause = 6 if op[0] == "s" else 4
        CASES[f"{op}_offset_{offset}"] = (
            cause,
            f"li t0, 0x10000100; fault: {op} t1, {offset}(t0)",
        )

TEMPLATE = """
    .globl _start, tohost
_start:
    {body}
ok: li t0, 1
    la t1, tohost
    sw t0, 0(t1)
1:  j 1b
    .data
    .balign 4
tohost: .word 0
"""


def run(sim, cc, name):
    cause, body = CASES[name]
    src, elf = OUT / f"{name}.S", OUT / f"{name}.elf"
    src.write_text(TEMPLATE.format(body=body.replace("; ", "\n    ")))
    subprocess.run(
        [cc, "-march=rv32i", "-mabi=ilp32", "-nostdlib", "-Wl,--no-warn-rwx-segments",
         "-T", ROOT / "tests/riscv-tests/link.ld", "-Wl,--defsym=DATA_BASE=0x10000000",
         src, "-o", elf],
        check=True,
    )  # fmt: skip
    r = subprocess.run([sim, elf], capture_output=True, text=True)
    if cause is None:
        return r.returncode == 0, r.stdout + r.stderr
    nm = subprocess.run([cc.replace("gcc", "nm"), elf], capture_output=True, text=True, check=True)
    pc = int(re.search(r"^(\w+) \w fault$", nm.stdout, re.M).group(1), 16)
    want = f"cause {cause} at pc {pc:#010x}"
    ok = r.returncode == 3 and f": {want}," in r.stdout
    return ok, f"wanted {want}, got: {r.stdout}{r.stderr}"


def main() -> int:
    sim, cc = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as pool:
        results = dict(zip(CASES, pool.map(lambda n: run(sim, cc, n), CASES)))
    failed = {n: text for n, (ok, text) in results.items() if not ok}
    for name, text in failed.items():
        print(f"FAIL    {name}: {text.strip()}")
    print(f"{len(CASES) - len(failed)} of {len(CASES)} trap cases passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
