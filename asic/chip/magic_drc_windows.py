#!/usr/bin/env python3
"""Runs Magic's full DRC on the finished chip in windows, on one or more machines.

UNPROVEN: no window has finished with this script yet, and check_signoff.py does
not accept its result. See "Magic DRC in windows" in asic/README.md.

One run over the whole chip takes too long. Magic checks only a box, so here each
window gets a process of its own, and the windows overlap and cover the chip.

  magic_drc_windows.py run   GDS SHA256 OUT --pdk DIR [--part I/N] [--jobs N]
  magic_drc_windows.py merge GDS SHA256 OUT --pdk DIR

A window is given the real layout around it as far as any rule reaches. A layer
without rules (comment) covers everything, because Magic otherwise skips errors in
cells that nothing touches. Each window leaves X_Y.txt (errors), X_Y.log and
X_Y.json in OUT. Copy the files of all machines into one OUT before merging. The
merge fails if a window is missing, did not finish, or had other input.

--plant adds errors to each window, some of them inside cells, and fails unless
Magic reports all of them. Such windows are tests and are never merged.
"""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from threading import Lock

import klayout.db as kdb

AROUND = 150.0  # um of layout around a window; drc(full) reaches this far
OVERLAP = 20.0  # um shared by neighbouring windows
TOP = "chip"
# As in LibreLane's Magic.DRC, with MAGIC_GDS_FLATGLOB of the PDK.
SCRIPT = """\
crashbackups disable
locking disable
units internal
gds noduplicates true
gds readonly true
gds maskhints true
foreach glob {lvsres_* VIA_M1_* VIA_M2_* *_CELL_CORNER RSC_* *_CELL_SUB} {
    gds flatglob $glob
}
gds read $::env(CUT_GDS)
magic::suspendall
load $::env(TOP_CELL)
set scale [cif scale out]
proc place {um} {
    global scale
    box values {*}[lmap v $um {expr {round($v / $scale)}}]
}
select top cell
place $::env(COVER)
paint comment
place $::env(WINDOW)
drc euclidean on
drc style drc(full)
puts "STYLE [drc list style]"
drc check
set count 0
set file [open $::env(ERRORS) w]
foreach {why boxes} [drc listall why] {
    foreach b $boxes {
        puts $file "$why\\t[lmap v $b {format %.4f [expr {$v * $scale}]}]"
        incr count
    }
}
close $file
puts "WINDOW DONE $count"
quit -noprompt
"""


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def windows(die: kdb.DBox, size: float) -> dict[str, kdb.DBox]:
    """The boxes to check. Together they cover the die, with the overlap."""
    nx, ny = math.ceil(die.width() / size), math.ceil(die.height() / size)
    dx, dy = die.width() / nx, die.height() / ny
    return {
        f"{x}_{y}": kdb.DBox(
            die.left + x * dx, die.bottom + y * dy,
            die.left + (x + 1) * dx, die.bottom + (y + 1) * dy,
        ).enlarged(OVERLAP / 2, OVERLAP / 2)
        for y in range(ny)
        for x in range(nx)
    }  # fmt: skip


def prune(cell: kdb.Cell, box: kdb.Box, depth: int) -> None:
    """Drops what does not touch the box; for the fill, inside its cells too."""
    layout = cell.layout()
    for instance in [i for i in cell.each_inst() if not i.bbox().touches(box)]:
        instance.delete()
    for index in layout.layer_indexes():
        shapes = cell.shapes(index)
        if shapes.is_empty():
            continue
        keep = kdb.Shapes()
        for shape in shapes.each_touching(box):
            keep.insert(shape)
        shapes.clear()
        shapes.insert(keep)
    if depth:
        for instance in list(cell.each_inst()):
            if not instance.is_regular_array():
                prune(instance.cell, box.transformed(instance.trans.inverted()), depth - 1)


def plant(layout: kdb.Layout, window: kdb.DBox) -> list[list[float]]:
    """Metal1 bars that are too narrow: in the top cell and in the cells below."""
    layer = layout.layer(8, 0)
    top = layout.top_cell()
    inner = window.enlarged(-OVERLAP, -OVERLAP).to_itype(layout.dbu)
    used = kdb.Region(top.begin_shapes_rec_touching(layer, inner)).sized(400)
    places = []

    def bar(cell, trans, x, y):
        shape = kdb.Box(x, y, x + 50, y + 600)
        used.insert(shape.enlarged(400, 400))
        cell.shapes(layer).insert(shape.transformed(trans.inverted()))
        places.append(shape.to_dtype(layout.dbu))

    def spots(box, number):
        found = 0
        for step in range(4000):
            x = box.left + (step * 7919) % max(1, box.width() - 100)
            y = box.bottom + (step * 104729) % max(1, box.height() - 700)
            shape = kdb.Region(kdb.Box(x, y, x + 50, y + 600))
            if (shape & used).is_empty() and inner.contains(kdb.Point(x, y + 600)):
                yield x, y
                found += 1
                if found == number:
                    return

    for x, y in spots(inner, 5):
        bar(top, kdb.ICplxTrans(), x, y)
    # Cells placed once in the cut, largest first, and one level further down.
    placed = []
    for instance in top.each_touching_inst(inner):
        placed.append((instance.cell, instance.cplx_trans))
        if instance.cell.bbox().area() > 1e10 and not instance.is_regular_array():
            for below in instance.cell.each_inst():
                if not below.is_regular_array():
                    placed.append(
                        (below.cell, instance.cplx_trans * below.cplx_trans)
                    )
    uses = defaultdict(int)
    for cell, _ in placed:
        uses[cell.cell_index()] += 1
    placed.sort(key=lambda item: -item[0].bbox().area())
    done = 0
    for cell, trans in placed:
        box = cell.bbox().transformed(trans) & inner
        if uses[cell.cell_index()] > 1 or "fill" in cell.name or box.empty():
            continue
        for x, y in spots(box, 3):
            bar(cell, trans, x, y)
        done += 1
        if done == 6:
            break
    return [[p.left, p.bottom, p.right, p.top] for p in places]


