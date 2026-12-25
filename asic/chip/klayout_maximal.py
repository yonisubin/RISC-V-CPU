#!/usr/bin/env python3
"""Runs IHP's second KLayout DRC deck, sg13g2_maximal.drc, in parts.

  klayout_maximal.py run   GDS SHA256 PARTS --pdk DIR [--rules PREFIX ...] [--jobs N]
  klayout_maximal.py merge GDS SHA256 PARTS --pdk DIR

One run of the whole deck needs too much memory on this chip. A part is the deck
with some rules, and the helper layers only they need, left out. PREFIX is a rule
name or the part of it before the first dot; each PREFIX is one part, and the
default is all. A part leaves NAME.drc (the script), NAME.out (the output),
NAME.lyrdb and NAME.json in PARTS. Copy the files of all machines into one folder
before merging.

Parts that were cut by another script need stamp_parts.py first.

"merge" does not trust the parts. Each script must consist of unchanged statements
of the deck, in their order, with every helper layer it uses, and every rule of
the deck must have a result. It writes maximal.json for check_signoff.py.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import klayout.db as kdb
from klayout_drc import RUNSET, rules_hash, sha256

DECK = RUNSET.parent / "rule_decks/sg13g2_maximal.drc"
RECORD = "maximal.json"
DONE = "KLayout DRC run for maximum ruleSet completed"
OUTPUT = re.compile(r'\.output\("([^"]+)"')
COUNT = re.compile(r"^Rule (\S+): (\d+) error\(s\)$", re.M)
DEFINED = re.compile(r"^([A-Za-z_]\w*) = ", re.M)
# Rules whose violations are recorded by the two cells they lie between, not by the
# cell that KLayout reports. For each side the GDS layers whose overlap counts.
SIDES = {"Pad.d1R": (((9, 0), (41, 0)), ((1, 0),))}
EDGES = re.compile(r"edge-pair: \((.+?);(.+?)\)[/|]\((.+?);(.+?)\)$")
SWITCH = re.compile(r"if \$(filler|latchUp|recommended)Rules$")


def statements(text: str) -> list[str]:
    """The top-level statements, with those in "if $..Rules" as if outside it."""
    found, rule, switch = [], False, False
    for line in text.splitlines():
        line = line.rstrip()
        if rule:
            found[-1] += "\n" + line
            rule = not re.match(r"\s*end\.\(\)", line)
        elif not line or line.lstrip().startswith("#"):
            continue
        elif re.match(r"\s*-> ", line) and (switch or line[0] == "-" or found):
            found.append(line)
            rule = True
        elif SWITCH.match(line):
            switch = True
        elif switch and line == "end":
            switch = False
        elif re.match(r"\s|end\b|else\b|elsif\b|when\b", line) and found:
            found[-1] += "\n" + line
        else:
            found.append(line)
    return found


def recommended(text: str) -> list[str]:
    blocks = re.findall(r"^if \$recommendedRules$(.*?)^end$", text, re.M | re.S)
    return [rule for block in blocks for rule in OUTPUT.findall(block)]


def rule_of(statement: str) -> str | None:
    names = OUTPUT.findall(statement)
    if len(names) > 1:
        sys.exit(f"FAIL: one statement with the rules {names}")
    return names[0] if names else None


def helpers(statement: str, names: set[str]) -> tuple[set[str], set[str]]:
    """The helper layers that a statement uses, and those that it defines."""
    # Names in a string count only where Ruby puts their value into it.
    values = " ".join(re.findall(r"#\{([^}]*)\}", statement))
    code = re.sub(r'"[^"]*"|\'[^\']*\'', "", statement) + " " + values
    own = set(DEFINED.findall(statement))
    local = set(re.findall(r"\b(\w+) = ", code)) - own
    for head in re.findall(r"-> \(;([^)]*)\)", code):
        local |= {name.strip() for name in head.split(",")}
    used = set(re.findall(r"(?<![\w.$@:])[A-Za-z_]\w*", code)) & names
    return used - own - local, own


class Deck:
    def __init__(self, pdk: Path):
        text = (pdk / DECK).read_text()
        self.all = statements(text)
        self.recommended = recommended(text)
        self.rules = [rule for s in self.all if (rule := rule_of(s))]
        names = [name for s in self.all for name in DEFINED.findall(s)]
        self.names = set(names)
        if len(set(self.rules)) != len(self.rules) or len(self.names) != len(names):
            sys.exit("FAIL: a rule or a helper layer has two definitions in the deck")
        # Helper layers stand between this line and the first rule. The rest, before
        # it and after the rules, belongs in every part.
        self.first = self.all.index("$start_time = Time.now")
        self.last = max(n for n, s in enumerate(self.all) if rule_of(s))

    def optional(self, number: int) -> bool:
        """Is this statement a rule or a helper layer?"""
        statement = self.all[number]
        return self.first < number <= self.last and bool(
            rule_of(statement) or DEFINED.match(statement)
        )

    def part(self, rules: list[str]) -> str:
        """The deck with these rules only."""
        needed, kept = set(), []
        for number in range(len(self.all) - 1, -1, -1):
            statement = self.all[number]
            rule = rule_of(statement)
            used, own = helpers(statement, self.names)
            if rule in rules if rule else (
                not self.optional(number) or own & needed
            ):
                kept.append(statement)
                needed |= used
        return "\n".join(reversed(kept)) + "\n"

    def problems(self, script: str) -> list[str]:
        """Is the script the deck, with nothing but rules and helpers left out?"""
        part, position = statements(script), 0
        for statement in part:
            try:
                position = self.all.index(statement, position) + 1
            except ValueError:
                return [f"not in the deck, or out of order: {statement[:80]!r}"]
        fixed = [s for number, s in enumerate(self.all) if not self.optional(number)]
        missing = Counter(fixed) - Counter(part)
        problems = [f"left out: {statement[:80]!r}" for statement in missing]
        defined = set()
        for statement in part:
            used, own = helpers(statement, self.names)
            if lost := used - defined:
                problems.append(f"undefined helper: {sorted(lost)}")
            defined |= own
        return problems


def available_mb() -> int:
    text = Path("/proc/meminfo").read_text()
    return int(re.search(r"MemAvailable: +(\d+)", text)[1]) // 1024


def run_part(name: str, rules: list[str], deck: Deck, args, source: dict) -> bool:
    files = {end: args.parts / f"{name}.{end}" for end in ("drc", "out", "lyrdb")}
    record = args.parts / f"{name}.json"
    for file in (*files.values(), record):
        file.unlink(missing_ok=True)
    files["drc"].write_text(deck.part(rules))
    command = ["klayout", "-b", "-zz", "-r", str(files["drc"])]
    for key, value in {
        "input": args.gds.resolve(),
        "topcell": args.top,
        "report": files["lyrdb"].resolve(),
        "log": (args.parts / f"{name}.log").resolve(),
        "run_mode": "deep",
        "threads": args.threads,
        "no_recommended": "false",
    }.items():
        command += ["-rd", f"{key}={value}"]
    while available_mb() < args.room:
        time.sleep(3)
    start = time.monotonic()
    with files["out"].open("w") as out:
        process = subprocess.Popen(
            command, stdout=out, stderr=out, stdin=subprocess.DEVNULL
        )
        _, status, usage = os.wait4(process.pid, 0)
        code = process.returncode = os.waitstatus_to_exitcode(status)
    text = files["out"].read_text(errors="replace")
    ok = code == 0 and DONE in text and files["lyrdb"].is_file()
    result = {
        "part": name,
        "ok": ok,
        "exit": code,
        "script": sha256(files["drc"]),
        "seconds": round(time.monotonic() - start),
        "peak_mb": usage.ru_maxrss // 1024,
    }
    record.write_text(json.dumps({**source, **result}) + "\n")
    hits = sum(int(count) for _, count in COUNT.findall(text))
    print(
        f"{'ok  ' if ok else 'FAIL'}  {name:<10} {result['seconds']:6} s"
        f"  {result['peak_mb']:6} MB  exit {code}  {hits} errors",
        flush=True,
    )
    return ok


def run(deck: Deck, args, source: dict) -> int:
    parts = {}
    for want in args.rules or dict.fromkeys(r.split(".")[0] for r in deck.rules):
        parts[want] = [r for r in deck.rules if want in (r, r.split(".")[0])]
        if not parts[want]:
            sys.exit(f"FAIL: no rule {want}")
    args.parts.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(
            pool.map(lambda p: run_part(p, parts[p], deck, args, source), parts)
        )
    if sha256(args.gds) != args.sha256:
        sys.exit("FAIL: the GDS changed during the run")
    print(f"{sum(results)} of {len(parts)} parts finished")
    return not all(results)


def side(layout: kdb.Layout, edge: kdb.DEdge, layers: tuple) -> str:
    """The cell in the top cell whose shapes on these layers have this edge."""
    # Look at the middle of the edge, a little to both sides of it.
    middle = kdb.DPoint((edge.x1 + edge.x2) / 2, (edge.y1 + edge.y2) / 2)
    box = kdb.DBox(middle, middle).enlarged(0.005, 0.005)
    found = set()
    for instance in layout.top_cell().each_touching_inst(box):
        area = None
        for layer in layers:
            index = layout.find_layer(*layer)
            inner = instance.dcplx_trans.inverted() * box
            shapes = kdb.Region(
                instance.cell.begin_shapes_rec_touching(index, inner)
            ).transformed(instance.cplx_trans)
            area = shapes if area is None else area & shapes
        if not (area & kdb.Region(box.to_itype(layout.dbu))).is_empty():
            found.add(instance.cell.name)
    return "+".join(sorted(found)) or "?"


def cell_pairs(layout: kdb.Layout, report: Path, rule: str) -> Counter:
    """The violations of a rule in SIDES, by the cells they lie between."""
    pairs = Counter()
    for item in ET.parse(report).getroot().iterfind("items/item"):
        if item.findtext("category").strip("'") != rule:
            continue
        label = "?"
        match = EDGES.match(item.findtext("values/value") or "")
        if match and item.findtext("cell") == layout.top_cell().name:
            ends = [kdb.DPoint(*map(float, end.split(","))) for end in match.groups()]
            edges = kdb.DEdge(ends[0], ends[1]), kdb.DEdge(ends[2], ends[3])
            label = " to ".join(
                side(layout, *pair) for pair in zip(edges, SIDES[rule], strict=True)
            )
        pairs[label] += int(item.findtext("multiplicity") or 1)
    return pairs


def read_part(record: Path, deck: Deck, source: dict, top: str):
    """The rules of one part with their counts, and what is wrong with it."""
    script = record.with_suffix(".drc")
    try:
        data = json.loads(record.read_text())
        text = script.read_text()
        out = record.with_suffix(".out").read_text(errors="replace")
        root = ET.parse(record.with_suffix(".lyrdb")).getroot()
    except (OSError, ValueError, ET.ParseError) as error:
        return {}, {}, [str(error)], {}
    problems = []
    if data.get("ok") is not True or data.get("exit", 0) != 0 or DONE not in out:
        problems.append("did not finish")
    if data.get("script") != sha256(script):
        problems.append("another script ran")
    for key, value in source.items():
        if data.get(key) != value:
            problems.append(f"other {key}: {data.get(key)}")
    if root.findtext("top-cell") != top:
        problems.append("other top cell")
    problems += deck.problems(text)

    lines = Counter(rule for rule, _ in COUNT.findall(out))
    counts = Counter()
    for rule, count in COUNT.findall(out):
        counts[rule] += int(count)
    expected = set()
    for statement in statements(text):
        if rule := rule_of(statement):
            expected.add(rule)
            # A rule that collects several results prints a line for each.
            several = ".each { |result| result.output(" in statement
            if lines[rule] < 2 if several else lines[rule] != 1:
                problems.append(f"{rule}: {lines[rule]} result lines")
    if extra := set(lines) - expected:
        problems.append(f"not in the script: {sorted(extra)}")
    items = {}
    for item in root.iterfind("items/item"):
        rule = item.findtext("category").strip("'")
        number = int(item.findtext("multiplicity") or 1)
        items.setdefault(rule, Counter())[item.findtext("cell")] += number
    categories = {c.findtext("name") for c in root.iterfind("categories/category")}
    if lost := expected - categories:
        problems.append(f"not in the report: {sorted(lost)}")
    # The two may count differently, but must agree on whether there is anything.
    for rule in sorted(expected | set(items)):
        if bool(counts[rule]) != bool(items.get(rule)):
            problems.append(f"{rule}: output and report disagree")
    return {rule: counts[rule] for rule in expected}, items, problems, data


def merge(deck: Deck, args, source: dict) -> int:
    counts, places, problems, times = {}, {}, [], {}
    layout = None
    for file in sorted(args.parts.glob("*.json")):
        if file.name == RECORD:
            continue
        part, items, wrong, data = read_part(file, deck, source, args.top)
        problems += [f"{file.stem}: {text}" for text in wrong]
        if data:
            times[file.stem] = [data.get("seconds"), data.get("peak_mb")]
        for rule, cells in items.items():
            if rule in SIDES:
                if layout is None:
                    layout = kdb.Layout()
                    layout.read(str(args.gds))
                cells = cell_pairs(layout, file.with_suffix(".lyrdb"), rule)
            places[rule] = dict(cells)
        if wrong:
            continue
        for rule, count in part.items():
            if counts.setdefault(rule, count) != count:
                problems.append(f"{rule}: two parts disagree")
    problems += [f"no result for {rule}" for rule in deck.rules if rule not in counts]
    result = {
        **source,
        "deck": DECK.name,
        "rules": counts,
        "recommended": deck.recommended,
        "violations": places,
        "problems": problems,
        "parts": times,
    }
    (args.parts / RECORD).write_text(json.dumps(result, indent=1) + "\n")
    for rule, cells in places.items():
        note = "recommended" if rule in deck.recommended else ""
        print(f"{rule:<18} {sum(cells.values()):6} {note:<12} {cells}")
    for problem in problems:
        print("INCOMPLETE:", problem)
    hit = [rule for rule in counts if counts[rule]]
    soft = [rule for rule in hit if rule in deck.recommended]
    print(f"{len(times)} parts, {len(counts)} of {len(deck.rules)} rules have a result")
    print(f"violated: {len(hit) - len(soft)} rules, and {len(soft)} recommended ones")
    print("DECK", "INCOMPLETE" if problems else "COMPLETE")
    return bool(problems or hit)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=["run", "merge"])
    parser.add_argument("gds", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("parts", type=Path)
    parser.add_argument("--pdk", type=Path, required=True, help=".../ihp-sg13g2")
    parser.add_argument("--top", default="chip")
    parser.add_argument("--rules", nargs="+", metavar="PREFIX", help="default: all")
    parser.add_argument("--jobs", type=int, default=3, help="parts at once")
    parser.add_argument("--threads", type=int, default=1, help="threads per part")
    parser.add_argument(
        "--room", type=int, default=3500, help="MB that must be free to start a part"
    )
    args = parser.parse_args()
    if (found := sha256(args.gds)) != args.sha256:
        sys.exit(f"FAIL: {args.gds} has SHA-256 {found}")
    version = subprocess.run(
        ["klayout", "-v"], capture_output=True, text=True, check=True
    ).stdout.strip()
    source = {"gds": found, "rule_files": rules_hash(args.pdk), "klayout": version}
    return (run if args.action == "run" else merge)(Deck(args.pdk), args, source)


if __name__ == "__main__":
    sys.exit(main())
