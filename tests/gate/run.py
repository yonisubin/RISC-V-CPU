#!/usr/bin/env python3
"""Gate-level simulation of the SoC netlist with the PDK's cell models.

  tests/gate/run.py                          synthesise soc, run everything
  tests/gate/run.py --netlist chip.nl.v      a netlist from the layout flow
  tests/gate/run.py --signoff --netlist RUN  the milestone gate, on the final
                                             netlist of a routed LibreLane run

`icarus` starts every flip-flop at X, so anything that depends on a state that
reset does not set shows up. `verilator` starts them at random values and is
fast enough for the full C hello. Simulation is zero-delay: this says nothing
about timing. The PDK models are used with two mechanical changes, made in the
build directory: see cell_models().

To run the sign-off elsewhere, copy the netlist file and give its checksum, taken
where the layout was made, with --sha256; it replaces the checks on the run
directory. That machine needs a checkout of this repository, the tools from
`tools/setup.sh sim asic` (of `asic`, only the PDK is used) and Icarus Verilog:
`apt-get install iverilog`; version 12.0 is what this was written with. Set
RV_TOOLS if the tools are not in /opt/rv.

The netlist must be flat. Its top must be `soc`, or `chip` with the pads.
"""

import argparse
import hashlib
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RV_TOOLS = Path(os.environ.get("RV_TOOLS", "/opt/rv"))
REF = RV_TOOLS / "pdk/ihp-sg13g2/libs.ref"
SRAM = "RM_IHPSG13_1P_2048x32_c2_bm_bist"
CC = "riscv64-unknown-elf-"
MARCH = ["-march=rv32im_zicsr_zifencei", "-mabi=ilp32"]
sys.path.insert(0, str(ROOT / "sw/boot"))
from uart_load import frame, frames, segments  # noqa: E402

# One or more tests per functional unit, with data in data RAM.
ISA = {
    "rv32ui": "add sub and xori sra slli slt sltiu lui auipc beq bgeu jal jalr lb lhu lw sb sh ld_st fence_i".split(),
    "rv32um": "mul mulh mulhsu div remu".split(),
    "rv32mi": "csr mcsr illegal ma_addr ma_fetch scall sbreak zicntr".split(),
}
IN_IMEM = {"fence_i"}  # runs code from its data section
SMALL_TEXT = b"hello world\r\n"
FULL_TEXT = b"hello world -2 00abc 1.500\r\n"
FAST_DIV = 16  # clocks per bit, set by fast_uart.S; the chip starts at 434
RESET_STATES = 12


def sh(*cmd, **kw):
    done = subprocess.run([str(c) for c in cmd], cwd=ROOT, capture_output=True, text=True, **kw)
    if done.returncode:
        sys.exit(f"{' '.join(str(c) for c in cmd[:6])} ... failed\n{(done.stdout + done.stderr)[-4000:]}")
    return done.stdout


# ------------------------------------------------------------------- the model


VERILATOR_FLOP = """module ihp_dff_r (output reg q, input v, clk, d, r, xcr);
  always @(posedge clk or posedge r) if (r) q <= 1'b0; else q <= d;
endmodule"""


