#!/usr/bin/env python3
"""Run riscv-formal on a core: generate the checks, solve them, summarise.

  run.py core                     pipelined core, RV32I
  run.py core --isa rv32im --csr  with M (replacement operations) and CSR checks
  run.py single                   reference core tb/ref/core_single.sv
  run.py single --selftest        inject bugs; each must fail its check (also for core)

Exits 1 unless at least one check ran and every check passed. A pass means no
counterexample within the depth in <core>.cfg, not a proof for all time.
"""
import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = pathlib.Path(os.environ.get("RV_TOOLS", "/opt/rv"))
RISCV_FORMAL = TOOLS / "src/riscv-formal"
SUITE = TOOLS / "oss-cad-suite/bin"

# These use riscv-formal's macros and `rand`, so Yosys' own frontend reads them.
# The rest goes through the slang plugin, which knows packages and enums.
WRAPPERS = ("map.sv", "wrapper_single.sv", "wrapper_core.sv", "wrapper_soc.sv")

# (name, core, file, text, replacement, check that must fail)
BUGS = [
    ("sra-as-srl", "single", "rtl/core/alu.sv", "op_i == ALU_SRA && a_i[31]", "1'b0", "insn_sra_ch0"),
    ("lost-write-x7", "single", "rtl/core/regfile.sv", "we_i && rd_addr_i != '0)",
     "we_i && rd_addr_i != '0 && rd_addr_i != 5'd7)", "reg_ch0"),
    ("jalr-keeps-bit0", "single", "tb/ref/core_single.sv", "{alu_result[31:1], 1'b0}",
     "alu_result", "insn_jalr_ch0"),
    ("no-misaligned-trap", "single", "tb/ref/core_single.sv", "else if (access && misaligned)",
     "else if (access && misaligned && ctrl.store)", "insn_lh_ch0"),
    ("wrong-next-pc", "single", "tb/ref/core_single.sv", "pc <= redirect ? target : pc4",
     "pc <= redirect ? target : pc4 + {31'd0, pc[4]} * 4", "pc_fwd_ch0"),
    ("byte-io-allowed", "single", "tests/formal/wrapper_single.sv", " || (io && dmem_be != 4'b1111)",
     "", "insn_sb_ch0"),
    # In modules the pipeline shares or instantiates, so they hold however core.sv is written.
    ("sra-as-srl", "core", "rtl/core/alu.sv", "op_i == ALU_SRA && a_i[31]", "1'b0", "insn_sra_ch0"),
    ("lost-write-x7", "core", "rtl/core/regfile.sv", "we_i && rd_addr_i != '0)",
     "we_i && rd_addr_i != '0 && rd_addr_i != 5'd7)", "reg_ch0"),
    ("forward-wb-first", "core", "rtl/core/core.sv",
     "if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[24:20])",
     "if (ex_mem_q.rd_we && !mem_wb_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[24:20])", "reg_ch0"),
    ("load-use-missed", "core", "rtl/core/core.sv",
     "(ctrl_id.uses_rs2 && if_id_q.instr[24:20] == id_ex_q.instr[11:7])", "1'b0", "reg_ch0"),
    ("wrong-path-runs", "core", "rtl/core/core.sv", "taken != id_ex_q.predicted_taken",
     "taken && !id_ex_q.predicted_taken", "pc_fwd_ch0"),
    ("csrrc-ignored", "core", "rtl/core/csr.sv", "rdata_o & ~wdata_i", "rdata_o",
     "csrc_any_mscratch_ch0"),
]


def has_rvfi():
    """Whether the core drives RVFI itself and has the peripheral and interrupt ports."""
    core = ROOT / "rtl/core/core.sv"
    return core.exists() and "rvfi_valid" in core.read_text()


def sources(core, isa):
    wrapper = [HERE / "map.sv", HERE / f"wrapper_{core}.sv"]
    pkg = ROOT / "rtl/core/rv_pkg.sv"
    rtl = [pkg] + [f for f in sorted((ROOT / "rtl/core").glob("*.sv")) if f != pkg]
    if core == "single":
        used = {"rv_pkg", "alu", "branch", "decoder", "immgen", "load_align", "regfile", "store_align"}
        return [f for f in rtl if f.stem in used] + [ROOT / "tb/ref/core_single.sv", HERE / "single_rvfi.sv"] + wrapper
    if not (ROOT / "rtl/core/core.sv").exists():
        sys.exit("formal: rtl/core/core.sv does not exist yet")
    if isa == "rv32im":
        rtl = [HERE / "altops" / f.name if f.stem in ("mul", "div") else f for f in rtl]
    if has_rvfi():
        return rtl + [HERE / "map.sv", HERE / "wrapper_soc.sv"]
    return rtl + [HERE / "core_rvfi.sv"] + wrapper


