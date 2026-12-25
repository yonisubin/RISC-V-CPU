#!/usr/bin/env python3
"""Checks a LibreLane run directory against the sign-off criteria.

A metric that is missing counts as a failure: LibreLane can skip a check with
only a warning, and a check that did not run must not look like a pass.

  check_signoff.py [--reduced-magic-drc | --magic-drc-windows] RUN_DIR

The option accepts Magic's DRC with the SRAMs as outlines while the full one has
not finished. A full one that did finish always decides. The second option asks for
the merged record of chip/magic_drc_windows.py in RUN_DIR/final/magic_windows.json,
which may stand for a Magic DRC step that did not run. See asic/README.md.
"""

import hashlib
import json
import math
import re
import sys
from pathlib import Path

from magic_done import unfinished

# Only the chip flow adds metal fill, so only there do these mean anything.
CHIP_MUST_BE_ZERO = {
    "Density": "klayout__density_error__count",
    "KLayout antenna": "klayout__antenna_error__count",
}

# LibreLane does not notice when Magic is killed; see magic_done.py.
# Errors that the windows script must have planted, and Magic found.
PLANTED = [
    *(f"Metal{n} width" for n in (1, 3, 5)),
    *(f"Metal{n} spacing" for n in (2, 4)),
    "GatPoly width",
    "Activ width",
    "NWell width",
    "Via2 enclosure",
]
PLANTED_AT_SRAMS = [f"SRAM Metal{n} spacing" for n in (2, 3, 4)]
MAGIC_STEPS = {
    "Magic DRC": "magic-drc",
    "Illegal overlaps": "magic-spiceextraction",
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
SLEW_EXCEPTIONS = {f"gen_gpio[{i}].u_pad/pad": 3.60 for i in (2, 4)}
PAD_SLEW_LIMIT = 3.50

# IHP's second KLayout deck, sg13g2_maximal.drc: how many rules it has, how many of
# them are only recommended, and the accepted violations, explained in
# asic/README.md, by rule, place and number. Anything else fails.
MAXIMAL_RULES, MAXIMAL_RECOMMENDED = 272, 7
MAXIMAL_EXCEPTIONS = {
    "Pad.d1R": {
        "bondpad_70x70_novias to sg13g2_Filler200": 36,
        "bondpad_70x70_novias to sg13g2_IOPadInOut30mA": 17,
        "bondpad_70x70_novias to sg13g2_IOPadIn": 3,
        "bondpad_70x70_novias to sg13g2_IOPadVdd": 4,
        "bondpad_70x70_novias to sg13g2_IOPadVss": 4,
        "bondpad_70x70_novias to sg13g2_IOPadIOVdd": 4,
        "bondpad_70x70_novias to sg13g2_IOPadIOVss": 4,
    }
}

# The one pin that is open on purpose: the input side of the output-only pad.
OPEN_PIN = "u_pad_uart_tx/p2c"


# The default in IHP's cell library. Antenna diodes count as loads there, so on
# the nets that the report lists, only the gates are held to it.
FANOUT_LIMIT = 8
DIODE = re.compile(r"ANTENNA_\w+$")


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


def fanout_problems(run_dir: Path, count: int) -> list[str]:
    """No listed net may drive more than FANOUT_LIMIT gates, without diodes."""
    reports = sorted(
        run_dir.glob("*-openroad-stapostpnr"), key=lambda p: int(p.name.split("-")[0])
    )
    try:
        text = (reports[-1] / CORNERS[-1] / "checks.rpt").read_text()
        (netlist,) = (run_dir / "final" / "nl").glob("*.v")
        cells = netlist.read_text()
    except (OSError, IndexError, ValueError):
        return ["no fanout report or netlist"]
    section = re.search(r"^max fanout$(.*?)(?=^max |^=====|\Z)", text, re.M | re.S)
    # The slack column is empty where it is -1.
    rows = re.findall(
        r"^(\S+)/(\w+)\s+\d+\s+(\d+)\s+(?:-\d+\s+)?\(VIOLATED\)",
        section[1] if section else "",
        re.M,
    )
    problems = []
    if len(rows) != count:
        problems.append(f"{count} counted, {len(rows)} listed")

    pins = {}  # (cell, pin): net
    loads = {}  # net: names of the cells on it
    cell_text = r"^\s*\w+\s+(\\\S+|\w+)\s*\((\s*\..*?)\);"
    for cell in re.finditer(cell_text, cells, re.M | re.S):
        name = cell[1].replace("\\", "")
        for pin, value in re.findall(r"\.(\w+)\s*\(([^()]*)\)", cell[2]):
            # A bus pin has a list of nets: {a, b, c}.
            for net in value.strip().strip("{}").split(","):
                net = net.strip()
                pins[name, pin] = net
                loads.setdefault(net, []).append(name)
    for cell, pin, total in rows:
        cell = cell.replace("\\", "")
        on_net = list(loads.get(pins.get((cell, pin)), []))
        if cell in on_net:
            on_net.remove(cell)
        if len(on_net) != int(total):
            problems.append(f"{cell}: {total} loads reported, {len(on_net)} in netlist")
        gates = [name for name in on_net if not DIODE.match(name)]
        if len(gates) > FANOUT_LIMIT:
            problems.append(f"{cell} drives {len(gates)} gates")
    return problems


def open_pin_problems(run_dir: Path, metrics: dict) -> list[str]:
    """The report must list OPEN_PIN and nothing else."""
    try:
        (report,) = run_dir.glob(
            "*-odb-reportdisconnectedpins/full_disconnected_pins_table.txt"
        )
        text = report.read_text()
    except (OSError, ValueError):
        return ["no report of the disconnected pins, or more than one"]
    pins = []
    for line in text.splitlines():
        if line.startswith("│"):
            _, power, signal = line.strip("│").split("│")[::2]
            pins += [*power.split(), *signal.split()]
    problems = [f"{pin} is open" for pin in pins if pin != OPEN_PIN]
    if OPEN_PIN not in pins:
        problems.append(f"{OPEN_PIN} is not in the report")
    count = metrics.get("design__disconnected_pin__count")
    if count != len(pins):
        problems.append(f"{count} counted, {len(pins)} listed")
    return problems


def layout_problems(run_dir: Path, metrics: dict) -> dict[str, tuple[object, bool]]:
    """The checks on the chip's real layout, each tied to the final GDS."""
    names = {
        "fill": "Fill complete, nothing else changed",
        "supplies": "Supplies traced through pads",
        "overlaps": "Illegal overlaps in the GDS",
    }
    try:
        checks = json.loads((run_dir / "final" / "chip_checks.json").read_text())
        (gds,) = (run_dir / "final" / "gds").glob("*.gds")
        with gds.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
    except (OSError, ValueError):
        return {name: (None, False) for name in names.values()}
    # The overlap check may use the layout from before the fill, but only if the
    # fill check has shown that the fill changed nothing in it.
    same = {digest}
    fill = checks.get("fill", {})
    if fill.get("gds") == digest and fill.get("errors") == 0:
        same.add(fill.get("unfilled"))
    results = {}
    for key, name in names.items():
        check = checks.get(key, {})
        allowed = same if key == "overlaps" else {digest}
        if "errors" not in check:
            results[name] = (None, False)
        elif check.get("gds") not in allowed:
            results[name] = ("other GDS", False)
        else:
            results[name] = (check["errors"], check["errors"] == 0)
    # Either method will do. The one on the pad ring relies on where the overlaps
    # on the outlines lie, so it must have seen the very ones counted by LVS.
    method = checks.get("overlaps", {}).get("method")
    value, ok = results[names["overlaps"]]
    if method == "pad ring" and ok:
        ok = checks["overlaps"].get("outline") == metrics.get(
            "magic__illegal_overlap__count"
        )
        value = "0, pad ring from Metal2 up" if ok else "other outlines"
    elif method != "whole chip" and ok:
        value, ok = f"unknown method {method}", False
    results[names["overlaps"]] = (value, ok)
    return results


def magic_problems(run_dir: Path, name: str, key: str, metrics: dict) -> list[str]:
    """Did the last Magic step of this name end, and is the metric from it?"""
    steps = sorted(run_dir.glob(f"*-{name}"), key=lambda p: int(p.name.split("-")[0]))
    if not steps:
        return [f"no folder of {name}"]
    problems = unfinished(steps[-1])
    if not problems:
        state = json.loads((steps[-1] / "state_out.json").read_text())
        if state["metrics"][key] != metrics.get(key):
            problems.append(f"{name}: the metric is not from this step")
    return problems


def strap_problems(run_dir: Path) -> list[str]:
    """TM2.bR on the power straps, which trim_straps.py is there to meet."""
    try:
        checks = json.loads((run_dir / "final" / "chip_checks.json").read_text())
        (gds,) = (run_dir / "final" / "gds").glob("*.gds")
        with gds.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        record = checks["straps"]
        if record["gds"] != digest or record["rule"] != "TM2.bR":
            return ["TM2.bR: other GDS or rule"]
        return [f"TM2.bR broken at {place['box']}" for place in record["places"]]
    except (OSError, ValueError, KeyError, TypeError):
        return ["TM2.bR: not checked"]


def maximal_results(run_dir: Path) -> dict[str, tuple[object, bool]]:
    """Required and recommended rules of the second deck, counted apart."""
    names = "KLayout second deck", "Second deck, recommended rules"
    try:
        checks = json.loads((run_dir / "final" / "chip_checks.json").read_text())
        (gds,) = (run_dir / "final" / "gds").glob("*.gds")
        with gds.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        record = checks["maximal"]
        counts, found = record["rules"], record["violations"]
        soft = set(record["recommended"])
        if record["gds"] != digest:
            return {name: ("other GDS", False) for name in names}
        complete = (
            not record["problems"]
            and len(counts) == MAXIMAL_RULES
            and len(soft) == MAXIMAL_RECOMMENDED
            and soft <= set(counts)
        )
        # A rule counts as broken if either the log or the report says so.
        broken = {rule for rule in counts if counts[rule] != 0 or found.get(rule)}
        broken |= set(found) | set(MAXIMAL_EXCEPTIONS)
    except (OSError, ValueError, KeyError, TypeError):
        return {name: (None, False) for name in names}
    results = {}
    for name, rules in zip(names, (broken - soft, broken & soft)):
        bad = sorted(
            rule
            for rule in rules
            if not found.get(rule) or found[rule] != MAXIMAL_EXCEPTIONS.get(rule)
        )
        value = f"violated: {', '.join(bad)}" if bad else 0
        if rules and not bad:
            value = f"accepted: {', '.join(sorted(rules))}"
        if not complete:
            value = f"incomplete, {value}" if bad else "incomplete"
        results[name] = (value, complete and not bad)
    return results


def reduced_magic_drc(run_dir: Path) -> tuple[object, bool]:
    """Magic's DRC with the SRAMs as outlines, on the final GDS."""
    try:
        checks = json.loads((run_dir / "final" / "chip_checks.json").read_text())
        (gds,) = (run_dir / "final" / "gds").glob("*.gds")
        with gds.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        check = checks["reduced_magic_drc"]
        if check["gds"] != digest:
            return "other GDS", False
        if unfinished(run_dir / "magic-drc-reduced"):
            return "Magic did not finish", False
        return check["errors"], check["errors"] == 0
    except (OSError, ValueError, KeyError):
        return None, False


def magic_drc_windows(run_dir: Path) -> tuple[object, bool]:
    """Magic's DRC in flat windows on the final GDS: the merged record."""
    script = Path(__file__).resolve().parent / "chip" / "magic_drc_windows.py"
    try:
        record = json.loads((run_dir / "final" / "magic_windows.json").read_text())
        (gds,) = (run_dir / "final" / "gds").glob("*.gds")
        digests = {}
        for key, path in (("gds", gds), ("script", script)):
            with path.open("rb") as file:
                digests[key] = hashlib.file_digest(file, "sha256").hexdigest()
        for key, value in digests.items():
            if record[key] != value:
                return f"other {key}", False
        if not record["complete"] or record["invalid"] or record["windows"] < 1:
            return "windows are missing", False
        needed = PLANTED + (PLANTED_AT_SRAMS if is_chip(run_dir) else [])
        absent = [kind for kind in needed if not record["planted"].get(kind)]
        if absent or record["planted_missed"] or not record["planted_windows"]:
            return "not proven with planted errors", False
        errors = len(record["errors"])
        return errors, errors == 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, False


def main(run_dir: str, reduced_magic=False, windows=False) -> int:
    path = Path(run_dir) / "final" / "metrics.json"
    if not path.is_file():
        print(f"FAIL: {path} not found; the flow did not finish")
        return 1
    metrics = json.loads(path.read_text())
    failed = False
    exceptions = False
    reduced = False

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
        if name in MAGIC_STEPS and value is not None:
            problems = magic_problems(Path(run_dir), MAGIC_STEPS[name], key, metrics)
            for problem in problems:
                print(f"      {problem}")
            if problems:
                report(name, f"{value}, but Magic did not finish", False)
                continue
        if name == "Magic DRC" and windows:
            count, fine = magic_drc_windows(Path(run_dir))
            report("Magic DRC in flat windows", count, fine)
            if value is None:
                continue
        if name == "Magic DRC" and value is None and reduced_magic:
            value, ok = reduced_magic_drc(Path(run_dir))
            if ok:
                name, value = "Magic DRC: reduced", "0, SRAM interiors not checked"
                reduced = True
        if name == "Illegal overlaps" and value and is_chip(Path(run_dir)):
            # Counted on the pads' outlines; see asic/README.md.
            print(f"note  {'Overlaps on outlines':<32} {value}, judged in the GDS")
            continue
        if name == "Disconnected pins" and is_chip(Path(run_dir)):
            problems = open_pin_problems(Path(run_dir), metrics)
            for problem in problems:
                print(f"      {problem}")
            ok = value == 1 and not problems
            exceptions |= ok
            value = f"{value}, only {OPEN_PIN}" if ok else value
        if name == "Max slew" and value and is_chip(Path(run_dir)):
            problems = slew_problems(Path(run_dir), metrics)
            for problem in problems:
                print(f"      {problem}")
            ok = not problems
            exceptions |= ok
            value = f"{value}, all accepted exceptions" if ok else value
        report(name, value, ok)

    fanout = metrics.get("design__max_fanout_violation__count")
    if fanout and is_chip(Path(run_dir)):
        problems = fanout_problems(Path(run_dir), fanout)
        for problem in problems:
            print(f"      {problem}")
        ok = not problems
        exceptions |= ok
        text = f"{fanout} nets, at most {FANOUT_LIMIT} gates, rest antenna diodes"
        report("Max fanout", text if ok else fanout, ok)
    else:
        report("Max fanout", fanout, fanout == 0)

    if is_chip(Path(run_dir)):
        for name, (value, ok) in layout_problems(Path(run_dir), metrics).items():
            report(name, value, ok)
        for name, (value, ok) in maximal_results(Path(run_dir)).items():
            report(name, value, ok)
            exceptions |= str(value).startswith("accepted")
        problems = strap_problems(Path(run_dir))
        for problem in problems:
            print(f"      {problem}")
        report("Power straps, recommended rule", len(problems), not problems)

    for kind in ("setup", "hold"):
        for corner in CORNERS:
            value = metrics.get(f"timing__{kind}__ws__corner:{corner}")
            ok = value is not None and math.isfinite(value) and value >= 0
            shown = value if value is None else f"{value:.3f} ns slack"
            report(f"{kind} {corner}", shown, ok)

    passed = "PASSED, with the exceptions above" if exceptions else "PASSED"
    if reduced:
        passed += ". Magic DRC: reduced, SRAM interiors not checked"
    if windows:
        passed += ". Magic DRC: in flat windows"
        if is_chip(Path(run_dir)):
            passed += (
                "; in the SRAMs it saw only the Metal1 to Metal4 shapes within 15 um "
                "of the edge"
            )
    print("SIGN-OFF", "FAILED" if failed else passed)
    return failed


if __name__ == "__main__":
    arguments = sys.argv[1:]
    options = ["--reduced-magic-drc", "--magic-drc-windows"]
    chosen = [option in arguments for option in options]
    arguments = [value for value in arguments if value not in options]
    if len(arguments) != 1 or arguments[0].startswith("-") or all(chosen):
        sys.exit(f"usage: {sys.argv[0]} [{' | '.join(options)}] RUN_DIR")
    sys.exit(main(arguments[0], *chosen))
