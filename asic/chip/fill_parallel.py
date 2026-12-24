#!/usr/bin/env python3
"""Runs IHP's Magic fill script with its slow first stage in parallel.

With -dist, that script fills the tiles of the chip in parallel, but first cuts
them out of the layout one after another. On this chip that alone would take
about 45 minutes. The tiles do not depend on each other, so here several Magic
processes share them. IHP's script itself is not changed: it starts Magic by
name, and this file puts itself in front.

Takes the arguments of generate_fill.py. Set it as MAGIC_FILLER_SCRIPT.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LOOP = "    for {set x 0} {$x < $xtiles} {incr x} {\n"
# The first process to create the file gets the tile.
CLAIM = """\
        if {[catch {open claim_${x}_$y {WRONLY CREAT EXCL}} claim]} continue
        close $claim
"""


def cut_tiles(command: list[str]) -> int:
    script = Path(command[-1])
    text = script.read_text()
    if text.count(LOOP) != 1:
        sys.exit("generate_fill.py has changed; check fill_parallel.py")
    shared = script.with_name("generate_fill_shared.tcl")
    shared.write_text(text.replace(LOOP, LOOP + CLAIM))
    workers = [
        subprocess.Popen([*command[:-1], str(shared)], stdin=subprocess.DEVNULL)
        for _ in range(os.cpu_count() or 1)
    ]
    failed = [worker for worker in workers if worker.wait() != 0]
    claims = list(script.parent.glob("claim_*"))
    tiles = list(script.parent.glob("*_fill_pattern_*.mag"))
    for file in (shared, *claims):
        file.unlink()
    print(f"{len(tiles)} tiles cut by {len(workers)} processes")
    if failed or len(tiles) != len(claims):
        print(f"ERROR: {len(failed)} processes failed", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    magic = os.environ.get("FILL_REAL_MAGIC")
    if magic:  # called in place of magic
        command = [magic, *sys.argv[1:]]
        if command[-1].endswith("/generate_fill.tcl"):
            return cut_tiles(command)
        os.execv(magic, command)

    ihp = Path(os.environ["PDK_ROOT"], os.environ["PDK"])
    with tempfile.TemporaryDirectory() as folder:
        shim = Path(folder, "magic")
        shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{__file__}" "$@"\n')
        shim.chmod(0o755)
        environment = os.environ | {
            "FILL_REAL_MAGIC": shutil.which("magic"),
            "PATH": f"{folder}:{os.environ['PATH']}",
        }
        script = ihp / "libs.tech/magic/generate_fill.py"
        command = [sys.executable, str(script), *sys.argv[1:]]
        return subprocess.run(command, env=environment).returncode


if __name__ == "__main__":
    sys.exit(main())
