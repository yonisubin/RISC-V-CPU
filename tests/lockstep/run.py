#!/usr/bin/env python3
"""Runs programs on the simulator and on Spike and compares every retired
instruction: pc, encoding, register result, memory address and store data.

By default it generates random programs until at least --instructions have been
compared, taking turns between gen.py here, gen.py with interrupts and
tests/random/gen.py. Interrupts arrive at random times in the core only, and the
handler is left out of the comparison: the program must not notice them. Failing programs are kept in build/lockstep and can be reproduced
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
SPIKE = "--no-dm --isa=rv32im_zicsr_zifencei --priv=m -m0x0:0x10000,0x10000000:0x10000".split()
FIRST_PC = "core   0: 3 0x00000000 "
CSR_WRITE = re.compile(r" c\d+_\w+ +0x[0-9a-f]+")  # only Spike logs these
MRET = "(0x30200073)"


@dataclass
class Result:
    name: str
    instructions: int = 0
    cycles: int = 0
    interrupts: int = 0
    error: str = ""


def handler_range(elf: Path, args) -> tuple[int, int]:
    nm = subprocess.run([args.cc.replace("gcc", "nm"), elf], capture_output=True, text=True, check=True)
    symbols = {name: int(value, 16) for value, _, name in map(str.split, nm.stdout.splitlines())}
    return symbols["handler"], symbols["handler_end"]


def outside(lines, skip: tuple[int, int]):
    return (line for line in lines if not skip[0] <= int(line[12:22], 16) < skip[1])


def compare(name: str, elf: Path, args, interrupts: bool = False, seed: int = 1) -> Result:
    dut_log = elf.with_suffix(".log")
    dut = subprocess.run(
        [args.sim, "--max-cycles", "500000", "--log", dut_log, "--mmio-wait", "--seed", str(seed),
         *["--irqs"] * interrupts, elf],
        capture_output=True, text=True,
    )  # fmt: skip
    stats = re.search(r"\((\d+) instructions, (\d+) cycles", dut.stdout)

    # Spike never stops by itself, so read its log as it is written. A trap or
    # timeout in the core still leaves a trace worth comparing.
    result = Result(name)
    spike = subprocess.Popen(
        [args.spike, *SPIKE, "--log-commits", elf],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    try:
        with open(dut_log) as log:
            result.error = compare_logs(result, log, spike.stderr, handler_range(elf, args) if interrupts else None)
    finally:
        spike.kill()
        spike.communicate()
    if result.error:
        return result
    if dut.returncode or not stats:
        result.error = f"traces agree, but the run failed: {dut.stdout}{dut.stderr}"
        return result
    result.cycles = int(stats[2])
    if interrupts and result.interrupts <= 0:
        result.error = "no interrupt was taken"
        return result
    if not args.keep_logs:
        dut_log.unlink()
    return result


def compare_logs(result: Result, dut, ref, handler: tuple[int, int] | None) -> str:
    """Returns the first difference. With a handler range, code in it is only counted."""
    returns = {"core": 0, "spike": 0}

    def program_only(lines, who):
        for line in lines:
            if handler and handler[0] <= int(line[12:22], 16) < handler[1]:
                returns[who] += MRET in line
            else:
                yield line

    ref = itertools.dropwhile(lambda line: not line.startswith(FIRST_PC), ref)
    ref = program_only((CSR_WRITE.sub("", line) for line in ref), "spike")
    history = []
    for got in program_only(dut, "core"):
        want = next(ref, "(nothing)\n")
        if got != want:
            before = "".join(f"           {line}" for line in history)
            return (
                f"mismatch after {result.instructions} instructions\n{before}"
                f"  core     {got}  spike    {want}"
            )
        result.instructions += 1
        history = [*history[-5:], got]
    result.interrupts = returns["core"] - returns["spike"]
    return ""


def random_program(seed: int, args) -> Result:
    src, elf = OUT / f"seed{seed}.S", OUT / f"seed{seed}.elf"
    kind = seed % 3
    if kind == 2:
        cmd = [sys.executable, ROOT / "tests/random/gen.py", "--seed", str(seed), "--m", "--csr"]
        src.write_text(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    else:
        src.write_text(Generator(seed, interrupts=kind == 1, muldiv_weight=args.muldiv_weight).program(args.blocks, args.iterations))
    subprocess.run(
        [args.cc, "-march=rv32im_zicsr_zifencei", "-mabi=ilp32", "-nostdlib", "-Wl,--no-warn-rwx-segments",
         "-T", ROOT / "tests/riscv-tests/link.ld", "-Wl,--defsym=DATA_BASE=0x10000000",
         src, "-o", elf],
        check=True,
    )  # fmt: skip
    result = compare(f"seed {seed}", elf, args, interrupts=kind == 1, seed=seed)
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
    p.add_argument("--muldiv-weight", type=float, default=1.5, help="share of multiplies and divides")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--keep-logs", action="store_true", help="keep the core's traces in build/lockstep")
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
                total.interrupts += result.interrupts
                if result.error:
                    failures += 1
                    print(f"FAIL {result.name}: {result.error}")
            if failures or total.instructions >= args.instructions:
                break

    cpi = f", CPI {total.cycles / total.instructions:.3f}" if total.instructions and not failures else ""
    print(f"{programs} programs, {total.instructions} instructions compared, "
          f"{total.interrupts} interrupts, {failures} failed{cpi}")
    return 1 if failures or not total.instructions else 0


if __name__ == "__main__":
    sys.exit(main())