def cell_models(sim):
    """The PDK's models, minus what these simulators cannot run.

    Specify blocks go: neither simulator drives the `delayed_*` nets that the
    timing checks in them should drive, so those are connected directly. In
    Icarus, flip-flops and SRAMs get 0.1 ns from clock to output. Without it, the
    unequal buffer counts of a real clock tree would race with the data.
    Verilator rejects the flip-flop's truth table, so there it is replaced with
    the same function as an always block; Icarus runs the PDK's own table.
    """
    out = []
    files = [REF / "sg13g2_stdcell/verilog/sg13g2_udp.v", REF / "sg13g2_stdcell/verilog/sg13g2_stdcell.v"]
    files += [REF / "sg13g2_io/verilog/sg13g2_io.v"]
    files += [REF / f"sg13g2_sram/verilog/{SRAM}.v", REF / "sg13g2_sram/verilog/RM_IHPSG13_1P_core_behavioral_bm_bist.v"]
    for path in files:
        def module(match):
            text = match.group(0)
            nets = sorted(set(re.findall(r"\bdelayed_(\w+)", text)))
            text = re.sub(r"\bspecify\b.*?\bendspecify\b", "", text, flags=re.S)
            assigns = "".join(f"  assign delayed_{n} = {n};\n" for n in nets)
            return text.replace("endmodule", assigns + "endmodule")

        text = re.sub(r"^module\b.*?^\s*endmodule", module, path.read_text(), flags=re.S | re.M)
        if sim == "icarus":
            text = re.sub(r"^(\s*ihp_dff\w*) \(", r"\1 #(0.1) (", text, flags=re.M)
            text = re.sub(r"(dr_r\s*<=)", r"\1 #0.1 ", text)
        else:
            text = re.sub(r"^primitive ihp_dff_r \(.*?^endprimitive", VERILATOR_FLOP, text, flags=re.S | re.M)
            text = re.sub(r"^(\s*ihp_dff_r) \(int", r"\1 u_dff (int", text, flags=re.M)
        out.append(text)
    out.append("module bondpad_70x70_novias (inout pad); endmodule\n")
    return "\n".join(out)


def ram_access(netlist):
    """Testbench access to the RAM instances found in the netlist."""
    macro = f"{SRAM}" in netlist
    kind = SRAM if macro else "sram_wrap"
    names = re.findall(rf"^\s*{kind}\s+(?:#\s*\(.*?\)\s*\)\s*)?(\\\S+\s|\w+)\s*\(", netlist, re.M | re.S)
    if len(names) != (16 if macro else 2):
        sys.exit(f"found {len(names)} instances of {kind}; is the netlist flat?")
    inner, enable = ("i_SRAM_1P_behavioral_bm_bist.memory", "A_MEN") if macro else ("mem", "req_i")
    writes, reads, unknown = [], [], []
    for name in names:
        name = name.strip() + (" " if name.startswith("\\") else "")
        dmem = int("u_dmem" in name)
        if macro:
            bank = int(re.search(r"gen_bank\[(\d+)\]", name).group(1))
            sel, word = f"{{space, index}} == {{1'd{dmem}, 3'd{bank}, index[10:0]}}", "index[10:0]"
        else:
            sel, word = f"space == 1'd{dmem}", "index"
        writes.append(f"    if ({sel}) dut.{name}.{inner}[{word}] = data;")
        reads.append(f"    if ({sel}) ram_read = dut.{name}.{inner}[{word}];")
        unknown.append(f"(^dut.{name}.{enable} === 1'bx)")
    return "\n".join([
        "  task ram_write(input logic space, input logic [13:0] index, input logic [31:0] data);",
        *writes, "  endtask",
        "  function logic [31:0] ram_read(input logic space, input logic [13:0] index);",
        "    ram_read = '0;", *reads, "  endfunction",
        "  function logic ram_request_unknown(input logic unused);",
        f"    ram_request_unknown = {' || '.join(unknown)};", "  endfunction", "",
    ])  # fmt: skip


FLOP = r"sg13g2_dfrbpq?_\d\s+(\\\S+\s|\w+)\s*\([^;]*?;"


def pin(cell, name):
    """The net on a pin, or an empty string if the pin is open."""
    found = re.search(rf"\.{name}\s*\(([^)]*)\)", cell)
    return " ".join(found.group(1).split()) if found else ""


