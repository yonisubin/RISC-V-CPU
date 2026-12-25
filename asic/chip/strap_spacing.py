#!/usr/bin/env python3
"""Finds where the layout breaks TM2.bR, a rule that IHP recommends.

  strap_spacing.py GDS DEF RECORD

At least 5 um between TopMetal2 lines if one is wider than 5 um and they run side
by side for more than 50 um. KLayout's version of the rule does not report the
power straps. RECORD gets each place with the gap, the box between the two lines
and the nets on both sides, for check_signoff.py.
"""

import hashlib
import json
import re
import sys

import klayout.db as kdb

TOPMETAL2 = 134
WIDTH = SPACE = 5000
RUN = 50000


def strap_nets(def_file: str) -> list[tuple[str, kdb.Box]]:
    """The TopMetal2 stripes and rings of the power nets, from the DEF."""
    text = open(def_file).read()
    section = re.search(r"^SPECIALNETS.*?^END SPECIALNETS", text, re.M | re.S)[0]
    found = []
    for net in re.split(r"^\s*- ", section, flags=re.M)[1:]:
        name = net.split()[0]
        for width, points in re.findall(
            r"TopMetal2 (\d+) \+ SHAPE \w+ ((?:\( [^)]*\) ?){2})", net
        ):
            pairs = re.findall(r"\( (\S+) (\S+)", points)
            (x1, y1), (x2, y2) = pairs
            x2, y2 = (x1 if x2 == "*" else x2), (y1 if y2 == "*" else y2)
            ends = kdb.Point(int(x1), int(y1)), kdb.Point(int(x2), int(y2))
            found.append((name, kdb.Path(list(ends), int(width)).bbox()))
    return found


def places(layout: kdb.Layout) -> list[kdb.Box]:
    top = layout.top_cell()
    metal = kdb.Region(top.begin_shapes_rec(layout.layer(TOPMETAL2, 0))).merged()
    half = WIDTH // 2 + 1
    wide = metal.sized(-half).sized(half) & metal
    limits = (SPACE, False, kdb.Region.Euclidian, None, RUN + 1, None)
    boxes = kdb.Region()
    rest = metal - metal.interacting(wide)
    branches = (metal - wide).sized(-1).sized(1) - wide.sized(1)
    for pairs in (
        wide.space_check(*limits),
        wide.separation_check(rest, *limits),
        wide.separation_check(branches, *limits),
    ):
        for pair in pairs.each():
            boxes.insert(pair.polygon(0))
    return [polygon.bbox() for polygon in boxes.merged().each()]


def main(gds: str, def_file: str, record: str) -> int:
    layout = kdb.Layout()
    layout.read(gds)
    if layout.dbu != 0.001:
        sys.exit("FAIL: unexpected database unit")
    straps = strap_nets(def_file)
    result = []
    for box in sorted(places(layout), key=lambda b: (b.bottom, b.left)):
        nets = [
            sorted({name for name, strap in straps if strap.touches(edge)})
            for edge in (
                kdb.Box(box.left + 1, box.bottom, box.right - 1, box.bottom),
                kdb.Box(box.left + 1, box.top, box.right - 1, box.top),
            )
        ]
        result.append(
            {"box": [box.left, box.bottom, box.right, box.top], "nets": nets}
        )
    with open(gds, "rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    with open(record, "w") as file:
        json.dump({"gds": digest, "rule": "TM2.bR", "places": result}, file, indent=1)
        file.write("\n")
    print(f"TM2.bR: {len(result)} places")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