def generate(args, files, name):
    """Write checks.cfg where riscv-formal expects it and generate the .sby files."""
    tree = ROOT / "build/formal"
    where = tree / "cores" / name
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    for d in ("checks", "insns"):
        link = tree / d
        if link.is_symlink():
            link.unlink()
        link.symlink_to(RISCV_FORMAL / d)

    cfg = (HERE / ("soc.cfg" if args.core == "core" and has_rvfi() else f"{args.core}.cfg")).read_text()
    options = f"[options]\nisa {args.isa}\nsolver {args.solver}\n"
    if args.core == "core":
        options += "nbus 3\n"
    if args.cover:
        options += "mode cover\n"
    defines = ["RISCV_FORMAL_ALIGNED_MEM", "RISCV_FORMAL_MEM_FAULT", "RISCV_FORMAL_PMA_MAP formal_map"]
    if args.isa == "rv32im":
        defines.append("RISCV_FORMAL_ALTOPS")
    if args.csr:
        cfg += "\n[csrs]\nmscratch any\n\n[illegal_csrs]\n7c0 m rw\n180 m rw\nf11 m w\nc00 m w\n"
    top = "single_rvfi" if args.core == "single" else "core" if has_rvfi() else "core_rvfi"
    cfg += "\n[defines]\n" + "".join(f"`define {d}\n" for d in defines)
    cfg += f"\n[verilog-files]\n" + "".join(f"{f}\n" for f in files if f.name in WRAPPERS)
    cfg += ("\n[script-sources]\nplugin -i slang\n"
            f"read_slang -D RISCV_FORMAL --top {top} {' '.join(str(f) for f in files if f.name not in WRAPPERS)}\n")
    (where / "checks.cfg").write_text(options + "\n" + cfg)
    r = subprocess.run([sys.executable, str(RISCV_FORMAL / "checks/genchecks.py")], cwd=where,
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"formal: genchecks failed\n{r.stdout}{r.stderr}")
    return where / "checks"


def solve(directory, check, timeout):
    sby = directory / f"{check}.sby"
    sby.write_text(sby.read_text().replace("[options]\n", f"[options]\ntimeout {timeout}\n", 1))
    env = dict(os.environ, PATH=f"{SUITE}:{os.environ['PATH']}")
    start = time.time()
    r = subprocess.run([str(SUITE / "sby"), "-f", sby.name], cwd=directory,
                       env=env, capture_output=True, text=True)
    status = directory / check / "status"
    # A missing status file means the check never got as far as a verdict.
    result = status.read_text().split()[0] if status.exists() else "ERROR"
    if result == "PASS" and r.returncode:
        result = "ERROR"
    return result, time.time() - start


def run(args, files, name, only):
    directory = generate(args, files, name)
    checks = sorted(f.stem for f in directory.glob("*.sby") if re.search(only, f.stem))
    if args.cover:
        checks = [c for c in checks if c.startswith("insn_")]
    results = {}
    with ThreadPoolExecutor(args.jobs) as pool:
        jobs = {c: pool.submit(solve, directory, c, args.timeout) for c in checks}
        for c, job in jobs.items():
            results[c] = job.result()
            if not args.selftest:
                print(f"{results[c][0]:8} {results[c][1]:6.0f} s  {c}", flush=True)
    return directory, results


def selftest(args):
    caught = 0
    bugs = [b for b in BUGS if b[1] == args.core and (args.csr or not b[5].startswith("csr"))]
    for name, _, path, old, new, check in bugs:
        text = (ROOT / path).read_text()
        if text.count(old) != 1:
            print(f"{name}: text to replace found {text.count(old)} times")
            continue
        mutant = ROOT / "build/formal/mutants" / name / pathlib.Path(path).name
        mutant.parent.mkdir(parents=True, exist_ok=True)
        mutant.write_text(text.replace(old, new))
        files = [mutant if f == ROOT / path else f for f in sources(args.core, args.isa)]
        directory, results = run(args, files, f"mutant-{name}", f"^{check}$")
        result = results.get(check, ("NOT RUN", 0))[0]
        log = directory / check / "logfile.txt"
        # The verdict must come from a violated assertion, not from a broken build.
        ok = result == "FAIL" and "Assert failed in" in log.read_text()
        caught += ok
        print(f"{name}: {check} {result}{'' if ok else ' (not caught)'}", flush=True)
    print(f"{caught} of {len(bugs)} injected bugs caught")
    return bool(bugs) and caught == len(bugs)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("core", choices=["core", "single"])
    p.add_argument("--isa", choices=["rv32i", "rv32im"], default="rv32i")
    p.add_argument("--csr", action="store_true", help="add CSR checks")
    p.add_argument("--cover", action="store_true",
                   help="instead show that each instruction can retire at the check cycle")
    p.add_argument("--selftest", action="store_true", help="check that injected bugs are found")
    p.add_argument("--only", default="", metavar="REGEX", help="run matching checks only")
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    p.add_argument("--timeout", type=int, default=1800, help="seconds per check")
    p.add_argument("--solver", default="boolector")
    args = p.parse_args()
    if args.core == "single" and (args.isa != "rv32i" or args.csr):
        p.error("the reference core is RV32I without CSRs")
    if args.core == "core" and not has_rvfi() and (args.isa != "rv32i" or args.csr):
        p.error("core.sv has no RVFI ports yet, so only its RV32I subset can be checked")
    for need in (SUITE / "sby", RISCV_FORMAL / "checks/genchecks.py"):
        if not need.exists():
            sys.exit(f"formal: {need} is missing; run tools/setup.sh formal")
    if args.selftest:
        args.csr = args.core == "core" and has_rvfi()
        return selftest(args)

    start = time.time()
    directory, results = run(args, sources(args.core, args.isa), args.core, args.only)
    bad = [c for c, (r, _) in results.items() if r != "PASS"]
    what = "instructions reachable" if args.cover else "formal checks passed"
    print(f"{len(results) - len(bad)} of {len(results)} {what} in {time.time() - start:.0f} s")
    if bad:
        print("not passed:", " ".join(bad))
    broken = [c for c, (r, _) in results.items() if r == "ERROR"]
    if broken:
        # Usually one build error that hits every check, so show the first only.
        logs = [f for f in (directory / broken[0]).glob("**/*.log")] + [directory / broken[0] / "logfile.txt"]
        lines = [x for f in logs if f.exists() for x in f.read_text().splitlines() if "error" in x.lower()]
        print(f"{broken[0]} did not run:", *lines[:10], f"see {directory / broken[0]}", sep="\n  ")
    return bool(results) and not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
