#!/usr/bin/env python3
"""Checks a LibreLane run directory against the sign-off criteria.

A metric that is missing counts as a failure: LibreLane can skip a check with
only a warning, and a check that did not run must not look like a pass.
"""

import json
import math
import sys
from pathlib import Path

CORNERS = ["nom_fast_1p32V_m40C", "nom_typ_1p20V_25C", "nom_slow_1p08V_125C"]

MUST_BE_ZERO = {
    "Lint errors": "design__lint_error__count",
    "Inferred latches": "design__inferred_latch__count",
    "Synthesis check": "synthesis__check_error__count",
    "Routing DRC": "route__drc_errors",
    "Magic DRC": "magic__drc_error__count",
    "KLayout DRC": "klayout__drc_error__count",
    "Layout XOR": "design__xor_difference__count",
    "Illegal overlaps": "magic__illegal_overlap__count",
    "LVS": "design__lvs_error__count",
    "Antenna": "route__antenna_violation__count",
    "Disconnected pins": "design__critical_disconnected_pin__count",
    "Power grid": "design__power_grid_violation__count",
    "Unannotated nets": "timing__unannotated_net_filtered__count",
    "Max slew": "design__max_slew_violation__count",
    "Max capacitance": "design__max_cap_violation__count",
}


def main(run_dir: str) -> int:
    path = Path(run_dir) / "final" / "metrics.json"
    if not path.is_file():
        print(f"FAIL: {path} not found; the flow did not finish")
        return 1
    metrics = json.loads(path.read_text())
    failed = False

    def report(name, value, ok):
        nonlocal failed
        failed |= not ok
        shown = "not run" if value is None else value
        print(f"{'ok  ' if ok else 'FAIL'}  {name:<32} {shown}")

    for name, key in MUST_BE_ZERO.items():
        value = metrics.get(key)
        report(name, value, value == 0)

    for kind in ("setup", "hold"):
        for corner in CORNERS:
            value = metrics.get(f"timing__{kind}__ws__corner:{corner}")
            ok = value is not None and math.isfinite(value) and value >= 0
            shown = value if value is None else f"{value:.3f} ns slack"
            report(f"{kind} {corner}", shown, ok)

    print("SIGN-OFF", "FAILED" if failed else "PASSED")
    return failed


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} RUN_DIR")
    sys.exit(main(sys.argv[1]))
