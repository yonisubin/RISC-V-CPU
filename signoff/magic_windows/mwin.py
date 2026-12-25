#!/usr/bin/env python3
"""Runs Magic's drc(full) on a finished layout in windows, without the SRAM interiors.

  mwin.py run   GDS OUT --pdk DIR [--top NAME] [--part I/N] [--jobs N] [--plant]
  mwin.py merge GDS OUT --pdk DIR [--top NAME] --json FILE

Magic needs very long for the whole chip at once, so each window is checked by a
process of its own. It gets every shape that comes within AROUND of the window,
whole and FLAT, without cells: Magic skips errors inside cells in some places, and
reports others that only come from how shapes are divided between cells. The windows
overlap and cover the layout.

Each SRAM is replaced by IHP's real Metal1 to Metal4 shapes that come within BAND
of its edge, whole. Everything else in the SRAMs is NOT checked, nor are distances
to it: the rest of Metal1 to Metal3, the vias, and all layers below Metal1. (The
outline from IHP's LEF file is no use here: Magic takes it for solid metal and
reports errors against the metal fill and the wires beside the SRAM.)

--plant adds errors to every window, two cells deep and in turned and mirrored cells
before the flattening: width, spacing and enclosure, in metal, GatPoly and Activ, and
a bar too close to a real SRAM shape where the window has an SRAM edge. It fails
unless Magic reports them all. Such windows are tests; the merge lists them apart.

"ran" for a window means that Magic reached its end, not that it found no errors.
"""
import argparse, hashlib, json, math, os, random, re, subprocess, sys, time
from multiprocessing import Pool
from pathlib import Path
import klayout.db as kdb

SIZE, AROUND, OVERLAP, BAND = 150.0, 30.0, 5.0, 15.0  # um
SRAM = "RM_IHPSG13_1P_2048x32_c2_bm_bist"
METALS = (8, 10, 30, 50)
SCRIPT = """\
crashbackups disable
locking disable
units internal
gds readonly true
gds maskhints true
gds read $::env(CUT_GDS)
magic::suspendall
load $::env(TOP_CELL)
select top cell
puts "TOP [box values]"
set s [cif scale out]
box values {*}[lmap v $::env(WINDOW) {expr {round($v / $s)}}]
drc euclidean on
drc style drc(full)
puts "STYLE [drc list style]"
drc check
set n 0
set f [open $::env(ERRORS) w]
foreach {why boxes} [drc listall why] {
    foreach b $boxes {
        puts $f "$why\\t[lmap v $b {format %.3f [expr {$v * $s}]}]"
        incr n
    }
}
close $f
puts "WINDOW DONE $n"
quit -noprompt
"""

