#!/usr/bin/env python3
"""Builds and runs a riscv-tests suite on one or more simulators.

Each test runs twice: with its data in data RAM, and with everything in
instruction RAM. The test list comes from the suite's own Makefrag, so a test
can only be left out by naming it below with a reason.
"""

import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LAYOUTS = {"dmem": ["-Wl,--defsym=DATA_BASE=0x10000000"], "imem": []}

# (suite, test, layout): reason. A layout of None excludes both.
EXCLUDED = {
    ("rv32mi", "breakpoint", None): "needs the optional debug trigger registers, which are left out",
    ("rv32mi", "pmpaddr", None): "needs physical memory protection, which is left out",
    ("rv32ui", "ma_data", None): "needs misaligned accesses to work; the spec makes them trap",
    ("rv32ui", "fence_i", "dmem"): "runs code from its data section; data RAM is not executable",
}


def suite_tests(src: Path, suite: str) -> list[str]:
    text = (src / "isa" / suite / "Makefrag").read_text().replace("\\\n", " ")
    match = re.search(rf"^{suite}_sc_tests\s*=(.*)$", text, re.M)
    if not match:
        sys.exit(f"cannot find the test list for {suite}")
    return match.group(1).split()


def run_one(args, suite, test, layout):
    # The reduced environment needs no CSRs or traps, so the RV32I reference can run it.
    env, march = (args.src / "env" / "p", "rv32im_zicsr_zifencei")
    if args.reduced:
        env, march = (HERE / "env", "rv32i_zifencei")
    out = ROOT / "build" / f"isa{'-reduced' * args.reduced}" / f"{suite}-{test}-{layout}"
    out.parent.mkdir(parents=True, exist_ok=True)
    elf = out.with_suffix(".elf")
    cmd = [
        args.cc, f"-march={march}", "-mabi=ilp32", "-nostdlib", "-nostartfiles",
        "-static", "-Wl,--no-warn-rwx-segments", "-T", HERE / "link.ld", *LAYOUTS[layout],
        "-I", env, "-I", args.src / "isa" / "macros" / "scalar",
        args.src / "isa" / suite / f"{test}.S", "-o", elf,
    ]  # fmt: skip
    built = subprocess.run(cmd, capture_output=True, text=True)
    if built.returncode:
        return False, f"BUILD   {elf.name}\n{built.stderr}"
    ok, text = True, []
    for sim in args.sim:
        ran = subprocess.run([sim, elf], capture_output=True, text=True)
        ok &= ran.returncode == 0
        text.append(f"{sim.parent.name:<8}" + (ran.stdout + ran.stderr).strip())
    return ok, "\n".join(text).replace(f"{elf}", elf.name)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sim", type=Path, nargs="+", required=True)
    p.add_argument("--src", type=Path, required=True, help="riscv-tests checkout")
    p.add_argument("--cc", default="riscv64-unknown-elf-gcc")
    p.add_argument("--reduced", action="store_true", help="use tests/riscv-tests/env")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--suite", nargs="+", required=True)
    args = p.parse_args()

    jobs, excluded = [], []
    for suite in args.suite:
        for test in suite_tests(args.src, suite):
            for layout in LAYOUTS:
                reason = EXCLUDED.get((suite, test, None)) or EXCLUDED.get((suite, test, layout))
                if reason:
                    excluded.append(f"{suite}-{test}-{layout}: {reason}")
                else:
                    jobs.append((suite, test, layout))

    with ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda j: run_one(args, *j), jobs))

    failed = [text for ok, text in results if not ok]
    for text in [t for _, t in results] if args.verbose else failed:
        print(text)
    for line in excluded:
        print("excluded", line)
    print(f"{len(jobs) - len(failed)} of {len(jobs)} runs passed on each of {len(args.sim)} core(s)")
    return 1 if failed or not jobs else 0


if __name__ == "__main__":
    sys.exit(main())
