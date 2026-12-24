#!/usr/bin/env python3
"""Plants known bugs in copies of the design and checks that the tests notice.

Each bug is an exact text replacement. A bug that no longer applies is an error,
so this list has to follow the RTL. A build failure does not count as noticing.
"""

import argparse
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "build" / "mutation"

CORE = "rtl/core/core.sv"
FETCH = "rtl/core/fetch.sv"
MEMORY = "rtl/soc/memory.sv"

# (name, file, original, replacement)
BUGS = [
    # Forwarding
    ("no rs1 forward from MEM", CORE,
     "if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[19:15])", "if (1'b0)"),
    ("no rs2 forward from MEM", CORE,
     "if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[24:20])", "if (1'b0)"),
    ("no rs1 forward from WB", CORE,
     "else if (mem_wb_q.rd_we && mem_wb_q.instr[11:7] == id_ex_q.instr[19:15])", "else if (1'b0)"),
    ("no rs2 forward from WB", CORE,
     "else if (mem_wb_q.rd_we && mem_wb_q.instr[11:7] == id_ex_q.instr[24:20])", "else if (1'b0)"),
    ("forward writes to x0", CORE, "if (id_ex_q.instr[19:15] != '0) begin", "if (1'b1) begin"),
    ("forward ignores rd_we", CORE,
     "if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[24:20])",
     "if (ex_mem_q.valid && ex_mem_q.instr[11:7] == id_ex_q.instr[24:20])"),
    ("no regfile bypass", CORE, ".BYPASS(1'b1)", ".BYPASS(1'b0)"),
    # Stalls
    ("no load-use stall", CORE, "(if_id_q.valid && load_use);", "(1'b0 && load_use);"),
    ("load-use ignores rs2", CORE, "(ctrl_id.uses_rs2 && if_id_q", "(1'b0 && if_id_q"),
    ("stall does not insert a bubble", CORE,
     "if_id_q.valid && !stall_id && !redirect_ex && !trap;", "if_id_q.valid && !redirect_ex && !trap;"),
    # Redirects
    ("EX redirect does not flush ID", CORE,
     "if_id_q.valid && !stall_id && !redirect_ex && !trap;", "if_id_q.valid && !stall_id && !trap;"),
    ("ID redirect does not flush IF", CORE,
     "else if (redirect) if_id_q.valid", "else if (trap || redirect_ex) if_id_q.valid"),
    ("ID redirect beats EX redirect", CORE,
     "redirect_ex ? target_ex : target_id", "redirect_id ? target_id : target_ex"),
    ("not-taken misprediction ignored", CORE,
     "taken != id_ex_q.predicted_taken", "taken && !id_ex_q.predicted_taken"),
    ("ID redirect during a stall", CORE, "!if_id_q.fetch_err && !stall_id && predict", "!if_id_q.fetch_err && predict"),
    ("JALR keeps bit 0", CORE, "{addr_ex[31:1], 1'b0}", "addr_ex"),
    ("FENCE.I does not refetch", CORE, "(ctrl_ex.fence_i) begin\n      redirect_ex = ok_ex && !stall_ex;",
     "(ctrl_ex.fence_i) begin\n      redirect_ex = 1'b0;"),
    # Fetch and memory arbitration
    ("fetch ignores lost grant", FETCH, "valid_o <= imem_gnt_i;", "valid_o <= imem_gnt_i || 1'b1;"),
    ("fetch wins over data", MEMORY, "assign imem_gnt_o = !d_use_imem;", "assign imem_gnt_o = 1'b1;"),
    ("load data from the wrong RAM", MEMORY, "dsel_iram_q <= dmem_req_i && d_sel_imem", "dsel_iram_q <= dmem_req_i && d_sel_dmem"),
    ("boot ROM data not selected", MEMORY, "dsel_rom_q  <= dmem_req_i && d_sel_rom;", "dsel_rom_q  <= 1'b0;"),
    ("address from a stale base register", CORE, "addr_ex = rs1_ex +", "addr_ex = id_ex_q.rs1 +"),
    ("fetch fault not reported", MEMORY, "fetch_err_q <= !fetch_ok;", "fetch_err_q <= 1'b0 && fetch_ok;"),
    # Traps
    ("store after a trap still writes", CORE,
     "assign ok_ex = id_ex_q.valid && !id_ex_q.exc && !older_exc;", "assign ok_ex = id_ex_q.valid && !id_ex_q.exc;"),
    ("only MEM traps block stores", CORE, "ex_mem_q.exc || mem_wb_q.exc;", "ex_mem_q.exc;"),
    ("misaligned store still writes", CORE, "access && !misaligned;", "access;"),
    ("misaligned jump not caught", CORE, "(ctrl_ex.jalr && addr_ex[1]) ||", "1'b0 ||"),
    ("trap does not flush ID", CORE, "!redirect_ex && !trap;", "!redirect_ex;"),
    ("trap returns to the wrong vector", CORE, "(trap ? trap_vector :", "(trap ? {trap_vector[31:3], 3'b0} :"),
    ("mtval holds the pc for illegal", CORE, "id_ex_d.tval = if_id_q.instr;", "id_ex_d.tval = if_id_q.pc;"),
    ("illegal CSR not caught", CORE, "if (ctrl_ex.csr && csr_illegal)", "if (1'b0 && csr_illegal)"),
    ("sub-word MMIO accepted", CORE, "(dmem_mmio_i && id_ex_q.instr[13:12] != 2'b10)", "1'b0"),
    # Interrupts, CSRs and long instructions
    # Not listed, because results stay right and only time is lost: starting a divide
    # or a RAM access behind a waiting peripheral access. Both are simply repeated.
    ("interrupt during a CSR write", CORE,
     "irq_pending && !(id_ex_q.valid && (id_ex_q.ctrl.csr || id_ex_q.ctrl.mret))", "irq_pending"),
    ("CSR does not wait for older ones", CORE, "ctrl_ex.csr && (ex_mem_q.valid || mem_wb_q.valid)", "1'b0"),
    ("CSR instruction counted twice", CORE, "&& !mem_wb_q.is_csr)", ")"),
    ("WFI does not wait", CORE, "(ctrl_ex.wfi && !wfi_wake_q)", "1'b0"),
    ("WFI needs MIE to wake", CORE, "(ctrl_ex.wfi && !wfi_wake_q)", "(ctrl_ex.wfi && !irq_pending)"),
    ("divide result taken early", CORE, "(ctrl_ex.div && !div_done)", "1'b0"),
    ("forwarded operand lost in a stall", CORE, "id_ex_q.rs1 <= rs1_ex;", "id_ex_q.rs1 <= id_ex_q.rs1;"),
    ("MMIO does not wait", CORE, "mmio_valid_o && !mmio_ready_i;", "1'b0 && !mmio_ready_i;"),
    ("multiply does not stall", CORE, "(ctrl_ex.mul && !mul_ready_q)", "1'b0"),
    ("multiply flag not cleared", CORE, "mul_ready_q <= ok_ex && ctrl_ex.mul && stall_ex && mul_busy_q;",
     "mul_ready_q <= mul_busy_q;"),
    ("multiply one cycle short", CORE, "stall_ex && mul_busy_q;", "stall_ex;"),
    ("MULHSU treats b as signed", "rtl/core/mul.sv", "b_neg = !op_i[1] &&", "b_neg = op_i != 2'b11 &&"),
    ("remainder sign from the quotient", "rtl/core/div.sv", "op_i[1] ? a_neg :", "1'b0 ? a_neg :"),
    # Datapath blocks
    ("SRA shifts in zeros", "rtl/core/alu.sv", "op_i == ALU_SRA && a_i[31]", "1'b0"),
    ("SLT is unsigned", "rtl/core/alu.sv", "(a_i[31] != b_i[31]) ? a_i[31] : ltu", "ltu"),
    ("SH always writes the low half", "rtl/core/store_align.sv", "offset_i[1] ? 4'b1100 : 4'b0011", "4'b0011"),
    ("long branch offsets wrong", "rtl/core/immgen.sv", "instr_i[7], instr_i[30:25], instr_i[11:8]",
     "instr_i[31], instr_i[30:25], instr_i[11:8]"),
    ("reserved store widths accepted", "rtl/core/decoder.sv", "funct3 inside {3'b000, 3'b001, 3'b010};",
     "funct3 != 3'b111;"),
]  # fmt: skip

