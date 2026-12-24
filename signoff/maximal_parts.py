#!/usr/bin/env python3
"""Runs IHP's sg13g2_maximal.drc in parts, one process per part.

  maximal_parts.py GDS TOPCELL OUT --deck DECK --jobs N --rules PREFIX ...

A part holds the deck's own classes, the rule statements unchanged, and only the
layer definitions that they use, directly or through others. A definition that
is missing by mistake stops Ruby with a NameError. PREFIX is the rule name up to
the first dot ("pSD"), or a whole rule name. A part passes only if it ran to the
end and printed exactly the rules it was given.
"""
import argparse, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def parse(deck):
    lines = deck.read_text().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("$start_time"))
    first = next(i for i in range(start, len(lines)) if re.match(r"\s*-> ", lines[i]))
    end = next(i for i, l in enumerate(lines) if l.startswith('puts("Number of DRC'))
    head, defs = lines[: start + 1], {}
    for l in lines[start + 1 : first]:
        m = re.match(r"(\w+) = ", l)
        if m:
            assert m[1] not in defs, l
            defs[m[1]] = l
        else:
            head.append(l)
    rules, chunk = {}, None
    for l in lines[first:end]:
        if re.match(r"\s*-> ", l):
            assert chunk is None, l
            chunk = []
        if chunk is not None:
            chunk.append(l)
            if re.match(r"\s*end\.\(\)", l):
                name, = re.findall(r'\.output\("([^"]+)"', "\n".join(chunk))
                assert name not in rules, name
                rules[name], chunk = "\n".join(chunk), None
        else:
            assert not l.strip() or re.match(r"(if \$\w+Rules|end)$", l), l
    assert chunk is None
    return head, defs, rules, lines[end:]

def part(parsed, names):
    head, defs, rules, tail = parsed
    text = [rules[n] for n in names]
    need, todo = set(), list(text)
    while todo:
        for w in set(re.findall(r"\b[A-Za-z_]\w*", todo.pop())) & defs.keys() - need:
            need.add(w); todo.append(defs[w])
    return "\n".join(head + [d for n, d in defs.items() if n in need] + text + tail), len(need)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("gds", type=Path); p.add_argument("top"); p.add_argument("out", type=Path)
    p.add_argument("--deck", type=Path, required=True); p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--rules", nargs="+"); p.add_argument("--room", type=int, default=3500, help="MB free before a part starts")
    a = p.parse_args()
    parsed = parse(a.deck); rules = parsed[2]
    print(len(parsed[1]), "definitions,", len(rules), "rules", flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    groups = {}
    for want in a.rules or dict.fromkeys(r.split(".")[0] for r in rules):
        found = [r for r in rules if r == want or r.split(".")[0] == want]
        if not found: sys.exit(f"no rule {want}")
        groups[want] = found
    def run(g):
        names = groups[g]; text, n = part(parsed, names)
        deck = a.out / f"{g}.drc"; deck.write_text(text)
        while int(re.search(r"MemAvailable: +(\d+)", open("/proc/meminfo").read())[1]) // 1024 < a.room: time.sleep(3)
        begin = time.time(); log = a.out / f"{g}.out"
        cmd = ["klayout", "-b", "-zz", "-r", str(deck)]
        for k, v in dict(input=a.gds.resolve(), topcell=a.top, report=(a.out / f"{g}.lyrdb").resolve(), log=(a.out / f"{g}.log").resolve(), run_mode="deep", threads=1, no_recommended="false").items():
            cmd += ["-rd", f"{k}={v}"]
        with log.open("w") as f:
            q = subprocess.Popen(cmd, stdout=f, stderr=f, stdin=subprocess.DEVNULL, preexec_fn=lambda: open("/proc/self/oom_score_adj", "w").write("900"))
            _, st, use = os.wait4(q.pid, 0)
        out = log.read_text(errors="replace")
        got = {}  # a rule with several results prints one line for each
        for k, v in re.findall(r"^Rule (\S+): (\d+) error", out, re.M): got[k] = got.get(k, 0) + int(v)
        ok = os.waitstatus_to_exitcode(st) == 0 and "completed in" in out and list(got) == names
        rec = dict(part=g, ok=ok, exit=os.waitstatus_to_exitcode(st), seconds=round(time.time() - begin), peak_mb=use.ru_maxrss // 1024, definitions=n, rules=got)
        (a.out / f"{g}.json").write_text(json.dumps(rec) + "\n")
        print("ok  " if ok else "FAIL", a.top, g, f"exit {rec['exit']}, {rec['seconds']} s {rec['peak_mb']} MB, {len(got)}/{len(names)} rules, {n} definitions, findings:", {k: v for k, v in got.items() if v} or 0, flush=True)
        return ok
    with ThreadPoolExecutor(a.jobs) as pool:
        res = list(pool.map(run, groups))
    print(f"{sum(res)} of {len(res)} parts finished", flush=True)
    return not all(res)
sys.exit(main())