def flop_checks(netlist):
    """Testbench access to every flip-flop, named by its instance."""
    drivers = {}  # net: input of the buffer that drives it, or None for a tie cell
    for m in re.finditer(r"sg13g2_(buf|dlygate4sd\d|tiehi)_?\d*\s+(?:\\\S+\s|\w+)\s*\([^;]*?;", netlist):
        tie = m.group(1) == "tiehi"
        output = pin(m.group(0), "L_HI" if tie else "X")
        if output:  # clock tree loads have none
            drivers[output] = None if tie else pin(m.group(0), "A")
    flops, fixed = [], []
    for m in re.finditer(FLOP, netlist):
        name, net = m.group(1), pin(m.group(0), "RESET_B")
        while drivers.get(net):
            net = drivers[net]
        (fixed if net in ("1'b1", "") or drivers.get(net, "") is None else flops).append((name, pin(m.group(0), "Q")))
    # The macro version of sram_wrap has a bank select of three bits without a
    # reset per RAM: no read data is used before a read has set it.
    if len(fixed) != (6 if SRAM in netlist else 0):
        sys.exit(f"flip-flops without a reset: {fixed}")
    if len(flops) < 2000 or re.search(r"sg13g2_(sdf|dl[hl]|lgcp|slgcp)", netlist):
        sys.exit("unexpected set of flip-flops or latches; flop_checks() needs a look")
    return "\n".join([
        f"  localparam integer FLOPS = {len(flops)};",
        "  function integer flops_at(input logic value);", "    flops_at = 0;",
        *(f"    if (dut.{n}.Q === value) flops_at = flops_at + 1;" for n, _ in flops), "  endfunction",
        "  task show_unreset;",
        *(f'    if (dut.{n}.Q !== 1\'b0) $display("not reset: %0s", "{(n.strip() + " " + q).replace(chr(92), "")}");' for n, q in flops),
        "  endtask", "",
    ])  # fmt: skip


def plant(netlist, fault):
    """Breaks one cell: `reset:N` ties off the reset of flip-flop N, `gate:N`
    swaps XOR/XNOR or NAND/NOR gate N for the other. N indexes the netlist."""
    if fault == "no-reset":
        return netlist  # planted by the testbench
    kind, index = fault.split(":")
    pattern = FLOP if kind == "reset" else r"sg13g2_(?:xnor2|xor2|nand2|nor2)_1\s+(?:\\\S+\s|\w+)\s*\([^;]*?;"
    found = list(re.finditer(pattern, netlist))
    match = found[int(index) % len(found)]
    text = match.group(0)
    if kind == "reset":
        new = re.sub(r"\.RESET_B\s*\([^)]*\)", ".RESET_B(1'b1)", text)
    else:
        a = re.match(r"sg13g2_([a-z]+2)", text).group(1)
        b = {"xnor2": "xor2", "xor2": "xnor2", "nand2": "nor2", "nor2": "nand2"}[a]
        new = text.replace(f"sg13g2_{a}", f"sg13g2_{b}", 1)
        if a.startswith("x"):  # the output is X on XOR, Y on XNOR
            new = re.sub(r"\.[XY](\s*\()", r".Y\1" if b == "xnor2" else r".X\1", new)
    print(f"planted {fault}: {' '.join(text.split())}\n     -> {' '.join(new.split())}")
    return netlist[: match.start()] + new + netlist[match.end() :]


def build(args, out, fault=None):
    """Compiles netlist and testbench; returns the simulator command."""
    out.mkdir(parents=True, exist_ok=True)
    netlist = args.netlist.read_text()
    checks = flop_checks(netlist)  # of the intact netlist
    top = "chip" if re.search(r"^module chip\b", netlist, re.M) else "soc"
    if fault:
        netlist = plant(netlist, fault)
    power = bool(re.search(r"\.VDD\s*\(", netlist))
    put(out / "netlist.v", netlist)
    put(out / "ram_access.svh", ram_access(netlist) + checks)
    models = out / "cells.v"
    put(models, cell_models(args.sim))
    files = [models, out / "netlist.v", HERE / "gate_tb.sv"]
    if "sram_wrap" in netlist and SRAM not in netlist:
        ram = (ROOT / "rtl/soc/sram_wrap.sv").read_text()
        if args.sim == "icarus":
            ram = ram.replace("rdata_o <= ", "rdata_o <= #0.1 ")
        put(out / "sram_wrap.sv", "`timescale 1ns/10ps\n" + ram)
        files.insert(1, out / "sram_wrap.sv")
    defines = ["FUNCTIONAL"] + ["CHIP"] * (top == "chip") + ["USE_POWER_PINS"] * power
    if args.sim == "icarus":
        exe = out / "gate.vvp"
        sh("iverilog", "-g2012", "-o", exe, "-s", "gate_tb", f"-I{out}", *(f"-D{d}" for d in defines), *files)
        return ["vvp", "-n", str(exe)]
    sh(
        "verilator", "--binary", "--timing", "-j", str(args.j), "-O3", "--x-initial", "unique", "--x-assign", "unique",
        "--top-module", "gate_tb", "--Mdir", out / "obj", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-CFLAGS", "-O1 -std=c++20 -fcoroutines",
        f"-I{out}", *(f"-D{d}" for d in defines), *files,
    )  # fmt: skip
    return [str(out / "obj/Vgate_tb"), "+verilator+rand+reset+2"]


