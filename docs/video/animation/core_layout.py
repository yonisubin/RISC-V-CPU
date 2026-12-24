"""Draws the processor's real layout, as transparent layers, for scene 30.

    core_layout.py DEF NETLIST STDCELL_LEF

A flip-flop belongs to the block whose name is on the wire it drives. A gate
belongs to a block if everything it leads to is in that block; the gates that
serve several blocks stay grey.
Writes core/*.png and prints the number of cells in each layer.
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SCALE = 2  # pixels per µm
GROUPS = [  # layer, colour, names of the wires
    ("registers", "#58c4dd", r"u_core\.u_regfile\."),
    ("pipeline", "#ff9a3c", r"u_core\.(id_ex|ex_mem|mem_wb|if_id|ctrl_ex|if_pc|if_valid|mul_)"),
    ("special", "#a987d8", r"u_core\.(u_csr\.|mepc|wfi)"),
    ("multiply", "#e07acb", r"u_core\.u_(mul|div)\."),
]
LEVELS = {"Metal2": "#58c4dd", "Metal3": "#e07acb", "Metal4": "#58c4dd", "Metal5": "#e07acb"}


def rgb(h):
    return [int(h[i : i + 2], 16) for i in (1, 3, 5)]


def cell_widths(lef):
    return {m: float(w) for m, w in re.findall(r"^MACRO (\S+)$.*?^\s*SIZE\s+([\d.]+)\s+BY", lef, re.M | re.S)}


def owners(netlist):
    """{cell: index into GROUPS, or None if it serves several blocks}"""
    cells, sinks = {}, {}
    for kind, name, pins in re.findall(r"^\s*(sg13g2_\w+) (\S+) \((.*?)\);", netlist, re.M | re.S):
        name = name.replace("\\", "")
        out = None
        for pin, wire in re.findall(r"\.(\w+)\s*\((.*?)\)", pins, re.S):
            wire = wire.strip().replace("\\", "")
            if pin in ("Q", "X", "Y"):
                out = wire
            elif pin != "CLK":
                sinks.setdefault(wire, []).append(name)
        cells[name] = (kind, out)
    known = {}
    sys.setrecursionlimit(100000)

    def reach(name):
        """The set of blocks a cell leads to; -1 stands for anything else."""
        if name not in known:
            known[name] = frozenset([-1])  # only seen again in a loop, and there are none
            kind, out = cells[name]
            if "_df" in kind:
                known[name] = frozenset(i for i, g in enumerate(GROUPS) if re.match(g[2], out or "")) or frozenset([-1])
            elif out in sinks:
                known[name] = frozenset().union(*[reach(c) for c in sinks[out]])
        return known[name]

    return {c: next(iter(reach(c))) if len(reach(c)) == 1 and -1 not in reach(c) else None for c in cells}


def main():
    text = Path(sys.argv[1]).read_text()
    owner = owners(Path(sys.argv[2]).read_text())
    width = cell_widths(Path(sys.argv[3]).read_text())
    units = int(re.search(r"UNITS DISTANCE MICRONS (\d+)", text).group(1))
    w, h = (int(v) / units for v in re.search(r"DIEAREA \( 0 0 \) \( (\d+) (\d+) \)", text).groups())
    shape = (int(h * SCALE), int(w * SCALE), 4)
    layers = {n: np.zeros(shape, "uint8") for n in ("cells", *[g[0] for g in GROUPS], "delays", "clock", "wires")}

    def fill(layer, x1, y1, x2, y2, color, alpha=255):
        a, b = shape[0] - int(y2 * SCALE), shape[0] - int(y1 * SCALE)
        layers[layer][a : max(b, a + 1), int(x1 * SCALE) : max(int(x2 * SCALE), int(x1 * SCALE) + 1)] = (*rgb(color), alpha)

    counts = dict.fromkeys(layers, 0)
    components = text[text.index("\nCOMPONENTS") : text.index("END COMPONENTS")]
    for name, kind, x, y in re.findall(r"- (\S+) (sg13g2_\w+)[^;]*?(?:PLACED|FIXED) \( (\d+) (\d+) \)", components):
        if re.search(r"_(fill|decap)_", kind):
            continue
        x, y, name = int(x) / units, int(y) / units, name.replace("\\", "")
        layer, color = "cells", "#5C6470"
        if name.startswith("clkbuf"):
            layer, color = "clock", "#FFFF66"
        elif owner.get(name) is not None:
            layer, color = GROUPS[owner[name]][:2]
        if "dlygate" in kind:
            counts["delays"] += 1
            fill("delays", x, y + 0.2, x + width[kind], y + 3.6, "#FFD84D")
        counts[layer] += 1
        fill("cells", x + 0.15, y + 0.3, x + width[kind] - 0.15, y + 3.5, "#5C6470", 200)
        if layer != "cells":
            fill(layer, x, y + 0.2, x + width[kind], y + 3.6, color)

    nets = text[re.search(r"\nNETS", text).start() : text.index("END NETS")]
    for net in nets.split("\n    - ")[1:]:
        clock = "USE CLOCK" in net
        for metal, x1, y1, x2, y2 in re.findall(r"(?:ROUTED|NEW) (Metal\d) (?:TAPER )?\( (\d+) (\d+)(?: \d+)? \) \( (\d+|\*) (\d+|\*)(?: \d+)? \)", net):
            x1, y1 = int(x1) / units, int(y1) / units
            x2, y2 = (x1 if x2 == "*" else int(x2) / units), (y1 if y2 == "*" else int(y2) / units)
            box = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
            fill("wires", *box, "#ff9a3c" if clock else LEVELS.get(metal, "#58c4dd"), 150)
            if clock:
                fill("clock", box[0], box[1], box[2] + 0.5, box[3] + 0.5, "#ff9a3c")

    out = Path(__file__).parent / "core"
    out.mkdir(exist_ok=True)
    for name, pixels in layers.items():
        Image.fromarray(pixels, "RGBA").quantize(32).save(out / f"{name}.png", optimize=True)
    print(f"{w} x {h} µm", counts)


if __name__ == "__main__":
    main()
