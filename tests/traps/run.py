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
    "fetch_past_end_of_ram": (1, "li t0, 0x11000; .equ fault, 0x11000; jr t0"),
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
# Peripheral registers take whole words only.
for op in ("lb", "lbu", "lh", "lhu", "sb", "sh"):
    cause = 7 if op[0] == "s" else 5
    CASES[f"mmio_{op}"] = (cause, f"li t0, 0x02004000; fault: {op} t1, 0(t0)")
CASES["mmio_word"] = (None, "li t0, 0x02004000; sw t6, 0(t0); lw t1, 0(t0); bne t1, t6, .")
CASES["mmio_hole"] = (5, "li t0, 0x20002000; fault: lw t1, 0(t0)")
CASES["store_boot_rom"] = (7, "li t0, 0x10000; fault: sw t1, 0(t0)")
for op, size in {"lh": 2, "lhu": 2, "lw": 4, "sh": 2, "sw": 4}.items():
    for offset in range(1, size):
        cause = 6 if op[0] == "s" else 4
        CASES[f"{op}_offset_{offset}"] = (
            cause,
            f"li t0, 0x10000100; fault: {op} t1, {offset}(t0)",
        )

# Instructions younger than a fault are already in the pipeline and must leave no
# trace; the simulator compares memory with what retired. t5 and t6 are set up below.
for gap in range(4):
    after = "nop; " * gap + "sw t6, 0(t5); sb t6, 5(t5); jal x0, _start"
    CASES[f"store_{gap}_after_ecall"] = (11, f"fault: ecall; {after}")
    CASES[f"store_{gap}_after_illegal"] = (2, f"fault: .word 0; {after}")
    CASES[f"store_{gap}_after_load_fault"] = (5, f"li t0, 0x40000000; fault: lw t1, 0(t0); {after}")
    CASES[f"store_{gap}_after_misaligned_store"] = (6, f"fault: sw t6, 1(t5); {after}")
CASES["wrong_path_fault"] = (None, "beq x0, x0, ok; .word 0; ecall")
CASES["wrong_path_store"] = (None, "beq x0, x0, ok; sw t6, 0(t5); sw t6, 4(t5)")
CASES["wrong_path_store_jalr"] = (None, "la t0, ok; jr t0; sw t6, 0(t5); sw t6, 4(t5)")
CASES["second_fault_ignored"] = (3, "fault: ebreak; ecall; .word 0")

PIPELINE_ONLY = ("mmio_", "store_boot_rom")  # the reference core has RAM only

TEMPLATE = """
    .globl _start, tohost
_start:
    li t5, 0x10000200
    li t6, 0x600dcafe
    {body}
ok: li t0, 1
    la t1, tohost
    sw t0, 0(t1)
1:  j 1b
    .data
    .balign 4
tohost: .word 0
"""


def run(sims, cc, name):
    cause, body = CASES[name]
    src, elf = OUT / f"{name}.S", OUT / f"{name}.elf"
    src.write_text(TEMPLATE.format(body=body.replace("; ", "\n    ")))
    subprocess.run(
        [cc, "-march=rv32i", "-mabi=ilp32", "-nostdlib", "-Wl,--no-warn-rwx-segments",
         "-T", ROOT / "tests/riscv-tests/link.ld", "-Wl,--defsym=DATA_BASE=0x10000000",
         src, "-o", elf],
        check=True,
    )  # fmt: skip
    if cause is not None:
        nm = [cc.replace("gcc", "nm"), elf]
        symbols = subprocess.run(nm, capture_output=True, text=True, check=True).stdout
        pc = int(re.search(r"^(\w+) \w fault$", symbols, re.M).group(1), 16)
        want = f"cause {cause} at pc {pc:#010x}"
    if name.startswith(PIPELINE_ONLY):
        sims = sims[:1]
    for sim in sims:
        r = subprocess.run([sim, "--stop-on-trap", elf], capture_output=True, text=True)
        if cause is None:
            ok = r.returncode == 0
        else:
            ok = r.returncode == 3 and f": {want}," in r.stdout
        if not ok:
            return False, f"{sim}: wanted {want if cause is not None else 'a pass'}, got: {r.stdout}{r.stderr}"
    return True, ""


def main() -> int:
    cc, *sims = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as pool:
        results = dict(zip(CASES, pool.map(lambda n: run(sims, cc, n), CASES)))
    failed = {n: text for n, (ok, text) in results.items() if not ok}
    for name, text in failed.items():
        print(f"FAIL    {name}: {text.strip()}")
    print(f"{len(CASES) - len(failed)} of {len(CASES)} trap cases passed on each of {len(sims)} core(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
