#!/usr/bin/env python3
"""Checks that Magic's metal fill covers the whole chip.

The fill script reports success even if tiles are empty or missing. This fails
if a tile is absent, or if a full-size tile has no fill on one of the layers. It
also fails if a fill shape is narrower than its layer allows.

It also takes the seal ring and the fill out again. What remains must equal the
layout from before those two steps, so neither changed anything else.

  check_fill.py FILLED_GDS UNFILLED_GDS [RECORD]    (needs klayout's module)

RECORD is a JSON file with the result, for combine_signoff.py.
"""

import hashlib
import json
import math
import re
import sys

import klayout.db as kdb

TILE = 800.0
SEAL = 100.0  # no part of the seal ring is further from the edge
LAYERS = {
    "Activ": 1, "GatPoly": 5, "Metal1": 8, "Metal2": 10, "Metal3": 30,
    "Metal4": 50, "Metal5": 67, "TopMetal1": 126, "TopMetal2": 134,
}  # fmt: skip
# Minimum width of the fill in um: AFil.a1, GFil.b, M1Fil.a1 to M5Fil.a1, TM1Fil.a
# and TM2Fil.a in sg13g2_maximal.drc.
MIN_WIDTH = {
    "Activ": 1.0, "GatPoly": 0.7, "Metal1": 1.0, "Metal2": 1.0, "Metal3": 1.0,
    "Metal4": 1.0, "Metal5": 1.0, "TopMetal1": 5.0, "TopMetal2": 5.0,
}  # fmt: skip


def narrow_fill(shapes: kdb.Region, name: str, dbu: float) -> kdb.Region:
    """The merged fill shapes that are too narrow somewhere."""
    merged = shapes.merged()
    errors = merged.width_check(round(MIN_WIDTH[name] / dbu))
    return merged.interacting(errors.polygons())


def layers_of(layout, cell) -> set:
    infos = zip(layout.layer_indexes(), layout.layer_infos())
    return {
        (info.layer, info.datatype)
        for index, info in infos
        if not cell.begin_shapes_rec(index).at_end()
    }


def side_effects(filled: str, unfilled: str, top_name: str) -> list[str]:
    """Anything that the seal ring and fill steps did besides adding theirs."""
    before, after = kdb.Layout(), kdb.Layout()
    before.read(unfilled)
    after.read(filled)
    old, top = before.cell(top_name), after.cell(top_name)
    known = {cell.name for cell in before.each_cell()}
    added = [i for i in top.each_inst() if i.cell.name not in known]
    bad = []
    if sorted(i.cell.name for i in added) != [f"{top_name}_fill_pattern", "sealring"]:
        bad.append(f"added cells: {[i.cell.name for i in added]}")
    for instance in added:
        cell = instance.cell
        if cell.name != "sealring":
            wrong = layers_of(after, cell) - {(n, 22) for n in LAYERS.values()}
            if wrong:
                bad.append(f"{cell.name} has other layers: {sorted(wrong)}")
            continue
        for index in after.layer_indexes():
            ring = kdb.Region(cell.begin_shapes_rec(index)).transformed(instance.trans)
            other = before.find_layer(after.get_info(index))
            if ring.is_empty() or other is None:
                continue
            box, edge = old.bbox(), round(SEAL / before.dbu)
            frame = kdb.Region(box) - kdb.Region(box.enlarged(-edge, -edge))
            if not (ring - frame).is_empty():
                bad.append(f"the seal ring is wider than {SEAL} um")
                break
            for strip in frame.decompose_trapezoids_to_region().each():
                near = old.begin_shapes_rec_touching(other, strip.bbox())
                if not ring.interacting(kdb.Region(near)).is_empty():
                    bad.append(f"the seal ring touches {after.get_info(index)}")
    for index in {instance.cell_index for instance in added}:
        after.prune_cell(index, -1)
    for layout in (before, after):
        for index in layout.layer_indexes():
            if all(cell.shapes(index).is_empty() for cell in layout.each_cell()):
                layout.delete_layer(index)
    if not kdb.LayoutDiff().compare(before, after, kdb.LayoutDiff.NoProperties):
        bad.append("the layout changed under the fill and the seal ring")
    return bad


def write_record(path: str, gds: str, errors: int, **more):
    """For combine_signoff.py: the result, and the file it belongs to."""
    with open(gds, "rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    with open(path, "w") as file:
        json.dump({"gds": digest, "errors": errors, **more}, file)
        file.write("\n")


def main(path: str, unfilled: str, record: str = "", top_name: str = "chip") -> int:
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
            for polygon in narrow_fill(region, name, layout.dbu).each():
                bad.append(f"{name} fill is too narrow at {polygon.bbox()}")
            share = 100 * region.area() * layout.dbu**2 / (width * height)
            shares.append(share)
            if share == 0 and min(width, height) > TILE / 4:
                bad.append(f"tile {(x, y)} has no {name} fill")
        print(f"{x},{y}    " + " ".join(f"{share:9.1f}" for share in shares))
    bad += side_effects(path, unfilled, top_name)
    for problem in bad:
        print("FAIL:", problem)
    print("Compared with the layout before both steps")
    print(f"{len(tiles)} of {len(expected)} tiles,", "FAILED" if bad else "PASSED")
    if record:
        with open(unfilled, "rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        write_record(record, path, len(bad), unfilled=digest)
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
