#!/usr/bin/env python3
"""Checks a LibreLane run directory against the sign-off criteria.

A metric that is missing counts as a failure: LibreLane can skip a check with
only a warning, and a check that did not run must not look like a pass.
"""

import json
import math
import re
import sys
from pathlib import Path

# Only the chip flow adds metal fill, so only there do these mean anything.
CHIP_MUST_BE_ZERO = {
    "Density": "klayout__density_error__count",
    "KLayout antenna": "klayout__antenna_error__count",
}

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

# The only accepted violations, explained in asic/README.md: the edge for
# switching these pads off, at the slow corner, up to this value in ns.
SLEW_CORNER = "nom_slow_1p08V_125C"
SLEW_EXCEPTIONS = {f"gen_gpio[{i}].u_pad/pad": 3.60 for i in (2, 4, 12, 14)}
PAD_SLEW_LIMIT = 3.50


def is_chip(run_dir: Path) -> bool:
    """A run is held to the chip's checks unless it is known to be a block."""
    try:
        config = json.loads((run_dir / "resolved.json").read_text())
        return config["meta"]["flow"] != "Classic"
    except (OSError, ValueError, KeyError, TypeError):
        return True


def slew_problems(run_dir: Path, metrics: dict) -> list[str]:
    """What is wrong with the max slew violations, apart from the exceptions."""
    key = "design__max_slew_violation__count"
    problems = []
    excepted = set()
    reports = sorted(
        run_dir.glob("*-openroad-stapostpnr"), key=lambda p: int(p.name.split("-")[0])
    )
    for corner in CORNERS:
        count = metrics.get(f"{key}__corner:{corner}")
        if count == 0:
            continue
        try:
            text = (reports[-1] / corner / "checks.rpt").read_text()
        except (OSError, IndexError):
            text = ""
        section = re.search(r"^max slew$(.*?)(?=^max |^=====|\Z)", text, re.M | re.S)
        rows = re.findall(
            r"^(\S+)\s+([\d.]+)\s+([\d.]+)\s+-[\d.]+\s+\(VIOLATED\)",
            section[1] if section else "",
            re.M,
        )
        if len(rows) != count:
            problems.append(f"{corner}: {count} counted, {len(rows)} listed")
        for pin, limit, slew in rows:
            pin = pin.replace("\\", "")
            allowed = SLEW_EXCEPTIONS.get(pin) if corner == SLEW_CORNER else None
            if allowed is None or float(slew) > allowed:
                problems.append(f"{corner}: {pin} {slew} ns, limit {limit}")
            else:
                excepted.add(pin)
                print(f"EXC   Max slew: {pin} {slew} ns, limit {limit}")
    if not (excepted or problems):
        problems.append("violations counted, but at no known corner")
    if excepted:
        try:
            driven = json.loads((run_dir / "final" / "pad_slew.json").read_text())
        except (OSError, ValueError):
            driven = {}
        for pin in sorted(excepted):
            slew = driven.get(pin)
            if slew is None:
                problems.append(f"{pin}: driven edge not checked, run pad_slew.tcl")
            elif not 0 < slew <= PAD_SLEW_LIMIT:
                problems.append(f"{pin}: driven edge {slew} ns, limit {PAD_SLEW_LIMIT}")
    return problems


def main(run_dir: str) -> int:
    path = Path(run_dir) / "final" / "metrics.json"
    if not path.is_file():
        print(f"FAIL: {path} not found; the flow did not finish")
        return 1
    metrics = json.loads(path.read_text())
    failed = False
    exceptions = False

    def report(name, value, ok):
        nonlocal failed
        failed |= not ok
        shown = "not run" if value is None else value
        print(f"{'ok  ' if ok else 'FAIL'}  {name:<32} {shown}")

    checks = dict(MUST_BE_ZERO)
    if is_chip(Path(run_dir)):
        checks |= CHIP_MUST_BE_ZERO
    else:
        print("n/a   Density, KLayout antenna: checked on the whole chip, not on a block")
    for name, key in checks.items():
        value = metrics.get(key)
        ok = value == 0
        if name == "Max slew" and value and is_chip(Path(run_dir)):
            problems = slew_problems(Path(run_dir), metrics)
            for problem in problems:
                print(f"      {problem}")
            ok = not problems
            exceptions = ok
            value = f"{value}, all accepted exceptions" if ok else value
        report(name, value, ok)

    for kind in ("setup", "hold"):
        for corner in CORNERS:
            value = metrics.get(f"timing__{kind}__ws__corner:{corner}")
            ok = value is not None and math.isfinite(value) and value >= 0
            shown = value if value is None else f"{value:.3f} ns slack"
            report(f"{kind} {corner}", shown, ok)

    passed = "PASSED, with the exceptions above" if exceptions else "PASSED"
    print("SIGN-OFF", "FAILED" if failed else passed)
    return failed


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} RUN_DIR")
    sys.exit(main(sys.argv[1]))