# ---------------------------------------------------------------- the programs


def compile_asm(source, out, *flags):
    sh(f"{CC}gcc", *MARCH, "-nostdlib", "-nostartfiles", "-static", "-Wl,--no-warn-rwx-segments",
       "-T", ROOT / "tests/riscv-tests/link.ld", *flags, source, "-o", out)  # fmt: skip
    return out


def put(path, text):
    """Leaves an unchanged file alone, so that Verilator can skip the rebuild."""
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def symbol(elf, name):
    return next(int(line.split()[0], 16) for line in sh(f"{CC}nm", elf).splitlines() if line.split()[-1] == name)


class Job:
    """One simulation: serial script, preloaded RAM and where the result goes."""

    def __init__(self, name, elf, tohost, timeout):
        self.name, self.elf, self.tohost, self.timeout = name, elf, tohost, timeout
        self.lines, self.ram = [], ""

    def send(self, data):
        self.lines += [f"0 {b:x}" for b in data]

    def expect(self, data):
        self.lines += [f"1 {b:x}" for b in data]

    def load(self, elf):
        for data in frames(elf):
            self.send(data)
            self.expect(b"K")


def programs(args, tests, out):
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    if "hello" in tests:
        elf = compile_asm(HERE / "hello.S", out / "hello.elf")
        job = Job("hello", elf, symbol(elf, "tohost"), 3_000_000)
        job.expect(b"R")
        job.load(elf)
        job.expect(SMALL_TEXT)
        jobs.append(job)
    if "hello-c" in tests:
        # As tb/soc/test_soc.py builds it: 16 clocks per bit.
        sh("make", "-f", "sw/sw.mk", "hello", "SW_CONSOLE=uart", f"BUILD={out}", f"SW_CPU_HZ={FAST_DIV}000000",
           "SW_OPT=-O2 -DUART_BAUD=1000000")  # fmt: skip
        elf = out / "sw/rv32im_zicsr_zifencei-uart/hello.elf"
        job = Job("hello-c", elf, symbol(elf, "tohost"), 20_000_000)
        job.expect(b"R")
        job.load(compile_asm(HERE / "fast_uart.S", out / "fast_uart.elf"))
        job.lines.append(f"2 {FAST_DIV:x}")
        job.expect(b"R")
        job.load(elf.with_suffix(".bin"))
        job.expect(FULL_TEXT)
        jobs.append(job)
    if "isa" in tests:
        for suite, names in ISA.items():
            for test in names:
                flags = [] if test in IN_IMEM else ["-Wl,--defsym=DATA_BASE=0x10000000"]
                src = args.riscv_tests / "isa"
                elf = compile_asm(src / suite / f"{test}.S", out / f"{suite}-{test}.elf",
                                  *flags, "-I", args.env / "p", "-I", src / "macros/scalar")  # fmt: skip
                job = Job(f"{suite}-{test}", elf, symbol(elf, "tohost"), 300_000)
                for base, data in segments(elf):
                    data += bytes(-len(data) % 4)
                    job.ram += "".join(
                        f"{base + i:x} {int.from_bytes(data[i : i + 4], 'little'):x}\n" for i in range(0, len(data), 4)
                    )
                job.expect(b"R")  # the boot ROM runs, and an empty load starts the program
                job.send(frame(0))
                job.expect(b"K")
                jobs.append(job)
    return jobs


