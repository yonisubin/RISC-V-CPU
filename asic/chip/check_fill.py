#!/usr/bin/env python3
"""Checks that Magic's metal fill covers the whole chip.

The fill script reports success even if tiles are empty or missing. This fails
if a tile is absent, or if a full-size tile has no fill on one of the layers.

  klayout's Python module is needed: check_fill.py FILLED_GDS [TOP]
"""

import math
import re
import sys

import klayout.db as kdb

TILE = 800.0
LAYERS = {
    "Activ": 1, "GatPoly": 5, "Metal1": 8, "Metal2": 10, "Metal3": 30,
    "Metal4": 50, "Metal5": 67, "TopMetal1": 126, "TopMetal2": 134,
}  # fmt: skip


def main(path: str, top_name: str = "chip") -> int:
    layout = kdb.Layout()
    layout.read(path)
    top = layout.cell(top_name)
    die = top.dbbox()
    columns = math.ceil(die.width() / TILE)
    rows = math.ceil(die.height() / TILE)
    tiles = {}
    for cell in layout.each_cell():
        match = re.search(r"_fill_pattern_(\d+)_(\d+)$", cell.name)
        if match:
            tiles[int(match[1]), int(match[2])] = cell
    expected = {(x, y) for x in range(columns) for y in range(rows)}
    bad = [f"tile {t} missing" for t in sorted(expected - tiles.keys())]
    bad += [f"tile {t} unexpected" for t in sorted(tiles.keys() - expected)]
    used = {i for i in top.called_cells()}
    print("tile   " + " ".join(f"{name:>9}" for name in LAYERS) + "   (% fill)")
    for (x, y), cell in sorted(tiles.items()):
        if cell.cell_index() not in used:
            bad.append(f"tile {(x, y)} is not placed in {top_name}")
        width = min(TILE, die.width() - x * TILE)
        height = min(TILE, die.height() - y * TILE)
        shares = []
        for name, number in LAYERS.items():
            index = layout.find_layer(number, 22)
            region = kdb.Region()
            if index is not None:
                region = kdb.Region(cell.begin_shapes_rec(index)).merged()
            share = 100 * region.area() * layout.dbu**2 / (width * height)
            shares.append(share)
            if share == 0 and min(width, height) > TILE / 4:
                bad.append(f"tile {(x, y)} has no {name} fill")
        print(f"{x},{y}    " + " ".join(f"{share:9.1f}" for share in shares))
    for problem in bad:
        print("FAIL:", problem)
    print(f"{len(tiles)} of {len(expected)} tiles,", "FAILED" if bad else "PASSED")
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
