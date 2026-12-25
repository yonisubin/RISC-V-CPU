# Version 1: what was built, why, and how to use it

This is a guide to the whole project: a 32-bit RISC-V processor, the small system around
it, and its chip layout. It covers what was done, the engineering decisions behind it, and
how to run, program and rebuild it. Three other documents go deeper:

- [SPEC.md](SPEC.md): what the design does, in full detail.
- [decisions.md](decisions.md): the numbered list of design decisions.
- [results.md](results.md): every measurement and check, with its limits.

**Where it stands.** The design is complete, tested in simulation and laid out as a chip
that passes sign-off at 50 MHz with documented exceptions. It has not been manufactured.
[Required before that](#before-manufacturing) are a design rule check with Magic that
includes the insides of the memories, a comparison of layout and circuit down to the
transistors, timing with the metal fill, and an answer from IHP about two recommended pad
rules.

- [What was built](#what-was-built)
- [How it was built](#how-it-was-built)
- [Engineering decisions](#engineering-decisions)
- [How it was checked](#how-it-was-checked)
- [How to use it](#how-to-use-it)
- [Limits](#limits)

## What was built

![The finished chip layout, without metal fill](images/chip.png)

*The finished layout, drawn without metal fill. The 16 yellow blocks are the memories:
instruction RAM in the left half, data RAM in the right. The band between the two rows
holds all the logic. The squares around the edge are the 36 bond pads.*

| | |
| --- | --- |
| Processor | RV32IM with Zicsr and Zifencei, machine mode only, 5-stage pipeline |
| Memory | 64 KiB instruction RAM, 64 KiB data RAM, boot ROM |
| Peripherals | Timer, serial port (UART), 16 general-purpose pins (GPIO) |
| Speed | 50 MHz in the slowest case checked (1.08 V, 125 °C) |
| Performance | 2.73 CoreMark/MHz, 1.33 DMIPS/MHz |
| Process | IHP SG13G2, 130 nm, with an open design kit |
| Chip size | 4.324 × 2.434 mm, 38,617 standard cells and 16 memory macros |
| Pads | 20 signals and 16 supplies |

Everything is open source: the design, the tools and the process design kit.

## How it was built

Each milestone ended with a test that had to pass before the milestone was ticked.

| Milestone | What was done | Main result |
| --- | --- | --- |
| M0 Tools and flow | Pinned tools, CI, a small counter taken all the way to a layout | The whole flow worked before there was a processor |
| M1 Single-cycle core | The simplest correct RV32I core, with the modules the pipeline shares | 83 of 83 instruction test runs pass |
| M2 Pipeline | The 5-stage core, compared with the Spike reference simulator | 3.0 million random instructions, no mismatch |
| M3 Hazards | Longer random runs, hazard coverage and formal proofs | 10.0 million instructions, 62 of 62 formal checks |
| M4 Traps | CSRs, exceptions, interrupts | 56 of 56 trap cases |
| M5 Multiply and divide | The M extension and the RISC-V certification tests | 105 of 105 certification tests |
| M6 System | Boot ROM, UART loader, timer, GPIO | Boots from ROM, loads a program over UART and runs it |
| M7 Benchmarks | CoreMark and Dhrystone | Scores above |
| M8 Layout | The core alone, then the full chip with memories and pads | Sign-off at 50 MHz with documented exceptions |

M9 is a list of optional extensions, such as caches, compressed instructions or a debug
port. None has been started.

## Engineering decisions

### Choosing the target

**A chip instead of an FPGA.** The goal was a design ready for a real chip, made with
open tools only. That decides many details below: memories that wake up with random
contents, one clock edge of memory latency, and bugs that cannot be patched later.

**IHP SG13G2.** Memory takes most of the area, so the memory macros decided the process.
IHP offers a 2048 × 32 macro with byte writes; 128 KiB takes 16 of them. The largest
one in GF180, another open process, would have needed 256.

**50 MHz.** The memory macro alone needs about 9 ns of a 20 ns cycle at the slow corner.
A target of 100 MHz would have left almost nothing for logic.

**Machine mode only, no operating system.** The chip is meant for learning and for bare-metal
C. Leaving out user mode, memory protection and caches keeps it small enough to check well.

### The processor

**Five classic stages.** Fetch, decode, execute, memory, write-back; one instruction at a
time, in order. Results are forwarded, so most dependent instructions run back to back.

**Prediction without tables.** Backward branches are assumed taken, forward ones not. That
fits loops and costs no storage. A wrong guess costs two cycles, and a correct guess of a
taken branch costs one.

**Fetching with the next address.** The memories answer one cycle after they get an
address. Fetch therefore sends the *next* program counter, and loads and stores send their
address from the execute stage, so data arrives one stage later without an extra wait.

**Stores that cannot be undone.** A store leaves from the execute stage, before older
instructions have finished. It must not happen if one of those traps. So every memory
exception is found by the end of execute, and a store is blocked if an older
instruction carries a trap. The simulator checks this with a second copy of memory that
only completed stores may change.

**The tightest path.** The path to the memory address limits the clock. Loads, stores and
JALR got an adder of their own, and the core requests memory without waiting to hear
whether the address is valid. The memory ignores requests that are not meant for it.
Neither costs a cycle.

**A slower multiplier, on purpose.** An early multiplier took two cycles. It looked fine
after synthesis, but in a trial layout with realistic wires it missed 50 MHz by 8.6 ns. Splitting it into four smaller
multipliers hardly helped, because each still ends in a long carry chain. The answer was
to cut where only two numbers are left to add. A multiply now takes three cycles, and
CoreMark fell from 2.80 to 2.73 per MHz.

**A small divider.** Division takes 33 cycles, one bit at a time. It is rare enough in
most code that a faster and larger one was not worth it.

**Interrupts attach early.** An interrupt is tied to an instruction in decode, but never
behind an instruction that is still changing the interrupt enable. Otherwise an interrupt
could slip into a section that had just switched interrupts off.

### The system

**A boot ROM and a serial loader.** RAM is random at power-up, so the chip cannot start
from it. The ROM holds a small loader that uses registers only. Each block it receives has
a checksum, and a damaged block is asked for again.

**Instruction RAM that can be written.** The loader has to store programs there. The RAM
has a single port, so fetch waits one cycle when data uses it.

**The same memory macro twice.** A larger macro would have saved about 10% of the area,
but it cannot write single bytes.

**Reset that needs no clock.** Reset takes effect at once, even if the clock is not running,
and is released in step with the clock. Every register is reset, the register file
included, which makes the
simulation match the chip. In one gate-level run every flip-flop starts as unknown, to show
that reset alone is enough.

### The layout

**The core first.** The core was laid out alone before the full chip, because it takes little
more than an hour from source to checked layout on a machine with four cores. It paid off:
a check added later showed ten nets that drove 10 or 16 gates where the cell library allows 8. Four of them
were clock buffers, and only a different spacing of the buffers in the clock tree fixed those.

**Placement.** The 16 memories stand in two rows with their pins facing each other. All
logic sits in the 400 µm channel between them, close to every memory. The macros and
pads, not the logic, set the chip's size.

**Honest wire estimates.** The tool's default averaged all metal layers, including two
that the design kit lists with no capacitance. Wires looked a third too light, and the tool
stopped fixing timing too early. The estimate now uses only the layers that signals use.

**Repairs after routing.** Real wires were longer than estimated, and weak cells had to drive
up to 1.8 mm. Two rounds of added buffers fixed that. Only the wires around them were
routed again.

**The transmit pad.** It is a two-way pad used only as an output. The output-only pad made
the supply ring break the limits for antenna effects, which are charges that build up on
long wires during manufacturing and can damage transistors.

**Power straps.** The generated straps were 6 µm wide and 2 µm apart, which misses a
recommended spacing. A separate step trims them to 5 µm, with 4 µm between them.
Timing did not change.

**Metal fill.** Manufacturing needs an even density of metal. IHP's fill script left five
squares 5 nm too narrow, so the flow now removes such pieces and checks for them.

## How it was checked

The rule was that no single method is trusted alone, and that the checks themselves must be
tested.

### The design

| Method | What it showed |
| --- | --- |
| Unit tests | Each module on its own, including edge cases |
| Official instruction tests | 127 of 127 runs pass |
| RISC-V certification tests (ACT4) | 105 of 105 pass; 14 of them check nothing on this core |
| Random programs against Spike | 10,041,336 instructions and 147,176 interrupts, no mismatch |
| Formal proofs | 62 of 62 hold for every program, up to 20 or 28 cycles after reset |
| Gate-level simulation | The final gates boot and run programs; 73 of 73 runs pass |

**Testing the tests.** Known bugs were planted in the design to see whether the tests
notice. All 50 on the final list are caught
([results](results.md#repeated-on-the-final-chip-rtl)). This was worth it: along the way it exposed several
gaps, among them an interrupt test that could not fail.

### The layout

The full chip passes the timing, wiring and manufacturing checks, except for the
[accepted exceptions](results.md#accepted-exceptions). The worst timing margins are
+1.559 ns for setup and +0.174 ns for hold, over three corners.

Three lessons shaped these checks:

**A clean result can mean that nothing was checked.** The layout tools can skip a step
with only a warning, and Magic can be stopped halfway and still seem to report zero errors.
`asic/check_signoff.py` therefore fails when a result is missing, unfinished or belongs to
another layout.

**Magic depends on how a layout is divided.** Its design rule check gives 116 errors for one
IHP pad at one position and 0 at another. Real errors inside cells can be missed in the
same way. The chip was therefore cut into 493 overlapping windows, each flattened and
checked by itself: 0 errors. To test the method, 112 errors were planted, and all were found.
The insides of the memories were left out of this check. KLayout's rules did cover them.

**Tools share blind spots.** Neither Magic nor KLayout's main rules report a wire that lies
wholly on metal fill. A small extra script looks for exactly that, and found none.

## How to use it

The commands below are for Ubuntu 24.04, from the top of the repository.

### Install and test

```sh
tools/setup.sh sim spike              # simulator, compiler, reference model
export PATH=/opt/rv/venv/bin:$PATH    # only needed for commands outside make
make lint test                        # the full regression, a few minutes
make run-hello                        # compiles a C program and runs it
```

The last command should print `hello world -2 00abc 1.500` and `PASS`. All other test
targets are listed in the [README](../README.md#tests-and-tools).

### Write a program

Save this as `blink.c` in the top folder. It toggles pin 0 from a timer interrupt.

```c
#include <stdint.h>
#include <stdio.h>
#include "runtime.h"

#define REG(a)    (*(volatile uint32_t *)(a))
#define GPIO_OUT  REG(0x20001004)
#define GPIO_OE   REG(0x20001008)
#define MTIMECMP  0x02004000
#define MTIME_LO  REG(0x0200BFF8)            // microseconds since reset

#ifndef PERIOD_US
#define PERIOD_US 500000
#endif

static volatile uint32_t ticks;

// The attribute makes GCC save the registers and return with mret.
__attribute__((interrupt("machine"), aligned(4))) static void on_timer(void) {
  REG(MTIMECMP) += PERIOD_US;                // low half only: good for 71 minutes
  GPIO_OUT ^= 1;
  ticks++;
}

int main(void) {
  GPIO_OE = 1;                               // pin 0 is an output
  REG(MTIMECMP) = MTIME_LO + PERIOD_US;
  REG(MTIMECMP + 4) = 0;
  __asm__ volatile("csrw mtvec, %0" ::"r"(on_timer));
  __asm__ volatile("csrs mie, %0" ::"r"(1 << 7));  // timer interrupt
  __asm__ volatile("csrsi mstatus, 8");            // interrupts on
  for (uint32_t seen = 0; seen < 4;) {
    __asm__ volatile("wfi");
    if (ticks != seen) printf("tick %lu\n", (unsigned long)(seen = ticks));
  }
  return 0;
}
```

Compile it with the project's start-up code and linker script, then run it in the simulator:

```sh
riscv64-unknown-elf-gcc --specs=picolibc.specs --picolibc-buildtype=release \
  -march=rv32im_zicsr_zifencei -mabi=ilp32 -O2 -Wall -Isw/common \
  -nostartfiles -T sw/common/c.ld -Wl,--no-warn-rwx-segments -DPERIOD_US=2000 \
  -o blink.elf sw/common/crt0.S sw/common/console.c blink.c
build/sim/Vtb_top --max-cycles 10000000 blink.elf
```

It prints `tick 1` to `tick 4` and then `PASS`. Things to know:

- **For the chip,** add `-DCONSOLE_UART`, so that `printf` uses the serial port, and leave
  out `-DPERIOD_US=2000`. Without the option, `printf` only works in the simulator.
- **Returning 0 from `main` means success.** On the chip the program then stays in a loop.
- **An unexpected trap** ends the program with code 1000 plus the trap cause.
- **Room:** code, constants and initial data must fit in 64 KiB together. Constants and data are copied
  to data RAM at the start, which also holds the stack.
- **To look inside,** add `--vcd trace.vcd` for waveforms or `--log trace.log` for a list of all
  completed instructions. Waveforms grow by about 7 MB per 1,000 cycles.

### Memory map

| Address | What | Access |
| --- | --- | --- |
| `0x0000_0000` | Instruction RAM, 64 KiB; programs start here | Bytes, halfwords, words |
| `0x0001_0000` | Boot ROM, 4 KiB; reset starts here | Read only |
| `0x0200_0000` | Timer and software interrupt (CLINT) | Words only |
| `0x1000_0000` | Data RAM, 64 KiB | Bytes, halfwords, words |
| `0x2000_0000` | UART | Words only |
| `0x2000_1000` | GPIO | Words only |

Any other address, or a smaller access to a peripheral, causes an access fault.

| Register | Address | Meaning |
| --- | --- | --- |
| `msip` | `0x0200_0000` | Bit 0 raises the software interrupt |
| `mtimecmp` | `0x0200_4000`, `…4004` | The timer interrupt is pending while `mtime` ≥ this value |
| `mtime` | `0x0200_BFF8`, `…BFFC` | Microseconds, 64 bits |
| UART `DATA` | `0x2000_0000` | Write to send a byte; read to take a received one |
| UART `STATUS` | `0x2000_0004` | Bit 0 byte received, 1 ready to send, 2 overrun, 3 framing error; write 1 to clear bits 2 and 3 |
| UART `DIV` | `0x2000_0008` | Clock cycles per bit; 434 after reset, which is 115200 baud |
| UART `CTRL` | `0x2000_000C` | Bit 0 raises the external interrupt while a byte waits |
| GPIO `IN` | `0x2000_1000` | Pin levels |
| GPIO `OUT` | `0x2000_1004` | Output levels |
| GPIO `OE` | `0x2000_1008` | 1 drives the pin; all pins are inputs after reset |

### Load a program over the serial port

No chip exists yet, so this has only been done in simulation, both with the source code
and with the final gates of the layout. `make soc` repeats the first. On a real chip:

1. Supply 1.2 V to the core and 3.3 V to the pads, and a 50 MHz clock to `clk_pad`.
2. Connect a **3.3 V** serial adapter to `uart_rx_pad` and `uart_tx_pad`, 115200 baud, 8N1.
3. Release `rst_n_pad`, which is active low. The chip sends `R` when it is ready.
4. Send the program, which starts by itself:

```sh
pip install pyserial
python3 sw/boot/uart_load.py blink.elf /dev/ttyUSB0
```

The script then shows what the program prints. An 18 KB program takes about two seconds.
To load another one, reset the chip. The format of the blocks is described in
`sw/boot/boot.S`.

### Pads

Nine per side, in this order. "Supply" stands for `VDD`, `VSS` or `IOVDD`, `IOVSS`.

| Side | Pads |
| --- | --- |
| South, left to right | `clk`, `rst_n`, VDD, VSS, `uart_rx`, IOVDD, IOVSS, `uart_tx`, `gpio 0` |
| East, bottom to top | `gpio 1`, `gpio 2`, VDD, VSS, `gpio 3`, IOVDD, IOVSS, `gpio 4`, `gpio 5` |
| North, left to right | `gpio 10`, `gpio 9`, VDD, VSS, `gpio 8`, IOVDD, IOVSS, `gpio 7`, `gpio 6` |
| West, bottom to top | `gpio 15`, `gpio 14`, VDD, VSS, `gpio 13`, IOVDD, IOVSS, `gpio 12`, `gpio 11` |

### Look at the finished layout

The layout files are planned as part of a release of version 1, which is not published yet.

```sh
xz -dk final9_filled.gds.xz
sha256sum final9_filled.gds
```

The checksum must be `4d57e904b1880fe32abb1a88a60540484e0e10b07b8252692a3f5e31c796c72b`.
Every result for the full chip in this repository belongs to that file. To open it with
the process's layer names and colours:

```sh
tools/setup.sh asic                   # layout tools and process design kit
klayout -l /opt/rv/pdk/ihp-sg13g2/libs.tech/klayout/tech/sg13g2.lyp final9_filled.gds
```

The core alone is in `core_only.gds.xz`. Its unpacked checksum must be
`3aaf7fff7cd409cdc68b06cc15792e026f3923f94b809d0fbfd131cc557f79ff`.

### Change the design and rebuild the layout

1. **Change the source** in `rtl/` and run `make lint test`. For changes to the core, also run
   `make mutate`, `make lockstep N=1e7` and `make formal` (first `tools/setup.sh formal`).
2. **Check area and timing early** with `make synth`. It has no wires yet, so it is optimistic.
3. **Check the chip's source** with `make chip-rtl`. It adds the pads and the real memory macros.
4. **Run `make chip-route`** for the first pass of the layout, up to routing.
5. **Finish the layout and check it** with the numbered steps in
   [asic/README.md](../asic/README.md#from-source-to-a-checked-chip): added buffers, trimmed
   power straps, metal fill, then every check. `asic/check_signoff.py` gives the verdict.

There is no single command for the finished chip. The first two steps take under 40 minutes on
four cores. Repeated on unchanged source, they gave a very similar chip but not the same one, and it
needs one more buffer ([details](../asic/README.md#rebuilding-version-1)). The exact layout of
version 1 therefore exists only as stored files. The buffers listed in `asic/chip/config.yaml`, `eco_routed.yaml` and `eco_routed2.yaml`
are for this exact netlist. After a change to the design, the timing
report has to show again which wires need one, and the accepted exceptions have to be looked at again.

`make gds-smoke` runs the whole flow on a small counter in a few minutes. It is the
quickest way to see whether the tools are installed properly.

## Limits

- **Never manufactured.** All results come from simulation and analysis.
- **Room for programs:** 64 KiB for code and initial data, 64 KiB for data and stack. There is no
  connection to external memory.
- **No debug port.** A program on the chip can only be followed over the serial port or the pins.
- **No scan chain,** so there is no built-in way to test manufactured chips for defects.
- **Timing leaves out the metal fill,** which adds a little capacitance.
- **Formal proofs** cover a limited number of cycles, and not the arithmetic of the multiplier and divider.

### Before manufacturing

- A clean Magic design rule check that includes the insides of the memories.
- A comparison of layout and circuit down to the transistors. The one done here compares
  the wiring between cells and uses IHP's cells as delivered.
- IHP's answer about two recommended rules for the pads, `Pad.d1R` and `Pad.fR`.
- Timing with the metal fill included.

The complete list of exceptions and open points is in the [results](results.md#m8-chip-layout).

## Third-party parts

The bond pad in `asic/chip/bondpad/` comes from IHP's layout template (Apache License 2.0).
The layout contains IHP's standard cells, memories and pads from the
[IHP Open PDK](https://github.com/IHP-GmbH/IHP-Open-PDK).
