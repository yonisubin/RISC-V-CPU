# RISC-V CPU

A 32-bit RV32IM processor with a 5-stage pipeline and a small SoC around it,
written in SystemVerilog and taken from RTL to a chip layout with open-source
tools only. The target process is IHP SG13G2 (130 nm).

**Status:** the 5-stage RV32IM pipeline with traps and interrupts runs in simulation and
matches the Spike reference model on millions of random instructions. See the
milestones in the [specification](docs/SPEC.md#milestones).

## Getting started

On Ubuntu 24.04:

```sh
tools/setup.sh        # installs pinned tools into /opt/rv (override with RV_TOOLS)
make lint test        # lint, unit, instruction and random tests
make gds-smoke        # takes a small counter from RTL to a checked GDSII layout
```

`tools/setup.sh sim spike` installs only what `make lint test` needs. Spike is
built from source, which takes a few minutes.

Other targets: `make lockstep N=1e7 SEED=42` compares more random programs with
Spike, and `make mutate` plants known bugs to check that the tests notice them.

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