# Quickest first; each bug stops at the first layer that notices it.
LAYERS = ["lockstep", "traps", "interrupts", "memory", "isa", "unit"]


def plant(index: int) -> tuple[str, list[str], str]:
    name, file, old, new = BUGS[index]
    work = WORK / str(index)
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "build", "runs"))
    text = (work / file).read_text()
    if text.count(old) != 1:
        return name, [], f"ERROR: original text found {text.count(old)} times in {file}"
    (work / file).write_text(text.replace(old, new))

    def make(target):
        cmd = ["make", "-C", work, target, "SIM_REF=", "VERILATOR_FLAGS=-Wno-fatal", "OPT=-O0", "N=200000"]
        return subprocess.run(cmd, capture_output=True, text=True).returncode == 0

    if not make("build/sim/Vtb_top"):
        return name, [], "ERROR: does not build"
    caught = next(([layer] for layer in LAYERS if not make(layer)), [])
    shutil.rmtree(work)
    return name, caught, ""


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    p.add_argument("filter", nargs="?", default="", help="only bugs whose name contains this")
    args = p.parse_args()
    chosen = [i for i, bug in enumerate(BUGS) if args.filter in bug[0]]
    missed = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for name, caught, error in pool.map(plant, chosen):
            missed += not caught
            print(f"{error or ('caught' if caught else 'MISSED'):<7} {name:<36} {' '.join(caught)}", flush=True)
    print(f"{len(chosen) - missed} of {len(chosen)} planted bugs caught")
    return 1 if missed or not chosen else 0


if __name__ == "__main__":
    sys.exit(main())
