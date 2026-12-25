#!/usr/bin/env python3
"""Checks the illegal overlaps on the pads without extracting the whole chip.

LVS sees the pads as outlines, and Magic reports illegal overlaps between these
outlines and the metal above. This shows that none exists in the real layout:

  pad_ring.py cut GDS OUT_DIR
      writes the metals of the pad ring from Metal2 up, with everything that touches it, to
      OUT_DIR/ring/chip.gds, and the same with two planted conflicts to
      OUT_DIR/planted/chip.gds. Run Magic.SpiceExtraction with
      MAGIC_EXT_USE_GDS on both.
  pad_ring.py check GDS LVS_STEP RING_STEP PLANTED_STEP RECORD
      LVS_STEP is the extraction that LVS used. Passes only if all its overlaps
      lie on the pads and in the layers that were cut out, RING_STEP has none,
      and PLANTED_STEP reports both planted ones. RECORD is for
      combine_signoff.py.

Metal1 and the layers below it are not covered. See asic/README.md.
"""

import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import klayout.db as kdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from magic_done import unfinished  # noqa: E402

TOP = "chip"
RING = re.compile(r"IOPad|Filler\d|Corner|bondpad")
# Magic's names for the metals and for the vias above them, with the GDS layers.
METALS = {"metal2": 10, "metal3": 30, "metal4": 50, "metal5": 67}
METALS |= {"metal6": 126, "metal7": 134}  # TopMetal1 and TopMetal2
VIAS = {"via2": 29, "via3": 49, "via4": 66, "via5": 125, "via6": 133}
LAYERS = {*METALS.values(), *VIAS.values()}
PLANTED = {("rmetal3", "metal3"): 30, ("rm6", "metal6"): 126}
OVERLAP = re.compile(r"Illegal overlap between (\S+) and (\S+)")


def sha256(path) -> str:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def read(gds: str):
    """The layout, and the boxes of all pads, bondpads, corners and fillers."""
    layout = kdb.Layout()
    layout.read(gds)
    ring = [i for i in layout.cell(TOP).each_inst() if RING.search(i.cell.name)]
    if not ring:
        sys.exit("FAIL: no pads found")
    return layout, kdb.Region([i.bbox() for i in ring]).merged()


def cut(gds: str, out: str) -> int:
    layout, area = read(gds)
    top = layout.cell(TOP)
    boxes = [polygon.bbox() for polygon in area.decompose_trapezoids_to_region().each()]
    new = layout.create_cell("cut")
    instances = {}
    for box in boxes:
        for i in top.each_touching_inst(box):
            instances[(i.cell_index, str(i.cell_inst))] = i.cell_inst
    for instance in instances.values():
        new.insert(instance)
    for index in layout.layer_indexes():
        shapes = {}
        for box in boxes:
            for shape in top.shapes(index).each_touching(box):
                shapes[str(shape)] = shape
        for shape in shapes.values():
            new.shapes(index).insert(shape)
    layout.prune_cell(top.cell_index(), -1)
    new.name = TOP
    for index in layout.layer_indexes():
        if layout.get_info(index).layer not in LAYERS:
            layout.clear_layer(index)

    options = kdb.SaveLayoutOptions()
    options.gds2_write_timestamps = False  # check() makes the same files again
    for name in ("ring", "planted"):
        if name == "planted":
            # Resistors with metal of the chip across them.
            for place, number in enumerate(PLANTED.values()):
                cell = layout.create_cell(f"planted_{number}")
                metal, marker = layout.layer(number, 0), layout.layer(number, 29)
                cell.shapes(metal).insert(kdb.DBox(0, 0, 20, 5))
                cell.shapes(marker).insert(kdb.DBox(8, 0, 12, 5))
                spot = new.dbbox().center() - kdb.DPoint(0, 50 * place)
                new.insert(kdb.DCellInstArray(cell.cell_index(), kdb.DTrans(spot)))
                new.shapes(metal).insert(kdb.DBox(9, 0, 11, 5).moved(spot))
        folder = Path(out) / name
        folder.mkdir(parents=True, exist_ok=True)
        layout.write(str(folder / "chip.gds"), options)
    print(f"{len(instances)} cells of the pad ring written to {out}")
    return 0


