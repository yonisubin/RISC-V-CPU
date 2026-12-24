# Formal checks

riscv-formal compares what the core reports for each retired instruction (RVFI)
with the ISA, for every instruction sequence, load value, wait state and
interrupt pattern up to a fixed number of cycles from reset. Install the tools
with `tools/setup.sh formal`; `run.py --help` lists the options.

| Target | What it runs |
|---|---|
| `make formal` | all checks on `rtl/core/core.sv`, RV32I |
| `make formal-full` | the same with M and CSRs; needs RVFI ports, see below |
| `make formal-cover` | injected bugs are found; each instruction can retire at the check cycle |
| `make formal-ref` | the same machinery on `tb/ref/core_single.sv`, with injected bugs |

## The two core setups

`run.py core` looks for `rvfi_valid` in `core.sv`.

- Absent: RV32I only. `core_rvfi.sv` rebuilds RVFI from the pipeline registers
  by name, `wrapper_core.sv` and `core.cfg` apply. The core stops at a trap, so
  nothing after a trap is checked.
- Present: `wrapper_soc.sv` and `soc.cfg` apply, `--isa rv32im` and `--csr`
  become available, and the ports below are needed. Once the core is there, the
  first setup can be deleted.

Both leave instructions, load data and lost fetch grants free. The one RAM
property assumed is that it holds its output while nothing is requested.

## What the core must provide

`wrapper_soc.sv` lists the memory, peripheral and interrupt ports. In addition,
under `` `ifdef RISCV_FORMAL``, one RVFI channel, as outputs named `rvfi_*`:

| Signal | Rule |
|---|---|
| `valid`, `order[63:0]` | one cycle per instruction leaving WB, trapping ones included, flushed ones never; order counts up from 0 |
| `insn[31:0]` | the instruction word |
| `trap`, `halt`, `intr` | took an exception; always 0; first instruction of an interrupt handler |
| `mode[1:0]`, `ixl[1:0]` | 3 and 1 |
| `rs1_addr`, `rs2_addr`, `rs1_rdata`, `rs2_rdata` | operand values after forwarding; address and value 0 for x0 and for a field the instruction does not use |
| `rd_addr`, `rd_wdata` | both 0 when no register is written |
| `pc_rdata`, `pc_wdata` | this PC and the next one: target, `mepc` for MRET, trap vector for a trap |
| `mem_addr` | word-aligned |
| `mem_rmask`, `mem_wmask` | byte lanes used; 0 on a trap |
| `mem_rdata`, `mem_wdata` | the word as on the bus, before load alignment |

## Limits

- Bounded: the `.cfg` files give the depth in cycles. A pass is not
  a proof beyond it.
- M runs with riscv-formal's replacement operations (`altops/`). They check
  operands, results, stalls and flushes around `mul` and `div`, with a division
  of three cycles instead of 33. The real multiplier and divider are not
  checked here.
- CSRs: `mscratch` read-back and traps on illegal CSR accesses. Trap causes,
  `mtval`, `mepc`, interrupt priority and the counters are not checked.
- MRET, WFI, ECALL, EBREAK and FENCE have no instruction check of their own.
  The register and PC consistency checks still cover them.
- Sub-word peripheral accesses must trap (`formal_subword_io` in `map.sv`).
