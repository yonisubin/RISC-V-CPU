#!/usr/bin/env python3
"""Runs the IHP KLayout DRC one rule table at a time, on one or more machines.

On the whole chip a single run needs a lot of memory and mostly one core. This
runs each table of the runset in its own process, with the options LibreLane
uses. Together the tables are the complete rule set.

  klayout_drc.py run   GDS SHA256 OUT --pdk DIR [--tables T ...] [--jobs N]
  klayout_drc.py merge GDS SHA256 OUT --pdk DIR

Each table leaves TABLE.lyrdb, TABLE.log and TABLE.json in OUT. Copy the files
of all machines into one OUT before merging. The merge fails if a table is
missing, did not finish, or used another GDS, rule set or KLayout version.
"""

import argparse
import hashlib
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

TECH = Path("libs.tech/klayout")
RUNSET = TECH / "tech/drc/ihp-sg13g2.drc"
DONE = "KLayout DRC run for tables '{}' completed"


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def rules_hash(pdk: Path) -> str:
    """One hash over the rule files and the values they read."""
    folder = pdk / RUNSET.parent
    files = sorted([*folder.glob("*.drc"), *folder.glob("rule_decks/**/*")])
    files.append(pdk / TECH / "python/sg13g2_pycell_lib/sg13g2_tech_mod.json")
    total = hashlib.sha256()
    for file in files:
        if file.is_file():
            total.update(f"{file.relative_to(pdk)} {sha256(file)}\n".encode())
    return total.hexdigest()


def table_names(pdk: Path) -> list[str]:
    """The table that guards each rule file which the runset includes."""
    runset = pdk / RUNSET
    names = []
    for include in re.findall(r"^# %include (\S+)", runset.read_text(), re.M):
        if include.endswith("layers_def.drc"):
            continue
        guards = re.findall(
            r"^if .*?TABLES\.include\?\('(\w+)'\)",
            (runset.parent / include).read_text(),
            re.M,
        )
        if len(guards) != 1:
            sys.exit(f"FAIL: {include}: expected one table, found {guards}")
        names += guards
    if len(set(names)) != len(names) or not names:
        sys.exit(f"FAIL: unexpected table list: {names}")
    return names


def run_table(table: str, args, source: dict) -> bool:
    report = args.out / f"{table}.lyrdb"
    record = args.out / f"{table}.json"
    log = args.out / f"{table}.log"
    report.unlink(missing_ok=True)
    record.unlink(missing_ok=True)
    options = {
        "input": args.gds.resolve(),
        "topcell": args.top,
        "report": report.resolve(),
        "tables": table,
        "no_recommended": "true",
        "run_mode": "deep",
        "threads": args.threads,
    }
    for group in ("feol", "beol", "pin", "forbidden"):
        options[f"no_{group}"] = "true"
    command = ["klayout", "-b", "-zz", "-r", str(args.pdk / RUNSET)]
    for key, value in options.items():
        command += ["-rd", f"{key}={value}"]
    start = time.monotonic()
    with log.open("w") as out:
        process = subprocess.Popen(
            command, stdout=out, stderr=out, stdin=subprocess.DEVNULL
        )
        _, status, usage = os.wait4(process.pid, 0)
        code = process.returncode = os.waitstatus_to_exitcode(status)
    seconds = round(time.monotonic() - start)
    finished = DONE.format(table) in log.read_text(errors="replace")
    ok = code == 0 and finished and report.is_file()
    result = {
        "table": table,
        "exit": code,
        "ok": ok,
        "seconds": seconds,
        "peak_mb": usage.ru_maxrss // 1024,
        "threads": args.threads,
    }
    record.write_text(json.dumps({**source, **result}) + "\n")
    print(
        f"{'ok  ' if ok else 'FAIL'}  {table:<18} {seconds:6} s"
        f"  {result['peak_mb']:6} MB  exit {code}",
        flush=True,
    )
    return ok


def run(tables: list[str], args, source: dict) -> int:
    chosen = args.tables or tables
    unknown = set(chosen) - set(tables)
    if unknown:
        sys.exit(f"FAIL: no such table: {sorted(unknown)}")
    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda table: run_table(table, args, source), chosen))
    if sha256(args.gds) != args.sha256:
        sys.exit("FAIL: the GDS changed during the run")
    print(f"{sum(results)} of {len(chosen)} tables finished")
    return not all(results)


def merge(tables: list[str], args, source: dict) -> int:
    violations = Counter()
    rules = set()
    problems = []
    seconds = 0
    for table in tables:
        try:
            record = json.loads((args.out / f"{table}.json").read_text())
            root = ET.parse(args.out / f"{table}.lyrdb").getroot()
        except (OSError, ValueError, ET.ParseError) as error:
            problems.append(f"{table}: {error}")
            continue
        if record.get("table") != table or record.get("ok") is not True:
            problems.append(f"{table}: did not finish")
        for key, value in source.items():
            if record.get(key) != value:
                problems.append(f"{table}: other {key}: {record.get(key)}")
        if root.findtext("top-cell") != args.top:
            problems.append(f"{table}: other top cell")
        seconds += record.get("seconds", 0)
        rules |= {c.findtext("name") for c in root.iterfind("categories/category")}
        for item in root.iterfind("items/item"):
            count = int(item.findtext("multiplicity") or 1)
            violations[item.findtext("category").strip("'")] += count
    result = {
        **source,
        "total": sum(violations.values()),
        "violations": dict(violations),
        "problems": problems,
        "tables": tables,
        "rules": sorted(rules),
        "seconds": seconds,
    }
    (args.out / "merged.json").write_text(json.dumps(result, indent=2) + "\n")
    for rule, count in violations.most_common():
        print(f"{rule:<18} {count}")
    for problem in problems:
        print("INCOMPLETE:", problem)
    print(f"{len(tables)} tables, {len(rules)} rules, {result['total']} violations")
    print("DRC", "FAILED" if problems or violations else "PASSED")
    return bool(problems or violations)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=["run", "merge", "tables"])
    parser.add_argument("gds", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("out", type=Path)
    parser.add_argument("--pdk", type=Path, required=True, help=".../ihp-sg13g2")
    parser.add_argument("--top", default="chip")
    parser.add_argument("--tables", nargs="+", help="default: all")
    parser.add_argument("--jobs", type=int, default=4, help="tables at once")
    parser.add_argument("--threads", type=int, default=1, help="threads per table")
    args = parser.parse_args()
    tables = table_names(args.pdk)
    if args.action == "tables":
        print(*tables)
        return 0
    found = sha256(args.gds)
    if found != args.sha256:
        sys.exit(f"FAIL: {args.gds} has SHA-256 {found}")
    version = subprocess.run(
        ["klayout", "-v"], capture_output=True, text=True, check=True
    ).stdout.strip()
    source = {"gds": found, "rule_files": rules_hash(args.pdk), "klayout": version}
    print(source)
    return (run if args.action == "run" else merge)(tables, args, source)


if __name__ == "__main__":
    sys.exit(main())
