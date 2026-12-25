#!/usr/bin/env python3
"""Trims the TopMetal2 power straps of a routed chip to meet rule TM2.bR.

  trim_straps.py STATE OUT_DIR

A fixed step between routing and the checks; see "Trimmed power straps" in
asic/README.md.
The VDD and VSS straps are 6 um wide and 2 um apart. The rule asks for 5 um next
to a line wider than 5 um. This takes 1 um off each strap on the side of the gap,
together with the via row on that side. Straps of 5 um with a gap of 4 um remain.
Metal and vias are only taken away, so nothing can be shorted by it.

STATE is the state_out.json of the step before OpenROAD.CheckAntennas-1. OUT_DIR
gets the new database, the DEF and a state.json to go on from that step.
"""

import json
import sys
from pathlib import Path

import odb
from openroad import Design, Tech

LAYER = "TopMetal2"
WIDTH, GAP, TRIM = 6000, 2000, 1000
PITCH = 1960  # of the via rows
STRAPS = 46


def main(state_path: str, out_dir: str) -> int:
    state = json.loads(Path(state_path).read_text())
    out = Path(out_dir)
    out.mkdir(parents=True)
    tech = Tech()
    design = Design(tech)
    design.readDb(state["odb"])
    block = tech.getDB().getChip().getBlock()
    if block.getDbUnitsPerMicron() != 1000:
        sys.exit("FAIL: unexpected database units")

    straps, vias = [], []
    for net in block.getNets():
        for wire in net.getSWires():
            for box in list(wire.getWires()):
                if box.isVia():
                    if box.getBlockVia().getTopLayer().getName() == LAYER:
                        vias.append((wire, box))
                elif (
                    box.getTechLayer().getName() == LAYER
                    and box.getWireShapeType() == "STRIPE"
                    and box.yMax() - box.yMin() == WIDTH
                ):
                    straps.append((wire, box))
    straps.sort(key=lambda strap: strap[1].yMin())
    side = {}  # (net, centre of a strap): +1 if the gap is above it, else -1
    for (low_wire, low), (high_wire, high) in zip(straps[::2], straps[1::2]):
        if high.yMin() - low.yMax() != GAP or low_wire.getNet() == high_wire.getNet():
            sys.exit("FAIL: the straps do not come in pairs")
        for wire, box, up in ((low_wire, low, 1), (high_wire, high, -1)):
            side[wire.getNet().getName(), (box.yMin() + box.yMax()) // 2] = up
    if len(straps) != STRAPS or len(side) != STRAPS:
        sys.exit(f"FAIL: {len(straps)} straps, expected {STRAPS}")

    def smaller(via):
        """The same via array with two rows."""
        name = f"{via.getName()}_2rows"
        new = block.findVia(name)
        if not new:
            params = via.getViaParams()
            if params.getNumCutRows() != 3 or (
                params.getYCutSize() + params.getYCutSpacing() != PITCH
            ):
                sys.exit(f"FAIL: unexpected via array {via.getName()}")
            params.setNumCutRows(2)
            new = odb.dbVia_create(block, name)
            if via.getViaGenerateRule():
                new.setViaGenerateRule(via.getViaGenerateRule())
            new.setViaParams(params)
        return new

    replaced = 0
    for wire, box in vias:
        x, y = (box.xMin() + box.xMax()) // 2, (box.yMin() + box.yMax()) // 2
        up = side.get((wire.getNet().getName(), y))
        if up is None:
            continue
        via, kind = smaller(box.getBlockVia()), box.getWireShapeType()
        odb.dbSBox_destroy(box)
        odb.dbSBox_create(wire, via, x, y - up * PITCH // 2, kind)
        replaced += 1
    for wire, box in straps:
        up = side[wire.getNet().getName(), (box.yMin() + box.yMax()) // 2]
        low, high = box.yMin(), box.yMax()
        low, high = (low, high - TRIM) if up > 0 else (low + TRIM, high)
        layer, left, right = box.getTechLayer(), box.xMin(), box.xMax()
        odb.dbSBox_destroy(box)
        odb.dbSBox_create(wire, layer, left, low, right, high, "STRIPE")

    for view in ("odb", "def"):
        state[view] = str((out / f"{block.getName()}.{view}").resolve())
    design.writeDb(state["odb"])
    odb.write_def(block, state["def"])
    (out / "state.json").write_text(json.dumps(state, indent=2) + "\n")
    print(f"{len(straps)} straps trimmed, {replaced} via arrays reduced to two rows")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
