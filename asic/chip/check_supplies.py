#!/usr/bin/env python3
"""Traces the supplies through the real metal of the chip.

LVS sees the pads only as outlines, so it cannot tell which supply rail inside
a pad a power strap lands on. This follows Metal1 to TopMetal2 in the GDS, pads
and SRAMs included. Every bondpad of a supply must reach the same net, and no
two supplies may meet.

  check_supplies.py GDS DEF [RECORD]         (needs klayout's Python module)

RECORD is a JSON file with the result, for combine_signoff.py.
"""

import hashlib
import json
import re
import sys

import klayout.db as kdb

STACK = [8, 19, 10, 29, 30, 49, 50, 66, 67, 125, 126, 133, 134]  # metal, via, metal
TOP_METAL = 134


def pin_places(path: str) -> dict[str, list[tuple[int, int]]]:
    text = open(path).read()
    places = {}
    for pin in re.findall(r"^\s*- (.*?);", re.search(
        r"^PINS.*?^END PINS", text, re.M | re.S)[0], re.M | re.S):  # fmt: skip
        found = re.findall(r"(?:FIXED|PLACED) \( (-?\d+) (-?\d+) \)", pin)
        places.setdefault(pin.split()[0], []).extend((int(x), int(y)) for x, y in found)
    return places


def write_record(path: str, gds: str, errors: int, **more):
    """For combine_signoff.py: the result, and the file it belongs to."""
    with open(gds, "rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    with open(path, "w") as file:
        json.dump({"gds": digest, "errors": errors, **more}, file)
        file.write("\n")


def main(gds: str, def_file: str, record: str = "", top: str = "chip") -> int:
    layout = kdb.Layout()
    layout.read(gds)
    trace = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(layout, layout.cell(top), []))
    layers = []
    for number in STACK:
        index = layout.find_layer(number, 0)
        layers.append(trace.make_layer(index, f"l{number}"))
        trace.connect(layers[-1])
    for lower, upper in zip(layers, layers[1:]):
        trace.connect(lower, upper)
    trace.extract_netlist()

    owner = {}
    bad = []
    for name, places in sorted(pin_places(def_file).items()):
        nets = set()
        for x, y in places:
            net = trace.probe_net(layers[STACK.index(TOP_METAL)], kdb.Point(x, y))
            nets.add(None if net is None else net.cluster_id)
        print(f"{name:<14} {len(places)} pads, {len(nets)} net(s)")
        if len(nets) != 1 or None in nets:
            bad.append(f"{name} is not one net: {nets}")
        for net in nets - {None}:
            if net in owner:
                bad.append(f"{name} and {owner[net]} are connected")
            owner[net] = name
    for problem in bad:
        print("FAIL:", problem)
    print("SUPPLIES AND PADS", "FAILED" if bad else "PASSED")
    if record:
        write_record(record, gds, len(bad), pads=len(owner))
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