def sha(p): 
    with open(p, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()

def grid(die):
    nx, ny = math.ceil(die.width() / SIZE), math.ceil(die.height() / SIZE)
    dx, dy = die.width() / nx, die.height() / ny
    return {f"{x}_{y}": kdb.DBox(die.left + x*dx, die.bottom + y*dy, die.left + (x+1)*dx, die.bottom + (y+1)*dy)
            .enlarged(OVERLAP/2, OVERLAP/2) for y in range(ny) for x in range(nx)}

class Chip:
    def __init__(self, gds, top):
        self.ly = kdb.Layout(); self.ly.read(str(gds)); self.top = self.ly.top_cell()
        assert self.top.name == top and self.ly.dbu == 0.001
        self.edge, self.srams, cell = {}, [], self.ly.cell(SRAM)
        if cell:
            whole, d = cell.bbox(), int(BAND * 1000)
            band = kdb.Region(whole) - kdb.Region(whole.enlarged(-d, -d))
            for m in METALS:
                shapes = kdb.Region(cell.begin_shapes_rec(self.ly.layer(m, 0))).merged().interacting(band)
                self.edge[m] = kdb.Shapes(); self.edge[m].insert(shapes)
            self.srams = [i.trans for i in self.top.each_inst() if i.cell.cell_index() == cell.cell_index()]
            assert len(self.srams) == sum(1 for i in self.ly.each_cell() for x in i.each_inst() if x.cell.cell_index() == cell.cell_index())
            self.sram = cell.cell_index()

    def cut(self, path, window, plant):
        ly, b = self.ly, window.enlarged(AROUND, AROUND).to_itype(self.ly.dbu)
        o = kdb.Layout(); o.dbu = ly.dbu; q = o.create_cell(self.top.name); near = {m: kdb.Shapes() for m in METALS}
        for m, shapes in self.edge.items():
            for t in self.srams:
                for x in shapes.each_touching(b.transformed(t.inverted())): near[m].insert(x, kdb.ICplxTrans(t))
        places, planted = self.plant(window, near) if plant else ([], [])
        for li in ly.layer_indexes():
            s, it = q.shapes(o.layer(ly.get_info(li))), self.top.begin_shapes_rec_touching(li, b)
            if self.srams: it.unselect_cells([self.sram])
            while not it.at_end():
                if not it.shape().is_text(): s.insert(it.shape(), it.trans())
                it.next()
        for m in METALS: q.shapes(o.layer(m, 0)).insert(near[m])
        for i in planted: i.delete()
        o.write(str(path)); return places, sum(q.shapes(li).size() for li in o.layer_indexes())

    def plant(self, window, near):
        """Shapes in a cell in a cell, each turned; their places in the top cell."""
        inner = window.enlarged(-4, -4).to_itype(self.ly.dbu); rnd = random.Random(str(window)); places, planted = [], []
        B = kdb.Box; ly = self.ly
        def layers(l): return [ly.layer(l, 0), ly.layer(l, 22)]
        def free(ls, box):
            for l in ls:
                if l in near and any(True for _ in near[l].each_touching(box)): return False
                for li in layers(l):
                    it = self.top.begin_shapes_rec_touching(li, box)
                    if self.srams: it.unselect_cells([self.sram])
                    if not it.at_end(): return False
            return True
        def put(kind, rule, shapes, trans):
            leaf, mid = ly.create_cell("planted_leaf"), ly.create_cell("planted_mid")
            for l, x in shapes: leaf.shapes(ly.layer(l, 0)).insert(x)
            turn = kdb.Trans(rnd.randrange(4), rnd.random() < 0.5, 0, 0)
            mid.insert(kdb.CellInstArray(leaf.cell_index(), turn))
            planted.append(self.top.insert(kdb.CellInstArray(mid.cell_index(), trans * turn.inverted())))
            box = B()
            for _, x in shapes: box += x
            places.append((kind, rule, box.transformed(trans).to_dtype(ly.dbu)))
        P = "[Pp]oly width"
        kinds = [("Metal1 width", "M1.a", [(8, B(0, 0, 50, 600))]), ("Metal3 width", "M3.a", [(30, B(0, 0, 100, 600))]),
                 ("Metal5 width", "M5.a", [(67, B(0, 0, 100, 600))]), ("GatPoly width", "Gat.a", [(5, B(0, 0, 60, 900))]),
                 ("Activ width", "Act.a", [(1, B(0, 0, 60, 900))]), ("NWell width", "NW.a", [(31, B(0, 0, 300, 2000))]),
                 ("Metal2 spacing", "M2.b", [(10, B(0, 0, 400, 800)), (10, B(500, 0, 900, 800))]),
                 ("Metal4 spacing", "M4.b", [(50, B(0, 0, 400, 800)), (50, B(500, 0, 900, 800))]),
                 ("Via2 enclosure", "V2.c|M2.c|M3.c", [(10, B(0, 0, 190, 1000)), (10, B(0, 200, 800, 1000)), (30, B(-300, -300, 800, 1000)), (29, B(0, 0, 190, 190))])]
        for kind, rule, shapes in kinds:
            box = B()
            for _, x in shapes: box += x
            ls = {l for l, _ in shapes} | ({5, 1, 31, 14} if kind[0] in "GAN" else set())
            for _ in range(3000):
                t = kdb.Trans(rnd.randrange(4), rnd.random() < 0.5, rnd.randint(inner.left, inner.right), rnd.randint(inner.bottom, inner.top))
                y = box.transformed(t)
                if inner.contains(y.p1) and inner.contains(y.p2) and free(ls, y.enlarged(450, 450)) and all(not y.to_dtype(ly.dbu).enlarged(2, 2).touches(p[2]) for p in places):
                    put(kind, rule, shapes, t); break
        for m in METALS[1:] if self.srams else ():  # 0.1 um from a real shape of the SRAM; 0.2 um or more is the minimum
            done = False; n = METALS.index(m) + 1
            for x in list(near[m].each())[:6000]:
                e = x.bbox()
                for y in (B(e.left, e.top + 100, e.left + 2000, e.top + 400), B(e.left, e.bottom - 400, e.left + 2000, e.bottom - 100),
                          B(e.right + 100, e.bottom, e.right + 400, e.bottom + 2000), B(e.left - 400, e.bottom, e.left - 100, e.bottom + 2000)):
                    if inner.contains(y.p1) and inner.contains(y.p2) and free({m}, y.enlarged(60, 60)):
                        put(f"SRAM Metal{n} spacing", f"M{n}.b", [(m, y)], kdb.Trans()); done = True; break
                if done: break
        return places, planted

def errors(path):
    rows = [l.rsplit("\t", 1) for l in Path(path).read_text().splitlines()]
    return [(w, kdb.DBox(*map(float, b.split()))) for w, b in rows]

def one(name):
    window, base = GRID[name], ARGS.out / (("plant_" if ARGS.plant else "") + name)
    rec = base.with_suffix(".json")
    if rec.exists():
        old = json.loads(rec.read_text())
        if old["ran"] and not old["missed"] and all(old[k] == v for k, v in SOURCE.items()): return name, True, "kept"
    for s in (".json", ".txt"): base.with_suffix(s).unlink(missing_ok=True)
    gds, t = base.with_suffix(".gds"), time.time()
    places, shapes = CHIP.cut(gds, window, ARGS.plant)
    env = dict(os.environ, PDK_ROOT=str(ARGS.pdk), PDK="ihp-sg13g2", TOP_CELL=ARGS.top, CUT_GDS=str(gds), ERRORS=str(base.with_suffix(".txt")),
               WINDOW=f"{window.left} {window.bottom} {window.right} {window.top}")
    run = subprocess.run(["magic", "-dnull", "-noconsole", "-rcfile", str(TECH / "ihp-sg13g2.magicrc"), str(ARGS.out / "window.tcl")],
                         env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    log = run.stdout + run.stderr; done = re.findall(r"^WINDOW DONE (\d+)$", log, re.M); why = ""
    top = re.findall(r"^TOP (.*)$", log, re.M)
    found = errors(base.with_suffix(".txt")) if done else []
    ok = run.returncode == 0 and len(done) == 1 and int(done[0]) == len(found) and "STYLE drc(full)" in log and shapes > 0 and len(top) == 1 and top[0] != "0 0 0 0"
    bad = [l for l in log.splitlines() if re.search(r"error (while )?reading|Error parsing|couldn't be read|not a GDS|Unknown layer|No such file", l, re.I)]
    if bad: ok, why = False, bad[0]
    missed = [k for k, rule, b in places if not any(re.search(rule, w) and x.touches(b.enlarged(0.13, 0.13)) for w, x in found)]
    ok = bool(ok)
    rec.write_text(json.dumps(dict(SOURCE, window=[window.left, window.bottom, window.right, window.top], ran=ok, shapes=shapes, errors=len(found),
                   seconds=round(time.time() - t), planted=[p[0] for p in places], missed=missed)))
    if ok and not missed: gds.unlink()
    else: base.with_suffix(".log").write_text(log)
    return name, ok and not missed, f"{len(found)} errors, {round(time.time() - t)} s{', planted ' + str(len(places)) + ' found ' + str(len(places) - len(missed)) if places else ''}{', MISSED ' + str(missed) if missed else ''} {why}"

p = argparse.ArgumentParser(); p.add_argument("mode", choices=["run", "merge"]); p.add_argument("gds", type=Path); p.add_argument("out", type=Path)
p.add_argument("--pdk", type=Path, required=True); p.add_argument("--part", default="1/1"); p.add_argument("--jobs", type=int, default=os.cpu_count())
p.add_argument("--plant", action="store_true"); p.add_argument("--only", nargs="*"); p.add_argument("--top", default="chip"); p.add_argument("--json", type=Path)
ARGS = p.parse_args(); TECH = ARGS.pdk / "ihp-sg13g2/libs.tech/magic"; ARGS.out.mkdir(parents=True, exist_ok=True); ARGS.out = ARGS.out.resolve()
tech = hashlib.sha256("".join(sha(f) for f in sorted(TECH.iterdir()) if f.is_file()).encode()).hexdigest()
SOURCE = dict(top=ARGS.top, gds=sha(ARGS.gds), script=sha(__file__), tech=tech, magic=subprocess.run(["magic", "--version"], capture_output=True, text=True).stdout.strip())
if ARGS.mode == "run":
    (ARGS.out / "window.tcl").write_text(SCRIPT); CHIP = Chip(ARGS.gds, ARGS.top); GRID = grid(CHIP.top.dbbox())
    i, n = map(int, ARGS.part.split("/")); names = ARGS.only or sorted(GRID, key=lambda k: hashlib.md5(k.encode()).hexdigest())[i-1::n]
    print(len(names), "of", len(GRID), "windows", len(CHIP.srams), "SRAMs", SOURCE, flush=True); bad = 0
    with Pool(ARGS.jobs) as pool:
        for k, (name, ok, text) in enumerate(pool.imap_unordered(one, names), 1):
            bad += not ok; print(f"{k}/{len(names)} {name} {'ran' if ok else 'FAILED'} {text}", flush=True)
    sys.exit(f"{bad} windows failed" if bad else 0)
ly = kdb.Layout(); ly.read(str(ARGS.gds)); assert ly.top_cell().name == ARGS.top
GRID = grid(ly.top_cell().dbbox()); bad, all_, tests, kinds = [], set(), {}, {}
for name, w in GRID.items():
    box = [w.left, w.bottom, w.right, w.top]
    try:
        r = json.loads((ARGS.out / f"{name}.json").read_text()); found = errors(ARGS.out / f"{name}.txt")
        same = all(r[k] == v for k, v in SOURCE.items()) and r["window"] == box and not r["planted"]
        if not (r["ran"] and same and r["errors"] == len(found)): bad.append(name)
        all_ |= {(why, b.left, b.bottom, b.right, b.top) for why, b in found}
    except (OSError, ValueError, KeyError): bad.append(name)
    test = ARGS.out / f"plant_{name}.json"
    if test.exists():
        r = json.loads(test.read_text())
        if r["ran"] and r["planted"] and all(r[k] == v for k, v in SOURCE.items()) and r["window"] == box:
            tests[name] = {"planted": r["planted"], "missed": r["missed"]}
            for x in r["planted"]: kinds[x] = kinds.get(x, 0) + 1
missed = {n: t["missed"] for n, t in tests.items() if t["missed"]}
record = dict(SOURCE, windows=len(GRID), invalid=bad, complete=not bad, errors=[{"rule": e[0], "box": e[1:]} for e in sorted(all_)],
              planted_windows=sorted(tests), planted=kinds, planted_missed=missed)
if ARGS.json: ARGS.json.write_text(json.dumps(record, indent=1) + "\n")
print(len(GRID), "windows,", len(bad), "missing or not valid", bad[:10]); print(len(all_), "errors"); [print(*e) for e in sorted(all_)[:20]]
print(len(tests), "planted windows", kinds, "missed", missed)
sys.exit(bool(bad or all_ or missed or not tests))
