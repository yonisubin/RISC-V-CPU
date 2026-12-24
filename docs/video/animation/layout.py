"""Turns the finished counter layout (make gds-smoke) into counter.json for scenes 23 to 29.

    layout.py asic/smoke/runs/smoke STDCELL_LEF
"""

import json
import re
import sys
from pathlib import Path

run, lef = Path(sys.argv[1]), Path(sys.argv[2]).read_text()
width = {m: float(w) for m, w in re.findall(r"MACRO (\S+)\n(?:(?!^END MACRO|^MACRO).*\n)*?\s+SIZE ([\d.]+) BY", lef, re.M)}


def section(text, name):
    return re.search(rf"^{name} \d+ ;\n(.*?)^END {name}", text, re.S | re.M).group(1)


def cells(path):
    found = re.findall(r"- (\S+) (sg13g2_\S+) [^;]*?(?:PLACED|FIXED) \( (-?\d+) (-?\d+) \)", section(path.read_text(), "COMPONENTS"))
    return {n: (t, int(x) / 1000, int(y) / 1000) for n, t, x, y in found if not re.search("fill|decap", t)}


rough = cells(run / "28-openroad-globalplacement/counter.def")
final_def = next((run / "final/def").glob("*.def"))
final = cells(final_def)
kind = lambda n, t: "flop" if "dfr" in t else "clock" if n.startswith(("clkbuf", "clkload")) else "hold" if n.startswith("hold") else "gate"
out = {"die": 150, "cells": [], "wires": [], "vias": []}
for n, (t, x, y) in sorted(final.items()):
    out["cells"].append({"kind": kind(n, t), "w": width[t], "x": x, "y": y, "rough": rough[n][1:] if n in rough else None, "type": t[7:]})
for net in section(final_def.read_text(), "NETS").split(" ;\n"):
    clock = "USE CLOCK" in net
    for layer, x, y, rest in re.findall(r"(?:ROUTED|NEW) (Metal\d) (?:TAPER )?\( (\d+) (\d+)(?: \d+)? \) ([^\n]*)", net):
        x, y = int(x) / 1000, int(y) / 1000
        to = re.match(r"\( (\S+) (\S+)", rest)
        if to:
            x2, y2 = (a if v == "*" else int(v) / 1000 for v, a in zip(to.groups(), (x, y)))
            out["wires"].append([int(layer[5]), x, y, x2, y2, int(clock)])
            rest = rest.split(")", 1)[1]
            x, y = x2, y2
        if "Via" in rest:
            out["vias"].append([x, y])
(Path(__file__).parent / "counter.json").write_text(json.dumps(out, separators=(",", ":")))
print({k: sum(c["kind"] == k for c in out["cells"]) for k in ("flop", "gate", "clock", "hold")}, len(out["wires"]), "wires", len(out["vias"]), "vias")
print("length um", round(sum(abs(w[1] - w[3]) + abs(w[2] - w[4]) for w in out["wires"])))
