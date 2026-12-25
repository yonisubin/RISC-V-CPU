#!/usr/bin/env python3
"""Joins sign-off steps that ran side by side into one result.

  combine_signoff.py RUN OUT DRC_JSON MAXIMAL_JSON FILL_JSON SUPPLY_JSON
                     STRAP_JSON OVERLAP STEP...

RUN is the run that placed and routed the chip, up to and including post-route
timing. Each STEP is the folder of a finished step that started from its fill
insertion. DRC_JSON is the merged.json of klayout_drc.py, MAXIMAL_JSON is
the record of klayout_maximal.py, FILL_JSON and
SUPPLY_JSON are the records of check_fill.py and check_supplies.py, STRAP_JSON is
the one of strap_spacing.py. OVERLAP is
the folder of Magic.SpiceExtraction with MAGIC_EXT_USE_GDS, on the layout with or
without fill, or the record of pad_ring.py, or both with a comma between them:
then the extraction of the whole chip decides. OUT can then be given to
pad_slew.tcl and check_signoff.py.

A Magic.DRC step that ran with magic_drc_reduced.yaml is kept apart from the full
one, which check_signoff.py asks for by default. Both may be given.

It fails if a step started from another layout, if two steps disagree, or if
Magic did not run to its end.
"""

import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from magic_done import EVIDENCE, unfinished  # noqa: E402

# Steps that must have seen the finished layout, with seal ring and metal fill.
ON_FILLED = ("klayout-density", "klayout-antenna", "magic-drc")
NEEDED = {*ON_FILLED, "klayout-xor", "magic-spiceextraction", "netgen-lvs"}


def sha256(path) -> str:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def step_name(step: Path) -> str:
    return step.name.split("-", 1)[1]


def last(run: Path, name: str) -> Path:
    steps = sorted(run.glob(f"*-{name}"), key=lambda p: int(p.name.split("-")[0]))
    if not steps:
        sys.exit(f"FAIL: no {name} in {run}")
    return steps[-1]


def main(
    run: str,
    out: str,
    drc: str,
    maximal: str,
    fill: str,
    supply: str,
    straps: str,
    overlaps: str,
    *steps: str,
) -> int:
    run, out = Path(run), Path(out)
    base = load(last(run, "openroad-fillinsertion") / "state_out.json")
    timing = load(last(run, "openroad-stapostpnr") / "state_out.json")
    layout = {view: sha256(base[view]) for view in ("def", "pnl", "nl")}
    problems = [
        f"timing: other {view}"
        for view, value in layout.items()
        if sha256(timing[view]) != value
    ]

    pins = last(run, "odb-reportdisconnectedpins")

    magic = {}  # folder in OUT: the step
    changes = {}
    final_gds = None
    seen = set()
    reduced = None

    def add(who: str, metrics: dict):
        for key, value in metrics.items():
            if key in base["metrics"] and base["metrics"][key] == value:
                continue
            if key in changes and changes[key][1] != value:
                problems.append(f"{key}: {changes[key]} but {who} has {value}")
            changes[key] = (who, value)

    add("timing", timing["metrics"])
    for step in map(Path, steps):
        name = step_name(step)
        if name.startswith("magic-"):
            if why := unfinished(step):
                problems += why
                continue
        try:
            before, after = load(step / "state_in.json"), load(step / "state_out.json")
        except (OSError, ValueError) as error:
            problems.append(f"{step} did not finish: {error}")
            continue
        for view, value in layout.items():
            if sha256(before[view]) != value:
                problems.append(f"{step}: other {view}")
        if name in ON_FILLED:
            gds = sha256(before["gds"])
            final_gds = final_gds or (gds, before["gds"])
            if gds != final_gds[0]:
                problems.append(f"{step}: other GDS")
        if name == "magic-drc":
            if load(step / "config.json").get("MAGIC_DRC_MAGLEFS"):
                errors = after["metrics"]["magic__drc_error__count"]
                reduced = {"gds": sha256(before["gds"]), "errors": errors}
                magic["magic-drc-reduced"] = step
                continue
        if name in ("magic-drc", "magic-spiceextraction"):
            magic[step.name] = step
        seen.add(name)
        # Only what this step measured, not what it was handed.
        own = {
            key: value
            for key, value in after["metrics"].items()
            if key not in before["metrics"] or before["metrics"][key] != value
        }
        add(str(step), own)
    if "magic-drc" not in seen:
        # check_signoff.py decides whether that may be.
        print("note:", "only the reduced" if reduced else "no", "Magic DRC was given")
        seen.add("magic-drc")
    problems += [f"no {name} step given" for name in sorted(NEEDED - seen)]

    result = load(Path(drc))
    if final_gds and result["gds"] != final_gds[0]:
        problems.append("KLayout DRC: other GDS")
    problems += [f"KLayout DRC: {problem}" for problem in result["problems"]]
    add("KLayout DRC", {"klayout__drc_error__count": result["total"]})

    # Results on the real layout that LibreLane has no metric for. The check
    # script compares their GDS again.
    fill, supply, overlap = load(Path(fill)), load(Path(supply)), None
    for given in map(Path, sorted(overlaps.split(","), key=lambda p: Path(p).is_dir())):
        overlap = given  # a folder, so the whole chip, comes last
    if overlap.is_dir():
        problems += unfinished(overlap)
        if load(overlap / "config.json").get("MAGIC_EXT_USE_GDS") is not True:
            problems.append(f"{overlap} did not read the GDS")
        overlap = {
            "method": "whole chip",
            "gds": sha256(load(overlap / "state_in.json")["gds"]),
            "errors": load(overlap / "state_out.json")["metrics"][
                "magic__illegal_overlap__count"
            ],
        }
    else:
        overlap = load(overlap)
    checks = {
        "fill": fill,
        "supplies": supply,
        "straps": load(Path(straps)),
        "maximal": load(Path(maximal)),
        "overlaps": overlap,
        **({"reduced_magic_drc": reduced} if reduced else {}),
    }

    for problem in problems:
        print("FAIL:", problem)
    if problems:
        return 1
    out.mkdir(parents=True)
    shutil.copy(run / "resolved.json", out)
    shutil.copytree(
        last(run, "openroad-stapostpnr"), out / last(run, "openroad-stapostpnr").name
    )
    for name, step in magic.items():
        for pattern in EVIDENCE:
            for file in step.glob(pattern):
                target = out / name / file.relative_to(step)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(file, target)
    (out / pins.name).mkdir()
    shutil.copy(pins / "full_disconnected_pins_table.txt", out / pins.name)
    views = {**timing, "gds": final_gds[1]}
    for view in ("odb", "sdc", "nl", "pnl", "def", "gds"):
        (out / "final" / view).mkdir(parents=True)
        shutil.copy(views[view], out / "final" / view)
    for corner, path in timing["spef"].items():
        folder = out / "final" / "spef" / corner.strip("*")
        folder.mkdir(parents=True)
        shutil.copy(path, folder)
    metrics = base["metrics"] | {key: value for key, (_, value) in changes.items()}
    (out / "final" / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    text = json.dumps(checks, indent=2) + "\n"
    (out / "final" / "chip_checks.json").write_text(text)
    print(f"{len(steps)} steps joined in {out}, GDS {final_gds[0]}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 10:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
