# Formal checks

riscv-formal compares what the core reports for each retired instruction (RVFI)
with the ISA, for every instruction sequence, load value, wait state and
interrupt pattern up to a fixed number of cycles from reset. Install the tools
with `tools/setup.sh formal`; `run.py --help` lists the options.

| Target | What it runs |
|---|---|
| `make formal` | all checks on `rtl/core/core.sv` |
| `make formal-cover` | injected bugs are found; each instruction can retire at the check cycle |
| `make formal-ref` | the same machinery on `tb/ref/core_single.sv`, with injected bugs |

## What the core must provide

Under `` `ifdef RISCV_FORMAL``, one RVFI channel, as outputs named `rvfi_*`:

| Signal | Rule |
|---|---|
| `valid`, `order[63:0]` | one cycle per instruction leaving WB, trapping ones included, flushed ones never; order counts up from 0 |
| `insn[31:0]` | the instruction word |
| `trap`, `halt`, `intr` | took an exception; always 0; first instruction of an interrupt handler |
| `mode[1:0]`, `ixl[1:0]` | 3 and 1 |
| `rs1_addr`, `rs2_addr`, `rs1_rdata`, `rs2_rdata` | operand values after forwarding; 0 for x0 |
| `rd_addr`, `rd_wdata` | both 0 when no register is written |
| `pc_rdata`, `pc_wdata` | this PC and the next one: target, `mepc` for MRET, trap vector for a trap |
| `mem_addr` | word-aligned |
| `mem_rmask`, `mem_wmask` | byte lanes used; 0 on a trap |
| `mem_rdata`, `mem_wdata` | the word as on the bus, before load alignment |

## Limits

- Bounded: `single.cfg` and `core.cfg` give the depth in cycles. A pass is not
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
