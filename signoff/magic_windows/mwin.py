#!/usr/bin/env python3
"""Runs Magic's drc(full) on the finished chip in windows, without the SRAM interiors.

  mwin.py run   GDS OUT --pdk DIR [--part I/N] [--jobs N] [--plant]
  mwin.py merge GDS OUT --pdk DIR

Magic needs very long for the whole chip at once, so each window is cut out and
checked by a process of its own, with every shape and cell that comes within
AROUND of it, whole. The windows overlap and cover the die.

Each SRAM is replaced by IHP's real Metal1 to Metal4 shapes that come within BAND
of its edge, whole. Everything else in the SRAMs is NOT checked, nor are distances
to it: the rest of Metal1 to Metal3, the vias, and all layers below Metal1. (The
outline from IHP's LEF file is no use here: Magic takes it for solid metal and
reports errors against the metal fill and the wires beside the SRAM.)

--plant adds errors to every window: a narrow Metal1 bar in the top cell, one in a
cell, and a bar too close to a real SRAM shape where the window has an SRAM edge.
It fails unless Magic reports them all. Such windows are tests and are never merged.
"""
import argparse, hashlib, json, math, os, random, re, subprocess, sys, time
from multiprocessing import Pool
from pathlib import Path
import klayout.db as kdb

SIZE, AROUND, OVERLAP, BAND = 150.0, 30.0, 5.0, 15.0  # um
SRAM, FILL, TOP = "RM_IHPSG13_1P_2048x32_c2_bm_bist", "chip_fill_pattern", "chip"
METALS = (8, 10, 30, 50)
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
load chip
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
    def __init__(self, gds):
        self.ly = kdb.Layout(); self.ly.read(str(gds)); self.top = self.ly.top_cell()
        assert self.top.name == TOP and self.ly.dbu == 0.001
        assert sum(i.cell.name == FILL for i in self.top.each_inst()) == 1
        cell = self.ly.cell(SRAM); whole = cell.bbox(); d = int(BAND * 1000)
        band = kdb.Region(whole) - kdb.Region(whole.enlarged(-d, -d)); self.edge = {}
        for m in METALS:
            shapes = kdb.Region(cell.begin_shapes_rec(self.ly.layer(m, 0))).merged().interacting(band)
            self.edge[m] = kdb.Shapes(); self.edge[m].insert(shapes)
        self.srams = sum(i.cell.name == SRAM for i in self.top.each_inst())

    def cut(self, path, window, plant):
        ly, b = self.ly, window.enlarged(AROUND, AROUND).to_itype(self.ly.dbu)
        o = kdb.Layout(); o.dbu = ly.dbu; q = o.create_cell(TOP); copies = {}; srams = []
        lay = {li: o.layer(ly.get_info(li)) for li in ly.layer_indexes()}
        for i in self.top.each_touching_inst(b):
            c, inv = i.cell, b.transformed(i.trans.inverted())
            assert not i.is_regular_array() and not i.is_complex()
            if c.name == FILL:
                for li in lay:
                    it = c.begin_shapes_rec_touching(li, inv); s = q.shapes(lay[li])
                    while not it.at_end(): s.insert(it.shape(), i.cplx_trans * it.trans()); it.next()
            elif c.name == SRAM:
                d = o.create_cell(f"sram_edge_{len(srams)}"); srams.append((d, i.trans))
                for m in METALS:
                    s = d.shapes(o.layer(m, 0))
                    for x in self.edge[m].each_touching(inv): s.insert(x)
                q.insert(kdb.CellInstArray(d.cell_index(), i.trans))
            else:
                if c.cell_index() not in copies:
                    copies[c.cell_index()] = o.create_cell(c.name); copies[c.cell_index()].copy_tree(c)
                a = i.cell_inst.dup(); a.cell_index = copies[c.cell_index()].cell_index(); q.insert(a)
        for li in lay:
            for x in self.top.shapes(li).each_touching(b): q.shapes(lay[li]).insert(x)
        places = self.plant(o, q, window, srams) if plant else []
        o.write(str(path)); return places

    def plant(self, o, q, window, srams):
        inner = window.enlarged(-3, -3).to_itype(o.dbu); rnd = random.Random(str(window)); places = []; one = o.layer(8, 0)
        def free(li, box, gap): return kdb.Region(q.begin_shapes_rec_touching(li, box.enlarged(gap, gap))).is_empty()
        for kind in ("top", "cell"):
            for _ in range(20000):
                x, y = rnd.randint(inner.left, inner.right - 50), rnd.randint(inner.bottom, inner.top - 600)
                box = kdb.Box(x, y, x + 50, y + 600)
                if free(one, box, 400) and (kind == "top" or free(o.layer(8, 22), box, 400)):
                    if kind == "top": q.shapes(one).insert(box)
                    else:
                        d = o.create_cell("planted"); d.shapes(one).insert(kdb.Box(0, 0, 50, 600))
                        q.insert(kdb.CellInstArray(d.cell_index(), kdb.Trans(kdb.Vector(x, y))))
                    places.append((kind, "width", box.to_dtype(o.dbu))); break
        for m in METALS[1:]:  # 0.1 um from a real shape of the SRAM; 0.21 um is the minimum
            li, done = o.layer(m, 0), False
            for d, t in srams:
                for x in list(d.shapes(li).each())[:4000]:
                    e = x.bbox().transformed(t)
                    for box in (kdb.Box(e.left, e.top + 100, e.left + 2000, e.top + 400), kdb.Box(e.left, e.bottom - 400, e.left + 2000, e.bottom - 100),
                                kdb.Box(e.right + 100, e.bottom, e.right + 400, e.bottom + 2000), kdb.Box(e.left - 400, e.bottom, e.left - 100, e.bottom + 2000)):
                        if inner.contains(box.p1) and inner.contains(box.p2) and free(li, box, 60):
                            q.shapes(li).insert(box); places.append((f"SRAM Metal{METALS.index(m)+1}", f"Metal{METALS.index(m)+1}.*spacing", box.to_dtype(o.dbu))); done = True; break
                    if done: break
                if done: break
        return places

