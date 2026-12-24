# Architecture certification tests (ACT4)

The official tests from [riscv-arch-test](https://github.com/riscv/riscv-arch-test).
The framework picks the tests that apply to our configuration, gets the expected
results from the Sail reference model and links them into the test programs. Each
program checks itself and reports through `tohost`, like riscv-tests.

```
tests/act4/setup.sh                              # once, after tools/setup.sh sim
tests/act4/run.py --sail                         # check the programs on Sail itself
tests/act4/run.py --sim SIM --sim-large SIM256   # RV32IM + Zicsr + Zifencei + M-mode
tests/act4/run.py --config rv32i --sim SIM ...   # before CSRs and traps exist
```

`run.py` fails if any test fails, cannot run or is missing.

| File | Purpose |
| --- | --- |
| `rv32im/rv32im.yaml` | What the core implements; selects the tests |
| `rv32im/sail.json` | The same facts for Sail, plus the memory map |
| `rv32im/rvmodel_macros.h` | How a test ends and raises interrupts |
| `rv32im/link.ld` | Code in instruction RAM, data in data RAM |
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

## What the simulator must provide

- CLINT at `0x0200_0000` with `msip` at +0, `mtimecmp` at +0x4000 and `mtime` at
  +0xBFF8, the usual offsets.
- A test-only word register at `0x3000_0004` for the machine external interrupt:
  writing `0x8000_0800` raises it and `0x0000_0800` clears it. Sail has the same device.
- An access fault at `0x4000_0000`.

## Choices the specification leaves open

The expected results contain these. If the core does something else that is legal,
change the configuration, not the test.

- `mtval` is 0 after EBREAK (Spike writes the PC) and the address after an access fault.
- A misaligned access to unmapped memory reports the misalignment.
- Bit 1 of `mtvec` always reads 0; writing a reserved mode keeps the old mode.
- CSRs that need other modes (`medeleg`, `mcounteren`, `menvcfg`, `pmpcfg0`, `hpmcounter3`
  and so on) are illegal instructions.
