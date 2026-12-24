#!/usr/bin/env python3
"""Runs programs on the simulator and on Spike and compares every retired
instruction: pc, encoding, register result, memory address and store data.

By default it generates random programs until at least --instructions have been
compared. Failing programs are kept in build/lockstep and can be reproduced
with --seed.
"""

import argparse
import itertools
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from gen import Generator

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "lockstep"
SPIKE = "--no-dm --isa=rv32i_zicsr_zifencei --priv=m -m0x0:0x10000,0x10000000:0x10000".split()
BOOT_ROM_INSTRUCTIONS = 5
FIRST_PC = "core   0: 3 0x00000000 "


@dataclass
class Result:
    name: str
    instructions: int = 0
    cycles: int = 0
    error: str = ""


def compare(name: str, elf: Path, args) -> Result:
    dut_log, ref_log = elf.with_suffix(".dut.log"), elf.with_suffix(".ref.log")
    dut = subprocess.run(
        [args.sim, "--max-cycles", "5000000", "--log", dut_log, elf], capture_output=True, text=True
    )
    stats = re.search(r"\((\d+) instructions, (\d+) cycles", dut.stdout)
    # A trap or timeout still leaves a trace worth comparing, so look at that first.
    with open(dut_log) as f:
        count = sum(1 for _ in f)
    with open(ref_log, "w") as log:
        subprocess.run(
            [args.spike, *SPIKE, "--log-commits", f"--instructions={count + BOOT_ROM_INSTRUCTIONS}", elf],
            stdout=subprocess.DEVNULL, stderr=log, timeout=600,
        )  # fmt: skip

    result = Result(name)
    history = []
    with open(dut_log) as d, open(ref_log) as r:
        ref = itertools.dropwhile(lambda line: not line.startswith(FIRST_PC), r)
        for got, want in itertools.zip_longest(d, ref, fillvalue="(nothing)\n"):
            if got != want:
                before = "".join(f"           {line}" for line in history[-6:])
                result.error = (
                    f"mismatch after {result.instructions} instructions\n{before}"
                    f"  core     {got}  spike    {want}"
                )
                return result
            result.instructions += 1
            history = [*history[-5:], got]
    if dut.returncode or not stats:
        result.error = f"traces agree, but the run failed: {dut.stdout}{dut.stderr}"
        return result
    result.cycles = int(stats[2])
    for path in (dut_log, ref_log):
        path.unlink()
    return result


def random_program(seed: int, args) -> Result:
    src, elf = OUT / f"seed{seed}.S", OUT / f"seed{seed}.elf"
    src.write_text(Generator(seed).program(args.blocks, args.iterations))
    subprocess.run(
        [args.cc, "-march=rv32i_zifencei", "-mabi=ilp32", "-nostdlib", "-Wl,--no-warn-rwx-segments",
         "-T", ROOT / "tests/riscv-tests/link.ld", "-Wl,--defsym=DATA_BASE=0x10000000",
         src, "-o", elf],
        check=True,
    )  # fmt: skip
    result = compare(f"seed {seed}", elf, args)
    if not result.error:
        src.unlink()
        elf.unlink()
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sim", type=Path, required=True)
    p.add_argument("--spike", default="spike")
    p.add_argument("--cc", default="riscv64-unknown-elf-gcc")
    p.add_argument("--instructions", type=lambda s: int(float(s)), default=1_000_000)
    p.add_argument("--seed", type=int, default=1, help="first seed")
    p.add_argument("--blocks", type=int, default=400)
    p.add_argument("--iterations", type=int, default=20)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("elf", type=Path, nargs="*", help="compare these programs instead")
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    total = Result("total")
    failures = programs = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        if args.elf:
            batches = [[(compare, elf.name, elf) for elf in args.elf]]
        else:
            seeds = itertools.count(args.seed)
            batches = (
                [(lambda s, a: random_program(s, a), next(seeds)) for _ in range(args.jobs)]
                for _ in itertools.count()
            )
        for batch in batches:
            for result in pool.map(lambda job: job[0](*job[1:], args), batch):
                programs += 1
                total.instructions += result.instructions
                total.cycles += result.cycles
                if result.error:
                    failures += 1
                    print(f"FAIL {result.name}: {result.error}")
            if failures or total.instructions >= args.instructions:
                break

    cpi = f", CPI {total.cycles / total.instructions:.3f}" if total.instructions and not failures else ""
    print(f"{programs} programs, {total.instructions} instructions compared, {failures} failed{cpi}")
    return 1 if failures or not total.instructions else 0


if __name__ == "__main__":
    sys.exit(main())
