# RISC-V CPU

A 32-bit RV32IM processor with a 5-stage pipeline and a small SoC around it,
written in SystemVerilog and taken from RTL to a chip layout with open-source
tools only. The target process is IHP SG13G2 (130 nm).

**New here?** The [guide to version 1](docs/writeup.md) explains what was built, why it is
built that way, and how to use it.

**Status:** the core, the SoC and the full chip layout are complete, with one check still
partial: Magic's DRC of the full chip left out the SRAM interiors, and a complete one is
required before manufacturing. In simulation without delays, the chip's final gates boot
from ROM, load a program over UART and run it. The layout checks, the accepted exceptions
and what else is needed before manufacturing are in the
[results](docs/results.md#m8-chip-layout). The chip has not been fabricated.

| | |
| --- | --- |
| Instruction set | RV32IM, Zicsr, Zifencei; machine mode |
| Pipeline | 5 stages, in order, full forwarding, static branch prediction |
| Memory and peripherals | 64 KiB + 64 KiB RAM, boot ROM, timer, UART, GPIO |
| CoreMark | 2.73 CoreMark/MHz |
| Dhrystone | 1.33 DMIPS/MHz |
| Checked against | Spike, over 10 million random instructions with interrupts; the ACT4 certification tests |

Everything measured, with its limits, is in the [results](docs/results.md).

## Getting started

On Ubuntu 24.04:

```sh
tools/setup.sh sim spike   # pinned tools into /opt/rv (override with RV_TOOLS)
make lint test             # the full regression
make run-hello             # compiles a C program and runs it on the core
```

Spike is built from source, which takes a few minutes. `tools/setup.sh` without
arguments also installs the chip layout tools and the process design kit.

## Tests and tools

| Command | What it does |
| --- | --- |
| `make unit` | Unit tests of each module |
| `make isa` | Official instruction tests (riscv-tests) |
| `make traps interrupts` | Every trap cause; timer and software interrupts, WFI |
| `make memory` | Memory boundaries, forwarded addresses, multiplies in a row |
| `make lockstep N=1e7 SEED=42` | Compares random programs with Spike, instruction by instruction |
| `make coverage` | The same, and checks that every pipeline hazard occurred |
| `make mutate` | Plants known bugs and checks that the tests notice them |
| `make soc` | Boots the SoC and loads a program through its serial pins |
| `make act4` | Architecture certification tests; run `tests/act4/setup.sh` first |
| `make run-coremark run-dhrystone` | Benchmarks; see `sw/sw.mk` for full-length runs |
| `make synth` | Core area and timing before layout (needs `tools/setup.sh asic`) |
| `make formal` | Proves instructions and hazards for every input, up to a limited number of cycles; run `tools/setup.sh formal` first |
| `make gate` | Runs the synthesised gates instead of the source code (needs `tools/setup.sh sim asic`) |
| `make drc-precheck-test` | Checks the fast layout pre-check against the PDK's own rules (needs `tools/setup.sh asic`) |
| `make gds-smoke` | Takes a small counter to a checked GDSII layout |
| `make chip-rtl` | Checks the full chip's source with the PDK's pads and SRAMs |
| `make chip-route` | First pass of the full chip's layout; the steps after it are in [asic/README.md](asic/README.md#from-source-to-a-checked-chip) |

## Writing a program

`sw/hello/hello.c` is the smallest C example. The start-up code and linker script are
in `sw/common/`. In simulation, programs are loaded straight into RAM; on the chip,
the boot ROM receives them over UART, sent by `sw/boot/uart_load.py`.

## Repository

| Path | Contents |
| --- | --- |
| `rtl/core/`, `rtl/soc/` | The core; memories, boot ROM and peripherals |
| `tb/` | Unit and SoC tests, and the Verilator simulator |
| `tests/` | Instruction, trap, interrupt, random and certification tests |
| `sw/` | Start-up code, bootloader, example and benchmarks |
| `asic/` | Synthesis and layout configuration, sign-off checks |
| `tools/` | Toolchain setup |
| `docs/` | [Guide to version 1](docs/writeup.md), [specification](docs/SPEC.md), [decisions](docs/decisions.md), [results](docs/results.md) |