def cut(layout, window: kdb.DBox, path: str, planted: bool, flat: bool, answer):
    """In a process of its own, because it takes the layout apart."""
    top = layout.top_cell()
    box = window.enlarged(AROUND, AROUND).to_itype(layout.dbu)
    for instance in [i for i in top.each_inst() if not i.bbox().touches(box)]:
        instance.delete()
    for instance in list(top.each_inst()):
        if instance.cell.name.endswith("_fill_pattern"):
            prune(instance.cell, box.transformed(instance.trans.inverted()), 1)
    called = {top.cell_index(), *top.called_cells()}
    layout.delete_cells(
        [c.cell_index() for c in layout.each_cell() if c.cell_index() not in called]
    )
    answer.put(plant(layout, window) if planted else [])
    answer.close()
    if flat:
        top.flatten(-1, True)
        prune(top, box, 0)
    layout.write(path)


def numbers(box: kdb.DBox) -> str:
    return f"{box.left:.3f} {box.bottom:.3f} {box.right:.3f} {box.top:.3f}"


def available_mb() -> int:
    text = Path("/proc/meminfo").read_text()
    return int(re.search(r"MemAvailable: +(\d+)", text)[1]) // 1024


def errors_of(path: Path) -> list[tuple[str, kdb.DBox]]:
    rows = [line.rsplit("\t", 1) for line in path.read_text().splitlines()]
    return [(why, kdb.DBox(*map(float, box.split()))) for why, box in rows]


def run(grid: dict, layout: kdb.Layout, args, source: dict) -> int:
    fork, cutting = get_context("fork"), Lock()
    args.out.mkdir(parents=True, exist_ok=True)
    script = args.out / "window.tcl"
    script.write_text(SCRIPT)
    die = layout.top_cell().dbbox()

    def one(name: str) -> bool:
        window = grid[name]
        base = args.out / (f"plant_{name}" if args.plant else name)
        record, errors = base.with_suffix(".json"), base.with_suffix(".txt")
        if not args.plant and record.exists():
            old = json.loads(record.read_text())
            if old.get("ok") and all(old.get(k) == v for k, v in source.items()):
                return True
        for file in (record, errors):
            file.unlink(missing_ok=True)
        gds = base.with_suffix(".gds")
        with cutting:
            while available_mb() < args.room:
                time.sleep(2)
            answer = fork.SimpleQueue()
            worker = fork.Process(
                target=cut, args=(layout, window, str(gds), args.plant, args.flat, answer)
            )
            worker.start()
            planted = answer.get()
            worker.join()
        environment = os.environ | {
            "PDK_ROOT": str(args.pdk.parent), "PDK": args.pdk.name, "MAGTYPE": "mag",
            "CUT_GDS": str(gds), "TOP_CELL": TOP, "ERRORS": str(errors),
            "COVER": numbers(die.enlarged(40, 40)), "WINDOW": numbers(window),
        }  # fmt: skip
        rc = args.pdk / f"libs.tech/magic/{args.pdk.name}.magicrc"
        command = ["magic", "-dnull", "-noconsole", "-rcfile", str(rc), str(script)]
        start, log = time.monotonic(), base.with_suffix(".log")
        with log.open("w") as out:
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=out, stderr=out, env=environment
            )
            _, status, usage = os.wait4(process.pid, 0)
            code = process.returncode = os.waitstatus_to_exitcode(status)
        text = log.read_text(errors="replace")
        done = re.search(r"^WINDOW DONE (\d+)$", text, re.M)
        found = errors_of(errors) if done and errors.exists() else []
        ok = code == 0 and worker.exitcode == 0 and bool(done)
        ok = ok and int(done[1]) == len(found) and "drc(full)" in text
        note = f"{len(found)} errors"
        if args.plant:
            hit = [
                bar for bar in planted
                if any("M1.a" in why and box.touches(kdb.DBox(*bar)) for why, box in found)
            ]  # fmt: skip
            ok = ok and len(hit) == len(planted) > 5
            note = f"{len(hit)} of {len(planted)} planted errors found"
        gds.unlink(missing_ok=True)
        result = {
            "window": name, "box": numbers(window), "ok": ok, "exit": code,
            "planted": args.plant, "errors": len(found),
            "seconds": round(time.monotonic() - start),
            "cpu_seconds": round(usage.ru_utime + usage.ru_stime),
            "peak_mb": usage.ru_maxrss // 1024,
        }  # fmt: skip
        record.write_text(json.dumps({**source, **result}) + "\n")
        print(
            f"{'ok  ' if ok else 'FAIL'}  {name:<7} {result['seconds']:6} s"
            f" {result['cpu_seconds']:6} cpu s {result['peak_mb']:6} MB  {note}",
            flush=True,
        )
        return ok

    names = args.windows or list(grid)
    if args.part:
        part, parts = map(int, args.part.split("/"))
        # Neighbours take about equally long, so deal them out in turn.
        names = names[part - 1 :: parts]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(one, names))
    print(f"{sum(results)} of {len(names)} windows finished")
    return not all(results)


