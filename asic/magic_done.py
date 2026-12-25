"""Did a Magic step run to its end?

LibreLane does not look at Magic's exit code, and it counts what it finds in the
report. If Magic is killed, the step still succeeds, and a report that was cut
short looks like one with few violations or none. So a step counts only if Magic
wrote its last message, and if log, report and metric agree on the number.
"""

import json
import re
from pathlib import Path

DRC = "magic__drc_error__count"
OVERLAPS = "magic__illegal_overlap__count"
# What a copy of a step must hold to be checked again.
EVIDENCE = [
    "*.log",
    "config.json",
    "state_out.json",
    "feedback.txt",
    "cif_scale.txt",
    "reports/*.rpt",
    "*.spice",
]


def drc_problems(step: Path, log: str, counted: int) -> list[str]:
    report = (step / "reports" / "drc.magic.rpt").read_text()
    problems = []
    done = re.search(r"^\[INFO\] DRC Checking DONE .*^\[INFO\] Saved$", log, re.M | re.S)
    if not done:
        problems.append("Magic did not reach its end")
    boxes = len(re.findall(r"^ (?:-?[\d.]+um ?){4}$", report, re.M))
    counts = {counted, boxes}
    for name, text in (("log", log), ("report", report)):
        lines = re.findall(r"^\[INFO\] COUNT: (\d+)$", text, re.M)
        if len(lines) != 1:
            problems.append(f"the {name} does not state the count")
        counts.update(map(int, lines))
    if len(counts) != 1:
        problems.append(f"different counts: {sorted(counts)}")
    return problems


def extraction_problems(step: Path, log: str, counted: int) -> list[str]:
    problems = []
    if not re.search(r"^exttospice finished\.$", log, re.M):
        problems.append("Magic did not reach its end")
    # The list of overlaps is saved after that message, so count it as well.
    feedback = (step / "feedback.txt").read_text()
    listed = len(re.findall(r'^feedback add ".*" \w+$', feedback, re.M))
    totals = re.findall(r"^Total of (\d+) (?:errors|warnings)\b", log, re.M)
    if listed != sum(map(int, totals)):
        problems.append(f"{listed} entries in feedback.txt, the log says {totals}")
    overlaps = len(re.findall(r'^feedback add "Illegal overlap', feedback, re.M))
    if overlaps != counted:
        problems.append(f"{overlaps} overlaps in feedback.txt, {counted} counted")
    netlists = list(step.glob("*.spice"))
    if len(netlists) != 1 or not re.search(r"^\.ends?\s*\Z", netlists[0].read_text(), re.M):
        problems.append("the netlist is not complete")
    return problems


def unfinished(step: Path) -> list[str]:
    """Why the result of this Magic step must not be used; empty if it may."""
    try:
        metrics = json.loads((step / "state_out.json").read_text())["metrics"]
        (log,) = (path.read_text() for path in step.glob("magic-*.log"))
        if (step / "reports").is_dir():
            problems = drc_problems(step, log, metrics[DRC])
        else:
            problems = extraction_problems(step, log, metrics[OVERLAPS])
    except (OSError, ValueError, KeyError) as error:
        problems = [f"incomplete result: {error!r}"]
    return [f"{step.name}: {problem}" for problem in problems]
