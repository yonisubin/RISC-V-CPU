#!/usr/bin/env python3
"""Compare fast_filler.py with the PDK's own deck on layouts with planted errors.

  tests/drc/test_fast_filler.py [--seeds 1 2 3]     needs `tools/setup.sh asic`

Each layout has filler next to every layer that the rules name: at distances
below, at and above the limit, around the 3 um where the fast version cuts,
corner to corner, overlapping, inside a larger shape, and in random clusters.
Small layouts run in the deck's deep mode, wide ones (over 1 mm2) in its tiling
mode, as a chip does.

1. Every edge the PDK's deck marks must be marked by the fast version.
2. The fast version must mark exactly the edges that the PDK's deck marks once
   its checks are `transparent` too: cutting changes nothing, and any extra
   marker is one that KLayout hides by default.
3. Every rule with a spacing check must have been violated at least once.
"""

import argparse
import random
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import fast_filler as ff

for site in (ff.TOOLS / "venv/lib").glob("python*/site-packages"):
    sys.path.append(str(site))
import klayout.db as db  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ACTIV, GAT, CONT, PSD, NSDB, SALB = (1, 0), (5, 0), (6, 0), (14, 0), (7, 21), (28, 0)
NWELL, NBULAY, TRANS, PWB = (31, 0), (32, 0), (26, 0), (46, 21)
SETS = [((5, 22), (ACTIV, GAT, CONT, PSD, NSDB, SALB, NWELL, NBULAY), 1100),
        ((1, 22), (ACTIV, GAT, CONT, NWELL, NBULAY, TRANS, NSDB, SALB), 1000)]
SETS += [((m, 22), ((m, 0),), 420) for m in (8, 10, 30, 50, 67)]
RULES = {"GFil.d", "GFil.e", "AFil.c", "AFil.c1", "AFil.d", "AFil.e", "AFil.j"} | {f"M{n}Fil.c" for n in range(1, 6)}
W = 4000


def build(path, seed, wide):
    layout, rnd, n = db.Layout(), random.Random(seed), 0
    layout.dbu = 0.001
    top = layout.create_cell("chip")

    def put(layer, x0, y0, x1, y1):
        top.shapes(layout.layer(*layer)).insert(db.Box(x0, y0, x1, y1))

    def spot(filler=None):
        nonlocal n
        x, y = n % 24 * 40000 + 20000, n // 24 * 40000 + 20000
        n += 1
        if filler:
            put(filler, x, y, x + W, y + W)
        return x, y

    def grid(lo, hi):
        return rnd.randrange(lo // 5, hi // 5) * 5

    for filler, layers, limit in SETS:
        for layer in layers:
            for dist in (0, 5, limit // 10 * 5, limit - 5, limit, limit + 5, limit + 300, 2900, 2995, 3000, 3005, 3500):
                x, y = spot(filler)
                put(layer, x + W + dist, y - 1000, x + W + dist + 9000, y + W + 7000)
            for d in (limit * 7 // 50 * 5 - 20, limit * 7 // 50 * 5 + 30):  # either side of limit / sqrt(2)
                x, y = spot(filler)
                put(layer, x + W + d, y + W + d, x + W + d + 5000, y + W + d + 5000)
            x, y = spot(filler)
            put(layer, x + 2000, y - 2000, x + 12000, y + 2000)
            for e in (100, limit - 5, limit, 2995, 8000):
                x, y = spot(filler)
                put(layer, x - e, y - e, x + W + 9000, y + W + 9000)
                if layer in (NSDB, SALB):
                    put(PWB, x - 12000, y - 12000, x + W + 12000, y + W + 12000)
            for _ in range(40 if wide else 6):  # keep the small one under 1 mm2
                x, y = spot()
                for _ in range(2):
                    a, b = grid(-8000, 8000), grid(-8000, 8000)
                    put(filler, x + a, y + b, x + a + 3000, y + b + 3000)
                for _ in range(5):
                    a, b, w, h = grid(-10000, 10000), grid(-10000, 10000), grid(300, 8000), grid(300, 8000)
                    put(layer, x + a, y + b, x + a + w, y + b + h)
    if wide:
        put((99, 0), 8000000, 100000, 8001000, 101000)
    layout.write(str(path))


def marked(report):
    """{rule: merged edges under its markers}; other markers (sizes) by their text."""
    edges, other = defaultdict(db.Edges), set()
    for rule, text in ff.markers(report):
        pts = [db.DPoint(*map(float, p)).to_itype(0.001) for p in re.findall(r"(-?[\d.]+),(-?[\d.]+)", text)]
        if text.startswith("edge-pair") and len(pts) == 4:
            edges[rule].insert(db.Edge(pts[0], pts[1]))
            edges[rule].insert(db.Edge(pts[2], pts[3]))
        else:
            other.add((rule, text))
    return {rule: e.merged() for rule, e in edges.items()}, other


def missing(a, b):
    """Rules where `a` marks something that `b` does not."""
    out = {rule: (e - b[0].get(rule, db.Edges())).count() for rule, e in a[0].items()}
    return {r: n for r, n in out.items() if n} | {r: t for r, t in a[1] - b[1]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    out = ROOT / "build/fast_filler_test"
    out.mkdir(parents=True, exist_ok=True)
    decks = {"pdk": ff.PDK / "libs.tech/klayout/tech/drc/ihp-sg13g2.drc", "fast": ff.make_deck(out / "fast"),
             "transparent": ff.make_deck(out / "transparent", cut=False)}
    failed, seen = 0, set()

    def one(job):
        seed, size = job
        gds = out / f"{size}{seed}.gds"
        build(gds, seed, size == "wide")
        return {n: marked(ff.klayout(d, gds, "chip", ff.TABLES, out / f"{size}{seed}.{n}.lyrdb")) for n, d in decks.items()}

    jobs = [(s, size) for s in a.seeds for size in ("small", "wide")]
    with ThreadPoolExecutor(a.jobs) as pool:
        for (seed, size), got in zip(jobs, pool.map(one, jobs)):
            tiled = "Tiling mode is enabled" in (out / f"{size}{seed}.pdk.log").read_text()
            problems = {"missed by the fast version": missing(got["pdk"], got["fast"]),
                        "lost by cutting": missing(got["transparent"], got["fast"]),
                        "added by cutting": missing(got["fast"], got["transparent"])}
            if tiled != (size == "wide"):
                problems["wrong mode"] = {"tiling": tiled}
            problems = {k: v for k, v in problems.items() if v}
            failed += bool(problems)
            seen |= set(got["pdk"][0])
            print(f"{size:5} seed {seed}: {'FAIL ' + str(problems) if problems else 'ok'}", flush=True)
    if RULES - seen:
        print("rules never violated:", sorted(RULES - seen))
        failed += 1
    print("FAIL" if failed else f"PASS: {len(jobs)} layouts, {len(seen)} rules")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
