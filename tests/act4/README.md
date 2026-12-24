# Architecture certification tests (ACT4)

The official tests from [riscv-arch-test](https://github.com/riscv/riscv-arch-test).
The framework picks the tests that apply to our configuration, gets the expected
results from the Sail reference model and links them into the test programs. Each
program checks itself and reports through `tohost`, like riscv-tests.

```
tests/act4/setup.sh                              # once, after tools/setup.sh sim
tests/act4/build_sim.sh                          # the two simulators below
tests/act4/run.py --sim build/act4/sim/Vtb_top --sim-large build/act4/sim-256k/Vtb_top
tests/act4/run.py --sail                         # check the programs on Sail itself
```

`run.py` fails if any test fails, cannot run or is missing. A failing test prints what
it expected. `--config rv32i` selects the tests for a core without CSRs and traps.

| File | Purpose |
| --- | --- |
| `rv32im/rv32im.yaml` | What the core implements; selects the tests |
| `rv32im/sail.json` | The same facts for Sail, plus the memory map |
| `rv32im/rvmodel_macros.h` | How a test ends and raises interrupts |
| `rv32im/link.ld` | Code in instruction RAM, data in data RAM |
| `sim/tb_top.sv` | Our testbench plus a register that raises the external interrupt |
| `sim/256k/memory.sv` | `rtl/soc/memory.sv` with larger RAMs |
| `rv32i/` | RV32I_Zifencei without CSRs or traps; shares the rest with `rv32im/` |

`rv32im.yaml` and `sail.json` must agree with each other and with `docs/SPEC.md`.

## Tests larger than 64 KiB

11 of the 105 tests do not fit the chip's RAMs: `I-jal` needs 130 KiB of code
because it tests jumps across their whole range, `Sm_Zicntr` needs 104 KiB of data,
and nine `Sm_mcsr_walk` tests need up to 74 KiB. None is excluded. `run.py` checks the
size of each program and runs these on the simulator given as `--sim-large`: the same
core with 256 KiB per RAM. Without one they count as failures. The larger instruction
RAM covers the boot ROM's addresses, which no test uses. Everything else runs with the
chip's sizes.

## Differences from the chip

Both simulators run the real core and peripherals. They add a word register at
`0x3000_0004` that raises (`0x8000_0800`) or clears (`0x0000_0800`) the machine external
interrupt, because no peripheral can do that without outside input. Sail has the same
register. `sim/tb_top.sv` and `sim/256k/memory.sv` are edited copies: when the originals
change, change these too.

## Tests that check nothing here

The framework selects by the extensions a test file requires, but guards single cases
inside it. In 14 of the 105 programs every case needs S-mode or the hypervisor, so only
the common start-up and shut-down code runs: `Exceptions_Sm_medeleg_{m,s,u}`,
`Interrupts_Sm_{mip_seip,priority_mideleg_M,priority_mie_M_vs,trigger_M_reg,trigger_M_vs,trigger_vsti_sstc_M,write_stip_sstc}`,
`Sm_satp_from_{m,s}`, `Sm_scsr_from_m` and `Sm_shadow`. The other 91 test the core.

## Choices the architecture leaves open

The expected results contain these. If the core does something else that is legal,
change the configuration, not the test.

- `mtval` is the PC after EBREAK and the address after an access fault (`docs/SPEC.md`).
- A misaligned access to unmapped memory reports the misalignment.
- Bit 1 of `mtvec` always reads 0; writing a reserved mode keeps the old mode.
- CSRs that need other modes (`medeleg`, `mcounteren`, `menvcfg`, `pmpcfg0`, `hpmcounter3`
  and so on) are illegal instructions.
