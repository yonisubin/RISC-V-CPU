#!/usr/bin/env python3
"""Run a C program in the simulator and show its console output.

    simcon.py [--nm NM] SIMULATOR PROGRAM.elf [simulator options]

Follows the simulator's retire trace (--log). Characters stored to `sim_console`
are printed, and the instructions retired between `sim_mark` = 1 and 2 (the
timed region of the benchmarks) are counted. Exits with the simulator's code.
"""
import argparse
import os
import subprocess
import sys


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--nm", default="riscv64-unknown-elf-nm")
    p.add_argument("sim")
    p.add_argument("elf")
    args, extra = p.parse_known_args()

    symbols = {}
    for line in subprocess.check_output([args.nm, args.elf], text=True).splitlines():
        fields = line.split()
        if len(fields) == 3:
            symbols[fields[2]] = int(fields[0], 16)

    def store(name):
        # " mem ADDRESS VALUE" is a store, " mem ADDRESS" alone a load.
        return b" mem 0x%08x 0x" % symbols[name] if name in symbols else None

    console, mark = store("sim_console"), store("sim_mark")
    rd, wr = os.pipe()
    sim = subprocess.Popen(
        [args.sim, *extra, "--log", f"/dev/fd/{wr}", args.elf], pass_fds=[wr], stdout=subprocess.PIPE
    )
    os.close(wr)

    out = sys.stdout.buffer
    count, start, timed = 0, None, None
    with os.fdopen(rd, "rb", buffering=1 << 20) as log:
        for count, line in enumerate(log, 1):
            if b" mem 0x1" not in line:
                continue
            if console and console in line:
                c = int(line.rsplit(b"0x", 1)[1], 16)
                if c:  # crt0 clears the variable
                    out.write(bytes([c & 0xFF]))
                    if c == 10:
                        out.flush()
            elif mark and mark in line:
                v = int(line.rsplit(b"0x", 1)[1], 16)
                if v == 1:
                    start = count
                elif v == 2 and start is not None:
                    timed = count - start
    out.flush()
    out.write(sim.stdout.read())
    if timed is not None:
        out.write(b"Timed region: %d instructions retired\n" % timed)
    out.flush()
    return sim.wait()


if __name__ == "__main__":
    sys.exit(main())
