#!/usr/bin/env python3
"""Builds the architecture certification tests (ACT4) and runs them.

The framework selects the tests that apply to the configuration, computes the
expected results on the Sail reference model and links them into the test
programs, which check themselves and report through `tohost`. Nothing is left
out here: a test that does not run counts as a failure.
"""

import argparse
import os
import re
import struct
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RAM_BYTES = 64 * 1024  # each RAM on the chip, and in the normal simulator
REGIONS = (0x00000000, 0x10000000)
PT_LOAD = 1


def build(args, out: Path) -> list[Path]:
    """Builds the self-checking programs; make-like, so a second run is quick."""
    env = os.environ | {
        "PATH": ":".join([
            f"{args.tools}/act4-venv/bin", f"{args.tools}/sail/bin", f"{args.tools}/gcc15/bin",
            os.environ["PATH"],
        ])
    }  # fmt: skip
    src = args.tools / "src/riscv-arch-test"  # setup.sh generated the tests here
    cmd = [
        "act", HERE / args.config / "test_config.yaml", "--workdir", out,
        "--jobs", str(args.jobs),
    ]  # fmt: skip
    log = out / f"{args.config}.log"
    out.mkdir(parents=True, exist_ok=True)
    with log.open("w") as f:
        rc = subprocess.run(cmd, env=env, cwd=src, stdout=f, stderr=subprocess.STDOUT).returncode
    if rc:
        sys.exit(f"{log.read_text()}\nbuilding the tests failed, see {log}")
    elfs = sorted((out / args.config / "elfs").rglob("*.elf"))
    # The framework's own count, so that a missing or left-over file is noticed
    table = (out / args.config / "test_list.md").read_text()
    expected = sum(int(n) for n in re.findall(r"\|\s*(\d+) \|$", table, re.M))
    if len(elfs) != expected:
        sys.exit(f"{len(elfs)} test programs but {expected} selected; delete {out} and rebuild")
    return elfs


def fits(elf: Path) -> bool:
    """Whether every loaded segment lies within 64 KiB of the start of a RAM."""
    data = elf.read_bytes()
    phoff, phnum = struct.unpack_from("<28xI12xH", data)
    for i in range(phnum):
        kind, _, addr, _, _, size = struct.unpack_from("<6I", data, phoff + 32 * i)
        base = max(r for r in REGIONS if r <= addr)
        if kind == PT_LOAD and addr + size > base + RAM_BYTES:
            return False
    return True


def run_one(args, elf: Path) -> tuple[bool, str]:
    if args.sail:
        sail = args.tools / "sail/bin/sail_riscv_sim"
        cmd = [sail, "--config", HERE / "rv32im/sail.json", "--inst-limit", "20000000", elf]
    else:
        sim = args.sim if fits(elf) else args.sim_large
        if not sim:
            return False, f"NOT RUN {elf.name}: needs more than 64 KiB of RAM, use --sim-large"
        cmd = [sim, "--max-cycles", str(args.max_cycles), elf]
    try:
        ran = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT {elf.name}: no result after {args.timeout} s"
    text = (ran.stdout + ran.stderr).strip()
    result = r"^SUCCESS" if args.sail else r"^PASS  "
    ok = ran.returncode == 0 and re.search(result, text, re.M) is not None
    if ok:  # the program's own messages matter only when it fails
        text = text.splitlines()[-1]
    return ok, f"{elf.name}: exit code {ran.returncode}\n{text}" if not ok else f"{elf.name}: {text}"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    where = p.add_mutually_exclusive_group(required=True)
    where.add_argument("--sim", type=Path, help="simulator from build_sim.sh")
    where.add_argument("--sail", action="store_true", help="check the programs on Sail instead")
    where.add_argument("--build-only", action="store_true")
    p.add_argument("--sim-large", type=Path, help="the same with 256 KiB RAMs")
    p.add_argument("--config", default="rv32im", choices=["rv32im", "rv32i"])
    p.add_argument("--tools", type=Path, default=Path(os.environ.get("RV_TOOLS", "/opt/rv")))
    p.add_argument("--out", type=Path, default=ROOT / "build/act4")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count())
    p.add_argument("--max-cycles", type=int, default=20_000_000)
    p.add_argument("--timeout", type=int, default=600, help="seconds per test")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()

    elfs = build(args, args.out.resolve())
    if args.build_only:
        print(f"{len(elfs)} tests built, {sum(not fits(e) for e in elfs)} need more than 64 KiB")
        return 0 if elfs else 1

    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda e: run_one(args, e), elfs))

    for ok, text in results:
        if args.verbose or not ok:
            print(text)
    total = Counter(e.parent.name for e in elfs)
    passed = Counter(e.parent.name for e, (ok, _) in zip(elfs, results) if ok)
    for suite in sorted(total):
        print(f"  {suite:<12} {passed[suite]:>3} of {total[suite]:>3}")
    print(f"{passed.total()} of {len(elfs)} tests passed ({args.config})")
    return 0 if elfs and passed.total() == len(elfs) else 1


if __name__ == "__main__":
    sys.exit(main())