def merge(grid: dict, args, source: dict) -> int:
    problems, found, seconds = [], defaultdict(kdb.Region), 0
    for name, window in grid.items():
        base = args.out / name
        try:
            record = json.loads(base.with_suffix(".json").read_text())
            errors = errors_of(base.with_suffix(".txt"))
            log = base.with_suffix(".log").read_text(errors="replace")
        except (OSError, ValueError) as error:
            problems.append(f"{name}: {error}")
            continue
        for key, value in source.items():
            if record.get(key) != value:
                problems.append(f"{name}: other {key}: {record.get(key)}")
        if record.get("planted") is not False or record.get("ok") is not True:
            problems.append(f"{name}: did not finish, or is a test")
        if record.get("box") != numbers(window):
            problems.append(f"{name}: other box")
        done = re.findall(r"^WINDOW DONE (\d+)$", log, re.M)
        if done != [str(len(errors))] or record.get("errors") != len(errors):
            problems.append(f"{name}: log, record and errors disagree")
        seconds += record.get("cpu_seconds", 0)
        for why, box in errors:
            found[why].insert(box.to_itype(0.0001))
    violations = {
        why: [str(p.bbox().to_dtype(0.0001)) for p in region.merged().each()]
        for why, region in found.items()
    }
    total = sum(map(len, violations.values()))
    result = {
        **source, "windows": len(grid), "errors": total, "violations": violations,
        "problems": problems, "cpu_seconds": seconds,
    }  # fmt: skip
    (args.out / "merged.json").write_text(json.dumps(result, indent=1) + "\n")
    for why, boxes in violations.items():
        print(f"{len(boxes):6}  {why}  {boxes[0]}")
    for problem in problems:
        print("INCOMPLETE:", problem)
    print(f"{len(grid)} windows, {total} violations")
    print("MAGIC DRC", "FAILED" if problems or total else "PASSED")
    return bool(problems or total)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=["run", "merge", "list"])
    parser.add_argument("gds", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("out", type=Path)
    parser.add_argument("--pdk", type=Path, required=True, help=".../ihp-sg13g2")
    parser.add_argument("--size", type=float, default=200, help="window in um")
    parser.add_argument("--part", help="I/N: only the I-th of N shares")
    parser.add_argument("--windows", nargs="+", help="only these, as X_Y")
    parser.add_argument("--jobs", type=int, default=4, help="windows at once")
    parser.add_argument("--room", type=int, default=2500, help="MB free to start one")
    parser.add_argument("--plant", action="store_true")
    parser.add_argument("--flat", action="store_true", help="remove the hierarchy first")
    args = parser.parse_args()
    args.gds, args.out, args.pdk = (
        path.resolve() for path in (args.gds, args.out, args.pdk)
    )
    if (found := sha256(args.gds)) != args.sha256:
        sys.exit(f"FAIL: {args.gds} has SHA-256 {found}")
    layout = kdb.Layout()
    layout.read(str(args.gds))
    if layout.top_cell().name != TOP:
        sys.exit(f"FAIL: the top cell is not {TOP}")
    grid = windows(layout.top_cell().dbbox(), args.size)
    if args.action == "list":
        for name, box in grid.items():
            print(name, numbers(box))
        return 0
    if unknown := set(args.windows or ()) - set(grid):
        sys.exit(f"FAIL: no such window: {sorted(unknown)}")
    rules = hashlib.sha256()
    for file in sorted((args.pdk / "libs.tech/magic").glob("ihp-sg13g2*")):
        rules.update(f"{file.name} {sha256(file)}\n".encode())
    version = subprocess.run(
        ["magic", "--version"], capture_output=True, text=True, check=True
    ).stdout.strip()
    source = {
        "gds": found, "rule_files": rules.hexdigest(), "magic": version,
        "script": hashlib.sha256(SCRIPT.encode()).hexdigest(), "size": args.size,
    }  # fmt: skip
    if args.action == "run":
        return run(grid, layout, args, source)
    return merge(grid, args, source)


if __name__ == "__main__":
    sys.exit(main())