def random_seeds(sim, count):
    """Seeds that leave the flip-flops random until reset. In the others the reset
    synchroniser comes up at 0 and clears the rest, which proves less."""
    seeds = []
    for seed in range(1, 200):
        text = subprocess.run([*sim, f"+verilator+seed+{seed}", "+probe"], capture_output=True, text=True).stdout
        ones, total = map(int, re.search(r"before reset: (\d+) of (\d+)", text).groups())
        if ones > total // 4:
            seeds.append(seed)
        if len(seeds) == count:
            return seeds
    sys.exit("no seed gives a random state before reset")


def reset_sweep(sim, seeds):
    """Start-up only, from many states: a flip-flop that ignores reset passes for
    a cleared one in half of them."""
    bad = {}
    for seed in seeds:
        text = subprocess.run([*sim, f"+verilator+seed+{seed}", "+reset_only"], capture_output=True, text=True).stdout
        if not re.search(r"^PASS: reset", text, re.M):
            bad[seed] = text
    print(f"reset state        {len(seeds) - len(bad)} of {len(seeds)} random states cleared")
    for text in list(bad.values())[:1]:
        print("\n".join(text.splitlines()[:8]))
    return not bad


def run(sim, out, job, seed):
    out.mkdir(parents=True, exist_ok=True)
    script, ram = out / f"{job.name}.serial", out / f"{job.name}.ram"
    script.write_text("\n".join(job.lines) + "\n")
    ram.write_text(job.ram)
    cmd = [*sim, f"+script={script}", f"+ram={ram}", f"+tohost={job.tohost:x}", f"+timeout={job.timeout}", f"+seed={seed}"]
    if "+verilator+rand+reset+2" in cmd:
        cmd.append(f"+verilator+seed+{seed}")
    start = time.time()
    done = subprocess.run(cmd, capture_output=True, text=True)
    (out / f"{job.name}-{seed}.log").write_text(done.stdout + done.stderr)
    verdict = re.findall(r"^(?:PASS|FAIL):.*", done.stdout, re.M)
    text = verdict[0] if verdict else f"FAIL: no verdict, exit {done.returncode}: {(done.stdout + done.stderr)[-300:]}"
    print(f"{job.name:<18} seed {seed}  {text}  [{time.time() - start:.0f} s]", flush=True)
    return len(verdict) == 1 and verdict[0].startswith("PASS")


def simulate(args):
    """Runs the selected tests in one simulator; returns the exit code."""
    tests = args.tests or (["hello", "isa"] if args.sim == "icarus" else ["hello", "hello-c", "isa"])
    print(args.sim, flush=True)
    jobs = programs(args, tests, args.out / "programs")
    if args.only:
        missing = set(args.only) - {j.name for j in jobs}
        if missing:
            sys.exit(f"no such test: {', '.join(sorted(missing))}")
        jobs = [j for j in jobs if j.name in args.only]

    def run_all(out, fault=None):
        sim = build(args, out, fault) + ["+no_reset"] * (fault == "no-reset")
        if args.sim == "verilator":
            seeds = random_seeds(sim, max(args.seeds, RESET_STATES))
            cleared = [reset_sweep(sim, seeds)]
        else:
            seeds, cleared = list(range(1, args.seeds + 1)), []
        with ThreadPoolExecutor(args.j) as pool:
            todo = [(j, s) for s in seeds[: args.seeds] for j in jobs]
            return cleared + list(pool.map(lambda t: run(sim, out / "runs", *t), todo))

    if not args.fault:
        results = run_all(args.out / args.sim)
        print(f"{sum(results)} of {len(results)} runs passed")
        return 0 if all(results) else 1
    missed = 0
    for fault in args.fault:
        caught = not all(run_all(args.out / f"{args.sim}-fault", fault))
        missed += not caught
        print(f"{fault}: {'caught' if caught else 'MISSED'}")
    return 1 if missed else 0


