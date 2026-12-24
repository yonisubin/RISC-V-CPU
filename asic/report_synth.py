#!/usr/bin/env python3
"""Prints cell area and pre-layout setup slack of a synthesis run, as Markdown.

Fails if a corner misses setup or a cell is unmapped. Hold is not judged: it
depends on the clock tree, which only exists after layout.
"""

import json
import sys
from pathlib import Path

m = json.loads((Path(sys.argv[1]) / "final/metrics.json").read_text())
prefix = "timing__setup__ws__corner:"
slack = {k.removeprefix(prefix): v for k, v in m.items() if k.startswith(prefix)}
print("| Core synthesis | |\n| --- | --- |")
print(f"| Cells | {m['design__instance__count']} |")
print(f"| Cell area | {m['design__instance__area'] / 1e6:.3f} mm² |")
for corner, ws in sorted(slack.items()):
    r2r = m[f"timing__setup_r2r__ws__corner:{corner}"]
    print(f"| Setup slack, {corner} | {ws:.2f} ns (register to register {r2r:.2f} ns) |")
sys.exit(not slack or min(slack.values()) < 0 or m["design__instance_unmapped__count"] != 0)