def errors(path):
    rows = [l.rsplit("\t", 1) for l in Path(path).read_text().splitlines()]
    return [(w, kdb.DBox(*map(float, b.split()))) for w, b in rows]

def one(name):
    window, base = GRID[name], ARGS.out / (("plant_" if ARGS.plant else "") + name)
    rec = base.with_suffix(".json")
    if rec.exists():
        old = json.loads(rec.read_text())
        if old["ok"] and all(old[k] == v for k, v in SOURCE.items()): return name, True, "kept"
    for s in (".json", ".txt"): base.with_suffix(s).unlink(missing_ok=True)
    gds, t = base.with_suffix(".gds"), time.time()
    places = CHIP.cut(gds, window, ARGS.plant)
    env = dict(os.environ, PDK_ROOT=str(ARGS.pdk), PDK="ihp-sg13g2", CUT_GDS=str(gds), ERRORS=str(base.with_suffix(".txt")),
               WINDOW=f"{window.left} {window.bottom} {window.right} {window.top}")
    run = subprocess.run(["magic", "-dnull", "-noconsole", "-rcfile", str(TECH / "ihp-sg13g2.magicrc"), str(ARGS.out / "window.tcl")],
                         env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    log = run.stdout + run.stderr; done = re.findall(r"^WINDOW DONE (\d+)$", log, re.M); why = ""
    top = re.findall(r"^TOP (.*)$", log, re.M)
    found = errors(base.with_suffix(".txt")) if done else []
    ok = run.returncode == 0 and len(done) == 1 and int(done[0]) == len(found) and "STYLE drc(full)" in log and top and top[0] != "0 0 0 0"
    bad = [l for l in log.splitlines() if re.search(r"error (while )?reading|Error parsing|couldn't be read|not a GDS|Unknown layer|No such file", l, re.I)]
    if bad: ok, why = False, bad[0]
    missed = [k for k, rule, b in places if not any(re.search(rule, w) and x.touches(b.enlarged(0.5, 0.5)) for w, x in found)]
    ok = bool(ok) and not missed
    rec.write_text(json.dumps(dict(SOURCE, window=[window.left, window.bottom, window.right, window.top], ok=ok, errors=len(found),
                   seconds=round(time.time() - t), planted=[p[0] for p in places], missed=missed)))
    if ok: gds.unlink()
    else: base.with_suffix(".log").write_text(log)
    return name, ok, f"{len(found)} errors, {round(time.time() - t)} s{', planted ' + str([p[0] for p in places]) if places else ''}{', MISSED ' + str(missed) if missed else ''} {why}"

p = argparse.ArgumentParser(); p.add_argument("mode", choices=["run", "merge"]); p.add_argument("gds", type=Path); p.add_argument("out", type=Path)
p.add_argument("--pdk", type=Path, required=True); p.add_argument("--part", default="1/1"); p.add_argument("--jobs", type=int, default=os.cpu_count())
p.add_argument("--plant", action="store_true"); p.add_argument("--only", nargs="*")
ARGS = p.parse_args(); TECH = ARGS.pdk / "ihp-sg13g2/libs.tech/magic"; ARGS.out.mkdir(parents=True, exist_ok=True); ARGS.out = ARGS.out.resolve()
tech = hashlib.sha256("".join(sha(f) for f in sorted(TECH.iterdir()) if f.is_file()).encode()).hexdigest()
SOURCE = dict(gds=sha(ARGS.gds), script=sha(__file__), tech=tech, magic=subprocess.run(["magic", "--version"], capture_output=True, text=True).stdout.strip())
if ARGS.mode == "run":
    (ARGS.out / "window.tcl").write_text(SCRIPT); CHIP = Chip(ARGS.gds); GRID = grid(CHIP.top.dbbox())
    i, n = map(int, ARGS.part.split("/")); names = ARGS.only or sorted(GRID, key=lambda k: hashlib.md5(k.encode()).hexdigest())[i-1::n]
    print(len(names), "of", len(GRID), "windows", CHIP.srams, "SRAMs", SOURCE, flush=True); bad = 0
    with Pool(ARGS.jobs) as pool:
        for k, (name, ok, text) in enumerate(pool.imap_unordered(one, names), 1):
            bad += not ok; print(f"{k}/{len(names)} {name} {'ok' if ok else 'FAILED'} {text}", flush=True)
    sys.exit(f"{bad} windows failed" if bad else 0)
ly = kdb.Layout(); ly.read(str(ARGS.gds)); GRID = grid(ly.top_cell().dbbox()); bad, all_ = [], set()
for name, w in GRID.items():
    try:
        r = json.loads((ARGS.out / f"{name}.json").read_text()); found = errors(ARGS.out / f"{name}.txt")
        same = all(r[k] == v for k, v in SOURCE.items()) and r["window"] == [w.left, w.bottom, w.right, w.top] and not r["planted"]
        if not (r["ok"] and same and r["errors"] == len(found)): bad.append(name)
        all_ |= {(why, str(b)) for why, b in found}
    except (OSError, ValueError, KeyError): bad.append(name)
print(len(GRID), "windows,", len(bad), "missing or not valid", bad[:10]); print(len(all_), "errors"); [print(*e) for e in sorted(all_)[:50]]
print("GDS", SOURCE["gds"]); sys.exit(bool(bad or all_))