def routed_netlist(run):
    """The final netlist of a LibreLane run. A run that stopped early also has a
    `final` directory, so check that it was routed and that nothing is newer."""
    if not list(run.glob("*-openroad-detailedrouting")):
        sys.exit(f"{run} has no detailed routing")
    final = list((run / "final/nl").glob("*.nl.v"))
    if len(final) != 1:
        sys.exit(f"{run} has no final netlist")
    # Steps are numbered, and so are the steps inside a composite one.
    steps = [n for n in run.glob("[0-9]*/**/*.nl.v")]
    last = max(steps, key=lambda n: [int(d.split("-")[0]) for d in n.relative_to(run).parts[:-1]])
    if last.read_bytes() != final[0].read_bytes():
        sys.exit(f"{final[0]} is not the netlist of the last step, {last}")
    return final[0]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--netlist", type=Path, help="netlist, or a finished LibreLane run directory; default: synthesise rtl/ now")
    p.add_argument("--signoff", action="store_true", help="everything in verilator from two random states, then two tests in icarus")
    p.add_argument("--sha256", help="expected checksum of the netlist; --signoff needs it when given a file")
    p.add_argument("--sim", choices=["icarus", "verilator"], default="verilator")
    p.add_argument("--tests", nargs="+", choices=["hello", "hello-c", "isa"], help="default: all; no hello-c in icarus")
    p.add_argument("--only", nargs="+", help="run only the ISA tests with these names, e.g. rv32um-div")
    p.add_argument("--seeds", type=int, default=1)
    p.add_argument("--fault", nargs="+", help="plant these faults (no-reset, reset:N, gate:N), one at a time; each must be caught")
    p.add_argument("--riscv-tests", type=Path, default=RV_TOOLS / "src/riscv-tests")
    p.add_argument("--env", type=Path, help="riscv-test-env checkout, default: the one in riscv-tests")
    p.add_argument("--out", type=Path, default=ROOT / "build/gate")
    p.add_argument("-j", type=int, default=1, help="processes")
    args = p.parse_args()
    args.out = args.out.resolve()
    args.env = args.env or args.riscv_tests / "env"
    os.environ["PATH"] = f"{RV_TOOLS}/venv/bin:{os.environ['PATH']}"

    if args.signoff and (args.fault or args.only or args.tests):
        p.error("--signoff runs a fixed set of tests")
    if args.signoff and not (args.netlist and (args.netlist.is_dir() or args.sha256)):
        p.error("--signoff needs --netlist with a run directory, or with a file and --sha256")
    if not args.netlist:
        args.netlist = args.out / "soc.nl.v"
        log = sh(RV_TOOLS / "venv/bin/python3", HERE / "synth.py", args.netlist)
        (args.out / "synth.log").write_text(log)
    elif args.netlist.is_dir():
        args.netlist = routed_netlist(args.netlist.resolve())
    # Work on a copy, so that a flow still running cannot change it half way.
    data = args.netlist.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    print(f"netlist {args.netlist}\nsha256  {digest}", flush=True)
    if args.sha256 and args.sha256.lower() != digest:
        sys.exit(f"wrong netlist: expected sha256 {args.sha256}")
    args.out.mkdir(parents=True, exist_ok=True)
    args.netlist = args.out / "input.nl.v"
    args.netlist.write_bytes(data)
    if not args.signoff:
        return simulate(args)
    args.sim, args.seeds = "verilator", 2
    failed = simulate(args)
    args.sim, args.seeds, args.tests, args.only = "icarus", 1, ["isa"], ["rv32ui-add", "rv32um-mul"]
    failed |= simulate(args)
    print(f"gate-level sign-off: {'FAIL' if failed else 'PASS'}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
