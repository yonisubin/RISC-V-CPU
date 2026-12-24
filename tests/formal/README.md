# Formal checks

riscv-formal compares what the core reports for each retired instruction (RVFI)
with the ISA, for every instruction sequence, load value, wait state and
interrupt pattern up to a fixed number of cycles from reset. Install the tools
with `tools/setup.sh formal`; `run.py --help` lists the options.

| Target | What it runs |
|---|---|
| `make formal` | all checks on `rtl/core/core.sv`: RV32IM, CSRs, consistency |
| `make formal-cover` | injected bugs are found; each instruction can retire at the check cycle |
| `make formal-ref` | the same machinery on `tb/ref/core_single.sv`, with injected bugs |

`core_rvfi.sv` turns the core's retire trace into RVFI, so the core needs no
extra ports. `wrapper_core.sv` surrounds it with free inputs: instructions, load
data, lost fetch grants, peripheral wait states, interrupts and `mtime`. What is
assumed about them:

- The RAM holds its output while nothing is requested. The core relies on this.
- The memory block ignores data requests to peripherals, unmapped addresses and
  stores to the ROM. The core makes them without looking at the address, and
  `bus_dmem` does not count them as accesses.
- For `hang` and `liveness` only: at most two lost grants or wait states in a
  row, no interrupts, no WFI.
- For `csrc_any` only: no trapped `mscratch` access. That check ignores the
  trap flag; `csrw` covers accesses that trap without reason.

## Limits

- Bounded: the `.cfg` files give the depth in cycles. A pass is not a proof
  beyond it.
- At depth 20, `bus_dmem` takes about 32 minutes and `reg` about 40. All the
  others together take about 10 minutes with four jobs.
- M runs with riscv-formal's replacement operations (`altops/`). They check
  operands, results, stalls and flushes around `mul` and `div`, with a much
  shorter division. The real multiplier and divider are not checked here.
- CSRs: `mscratch` read-back and traps on illegal CSR accesses. Trap causes,
  `mtval`, `mepc`, interrupt priority and the counters are not checked.
- MRET, WFI, ECALL, EBREAK and FENCE have no instruction check of their own.
  The register and PC consistency checks still cover them.
- The memory block is not included. Its map is restated in `map.sv`.
