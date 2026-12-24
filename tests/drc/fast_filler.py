#!/usr/bin/env python3
"""Fast pre-check of the filler spacing rules. NOT a sign-off check.

  tests/drc/fast_filler.py --gds chip.gds --out build/fast_filler
  tests/drc/fast_filler.py --deck DIR        only write the changed rule deck

The PDK's gatpolyfiller, activfiller and metalnfiller tables compare the filler
with every shape on the chip, SRAMs included, which takes up to half an hour per
table. This makes a copy of the PDK's KLayout deck, never touching the PDK, and
changes two things in those three tables:

* The shapes to compare with are first cut down to those within 3 um of the
  filler. The rules look at most 1.1 um far, so edges made by the cut, about
  3 um away, cannot cause or hide an error.
* The checks are made `transparent`. By default KLayout does not report an edge
  hidden behind a closer edge of the same polygon. Cutting merges shapes, which
  changes what is hidden, so without this the copy can lose a marker.

The copy may therefore report more markers than the PDK's deck, but should never
miss a place that the PDK's deck reports; test_fast_filler.py checks that. An
error found here is real. A clean result here is only an early answer: the
unmodified tables decide.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TOOLS = Path(os.environ.get("RV_TOOLS", "/opt/rv"))
PDK = TOOLS / "pdk/ihp-sg13g2"
TABLES = ("gatpolyfiller", "activfiller", "metalnfiller")
RULES = "tech/drc/rule_decks"
TILING = "  # Enable tiling mode for large designs\n"

# file: code placed before the switch to tiling mode, then replacements
CHANGES = {
    "feol/5_9_gatpolyfiller.drc": ("""\
  gfil_near = gatpoly_filler.sized(3.um)
  gfil_d_g = gfil_d_g.and(gfil_near)
  gfil_e_g = gfil_e_g.and(gfil_near)
""", {}),
    "feol/5_6_activfiller.drc": ("""\
  afil_near = activ_filler.sized(3.um)
  afil_c_g = afil_c_g.and(afil_near)
  afil_d_g = afil_d_g.and(afil_near)
  afil_activ = activ_drw.and(afil_near)
  afil_nwell = nwell_drw.and(afil_near)
  afil_nbulay = nbulay_drw.and(afil_near)
  afil_trans = trans_drw.and(afil_near)
""", {
        "activ_drw.sep(": "afil_activ.sep(",
        "nwell_drw.enclosing(": "afil_nwell.enclosing(",
        "nbulay_drw.enclosing(": "afil_nbulay.enclosing(",
        "trans_drw.sep(": "afil_trans.sep(",
    }),
    "beol/5_18_metalnfiller.drc": ("""\
  mfil_near = [[metal1_drw, metal1_filler], [metal2_drw, metal2_filler], [metal3_drw, metal3_filler],
               [metal4_drw, metal4_filler], [metal5_drw, metal5_filler]].map { |m, f| m.and(f.sized(3.um)) }
""", {
        "  metal_lay = [metal1_drw, metal2_drw, metal3_drw, metal4_drw, metal5_drw]\n":
        "  metal_lay = mfil_near\n",
    }),
}
CHECK = re.compile(r"(\.(?:sep|enclosing)\([^()]*, euclidian)\)")
CHECKS = {"feol/5_9_gatpolyfiller.drc": 2, "feol/5_6_activfiller.drc": 8, "beol/5_18_metalnfiller.drc": 1}


def make_deck(dest, cut=True):
    """Copy the PDK's KLayout folder and change the three tables in the copy."""
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(PDK / "libs.tech/klayout", dest / "klayout")
    for name, (before, swaps) in CHANGES.items():
        path = dest / "klayout" / RULES / name
        text = path.read_text()
        for old, new in ({TILING: before + TILING, **swaps} if cut else {}).items():
            if text.count(old) != 1:
                sys.exit(f"{name}: expected one {old!r}; the PDK's rules have changed")
            text = text.replace(old, new)
        text, n = CHECK.subn(r"\1, transparent)", text)
        if n != CHECKS[name]:
            sys.exit(f"{name}: {n} spacing checks instead of {CHECKS[name]}; the PDK's rules have changed")
        path.write_text(text)
    return dest / "klayout/tech/drc/ihp-sg13g2.drc"


def klayout(deck, gds, top, tables, report):
    env = {**os.environ, "PATH": f"{TOOLS}/bin:{TOOLS}/venv/bin:{os.environ['PATH']}"}
    args = {"input": Path(gds).resolve(), "topcell": top, "report": Path(report).resolve(), "tables": " ".join(tables),
            "no_recommended": "true", "run_mode": "deep", "threads": 1, "no_feol": "true", "no_beol": "true",
            "no_pin": "true", "no_forbidden": "true"}
    cmd = ["klayout", "-b", "-zz", "-r", str(deck)] + [x for k, v in args.items() for x in ("-rd", f"{k}={v}")]
    Path(report).unlink(missing_ok=True)
    with open(Path(report).with_suffix(".log"), "w") as log:
        rc = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
    if rc or not Path(report).exists():
        raise RuntimeError(f"klayout failed ({rc}), see {Path(report).with_suffix('.log')}")
    return Path(report)


def markers(report):
    """{(rule, marker text): count}"""
    return Counter((i.findtext("category").strip("'"), v.text)
                   for i in ET.parse(report).getroot().iterfind("items/item") for v in i.iterfind("values/value"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gds")
    ap.add_argument("--top", default="chip")
    ap.add_argument("--out", type=Path, default=Path("build/fast_filler"))
    ap.add_argument("--deck", type=Path)
    ap.add_argument("--jobs", type=int, default=1, help="tables at the same time, 2 to 3 GB each")
    a = ap.parse_args()
    if a.deck:
        print(make_deck(a.deck))
        return 0
    if not a.gds:
        ap.error("--gds or --deck is needed")
    a.out.mkdir(parents=True, exist_ok=True)
    deck = make_deck(a.out / "deck")

    def one(table):
        t = time.time()
        found = Counter(rule for rule, _ in markers(klayout(deck, a.gds, a.top, [table], a.out / f"{table}.lyrdb")).elements())
        print(f"{table:14} {time.time() - t:5.0f} s  {dict(sorted(found.items())) or 'no markers'}", flush=True)
        return sum(found.values())

    with ThreadPoolExecutor(a.jobs) as pool:
        total = sum(pool.map(one, TABLES))
    print(f"pre-check only: {total} markers. The PDK's own tables decide.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
