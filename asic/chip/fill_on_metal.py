#!/usr/bin/env python3
"""Checks that no fill shape touches or overlaps a drawn shape of its layer.

Neither Magic nor the spacing rules of KLayout's main deck report a wire that lies
wholly on fill of the same layer.

  fill_on_metal.py GDS    (needs klayout's module)
"""

import hashlib
import multiprocessing
import sys

import klayout.db as kdb
from check_fill import LAYERS


def count(name: str) -> tuple[str, int, int]:
    drawn, fill = (
        kdb.Region(TOP.begin_shapes_rec(LAYOUT.layer(LAYERS[name], datatype)))
        for datatype in (0, 22)
    )
    fill.merged_semantics = False
    return name, fill.count(), fill.interacting(drawn).count()


def main(path: str) -> int:
    global LAYOUT, TOP
    LAYOUT = kdb.Layout()
    LAYOUT.read(path)
    TOP = LAYOUT.top_cell()
    bad = 0
    with open(path, "rb") as file:
        print("GDS", hashlib.file_digest(file, "sha256").hexdigest())
    # The workers inherit the layout, so it is read only once.
    with multiprocessing.get_context("fork").Pool() as pool:
        for name, shapes, touching in pool.imap(count, LAYERS, chunksize=1):
            print(f"{name:<10} {shapes:>8} fill shapes, {touching} on a drawn shape")
            bad += touching + (shapes == 0)
    print("FAILED" if bad else "PASSED")
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
