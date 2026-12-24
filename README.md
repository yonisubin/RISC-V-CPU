# RISC-V CPU

A 32-bit RV32IM processor with a 5-stage pipeline and a small SoC around it,
written in SystemVerilog and taken from RTL to a chip layout with open-source
tools only. The target process is IHP SG13G2 (130 nm).

**Status:** M1 is complete: a single-cycle RV32I core runs the official
instruction tests in simulation. Next is the 5-stage pipeline (M2); see the
milestones in the [specification](docs/SPEC.md#milestones).

## Getting started

On Ubuntu 24.04:

```sh
tools/setup.sh        # installs pinned tools into /opt/rv (override with RV_TOOLS)
make lint test        # lint, unit tests, instruction tests
make gds-smoke        # takes a small counter from RTL to a checked GDSII layout
```

`tools/setup.sh sim` installs only what `make lint test` needs. The full setup
also builds Spike from source, which takes several minutes.

## Layout

| Path | Contents |
| --- | --- |
| `rtl/` | Synthesizable core and SoC |
| `tb/` | cocotb unit tests and the Verilator simulator |
| `tests/` | Instruction and trap tests |
| `sw/` | Linker script and programs |
| `asic/` | Layout flow configuration and sign-off checks |
| `tools/` | Toolchain setup |
| `docs/` | [Specification](docs/SPEC.md), [decisions](docs/decisions.md), [results](docs/results.md) |