def covered(ring_gds: str) -> set[tuple[str, str]]:
    """The overlaps with an outline that this cut-out could show as real."""
    layout = kdb.Layout()
    layout.read(ring_gds)
    top = layout.cell(TOP)
    present = {
        layout.get_info(index).layer
        for index in layout.layer_indexes()
        if layout.get_info(index).datatype == 0
        and not top.begin_shapes_rec(index).at_end()
    }
    names = [name for name, layer in {**METALS, **VIAS}.items() if layer in present]
    return {(f"obsm{name[-1]}", name) for name in names}


def overlaps(step: Path) -> list[tuple[tuple[str, str], list[float]]]:
    """Each reported overlap: the two layers and the box in micrometres."""
    scale = float((step / "cif_scale.txt").read_text())
    lines = (step / "feedback.txt").read_text().splitlines()
    found = []
    for box, message in zip(lines, lines[1:]):
        match = OVERLAP.search(message)
        if match:
            found.append((match.groups(), [float(v) * scale for v in box.split()[1:5]]))
    if problems := unfinished(step):
        sys.exit(f"FAIL: {problems}")
    metrics = json.loads((step / "state_out.json").read_text())["metrics"]
    if metrics["magic__illegal_overlap__count"] != len(found):
        sys.exit(f"FAIL: {step}: overlaps counted and listed differ")
    return found


def check(gds: str, lvs: str, ring: str, planted: str, record: str) -> int:
    bad = []
    layout, area = read(gds)
    outline = overlaps(Path(lvs))
    area = area.sized(1)
    places = {}
    for pair, box in outline:
        places.setdefault(pair, kdb.Region()).insert(kdb.DBox(*box).to_itype(layout.dbu))
    for pair, region in places.items():
        if not (region - area).is_empty():
            bad.append(f"outline overlaps {pair} away from the pads")

    with tempfile.TemporaryDirectory() as folder:
        cut(gds, folder)
        layers = covered(f"{folder}/ring/chip.gds")
        for pair in places:
            if pair not in layers:
                bad.append(f"overlap of {pair[0]} and {pair[1]} is not covered")
        for name, step in (("ring", Path(ring)), ("planted", Path(planted))):
            used = json.loads((step / "state_in.json").read_text())["gds"]
            if sha256(used) != sha256(f"{folder}/{name}/chip.gds"):
                bad.append(f"{step} did not use the {name} cut from this GDS")
            config = json.loads((step / "config.json").read_text())
            if config.get("MAGIC_EXT_USE_GDS") is not True:
                bad.append(f"{step} did not read the GDS")
    in_ring = overlaps(Path(ring))
    if in_ring:
        bad.append(f"{len(in_ring)} illegal overlaps in the pad ring")
    pairs = {tuple(sorted(pair)) for pair, _ in overlaps(Path(planted))}
    if pairs != {tuple(sorted(pair)) for pair in PLANTED}:
        bad.append(f"other conflicts reported than the planted ones: {pairs}")

    for problem in bad:
        print("FAIL:", problem)
    print(f"{len(outline)} overlaps on outlines, {len(in_ring)} in the real pad ring")
    print("PAD RING OVERLAPS", "FAILED" if bad else "PASSED")
    result = {"gds": sha256(gds), "errors": len(bad), "outline": len(outline)}
    with open(record, "w") as file:
        json.dump({"method": "pad ring", **result}, file)
        file.write("\n")
    return bool(bad)


if __name__ == "__main__":
    count = {"cut": 4, "check": 7}
    if len(sys.argv) < 2 or len(sys.argv) != count.get(sys.argv[1]):
        sys.exit(__doc__)
    sys.exit(globals()[sys.argv[1]](*sys.argv[2:]))
