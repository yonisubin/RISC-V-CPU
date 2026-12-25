# Milestone results

## M0: tools and flow

| Check | Result |
| --- | --- |
| Lint (Verilator `-Wall`) | Clean |
| Unit tests | 2 of 2 pass: `counter`, `sram_wrap` |
| Simulator smoke test | ELF loads into both RAMs and reads back with no mismatches |
| CI on GitHub Actions | Passes: lint, tests and the counter layout |
| Counter layout, 150 × 150 µm | Sign-off passes: DRC (Magic and KLayout), LVS, antenna, timing |

Counter timing at 50 MHz, worst slack in ns:

| Corner | Setup | Hold |
| --- | --- | --- |
| Fast, 1.32 V, −40 °C | 14.76 | 0.19 |
| Typical, 1.20 V, 25 °C | 14.26 | 0.41 |
| Slow, 1.08 V, 125 °C | 13.35 | 0.80 |

This used one parasitic extraction corner (nominal), the PDK's default. LVS compares
the wiring between cells, not the insides of IHP's cells
([details](../asic/README.md#what-lvs-compares)).

## M1: single-cycle RV32I

| Check | Result |
| --- | --- |
| Lint (Verilator `-Wall`) | Clean |
| Unit tests | 9 of 9 pass |
| `rv32ui` | 83 of 83 runs pass |
| Trap cases | 27 of 27 stop at the right instruction with the right cause |
| Planted bugs | 17 of 17 caught, one only after the simulator was made to check that a trapping instruction changes no state |

- Each `rv32ui` test runs twice, with its data in data RAM and in instruction
  RAM. Three runs are excluded: `ma_data` (both), which expects misaligned
  accesses to work, and `fence_i` with data in data RAM, which would execute
  from that RAM.
- The tests use a reduced environment without CSRs or trap handlers. The stock
  one replaces it in M4. Until then a trap ends the simulation.
- `rv32ui` alone misses some bugs that the unit tests catch: branch and jump
  offsets beyond a few KiB, illegal encodings, and the register file bypass,
  which the single-cycle core does not use.

## M2: five-stage pipeline

| Check | Result |
| --- | --- |
| Lint and unit tests | Clean; 9 of 9 pass |
| `rv32ui` | 83 of 83 runs pass on the pipeline and on the single-cycle core |
| Trap cases | 47 of 47, now including stores right behind a trapping instruction |
| Random programs against Spike | 3.0 million instructions (seeds 5000 to 5051), no mismatches |
| Planted bugs (`make mutate`) | 30 of 30 caught |

- CPI is 1.28 on these random programs, which are far denser in hazards than
  real code. The figure for real programs comes with the benchmarks in M7.
- The first planting run missed two bugs because of gaps in the tests: random
  programs never had a load directly before a backward branch, and the simulator
  compared memory one cycle too early after a trap. Both are fixed.
- Not done yet: area and timing of the synthesised core.

## M4 and M5: CSRs, traps, interrupts, multiply and divide

| Check | Result |
| --- | --- |
| Lint and unit tests | Clean; 17 of 17 pass |
| `rv32ui`, `rv32um`, `rv32mi` (stock environment) | 127 of 127 runs pass |
| Trap cases | 56 of 56 |
| Directed interrupt tests | Pass without and with random peripheral wait states (5 seeds) |
| Random programs against Spike | 4.0 million instructions (seeds 20000 to 20107), no mismatches, 57,867 interrupts at random times |

- Left out of `rv32mi`: `breakpoint` (needs debug trigger registers) and
  `pmpaddr` (needs physical memory protection). Neither is in the spec.
- Spike cannot match the time an interrupt arrives. A third of the random
  programs therefore take interrupts in the core only, and must behave as if
  none had happened.
- The planted bugs exposed one gap. The directed test for an interrupt right
  after `mstatus.MIE` is cleared could not fail, because it read its counter in
  the very instruction that was interrupted. It now checks where the interrupt
  was taken, and catches the bug. The core was correct.
- Planted bugs: 49 were tried and 46 caught. Besides the one above, two were
  missed that cannot give a wrong result, only lose time, so they are off the list:
  starting a divide or a RAM access behind a waiting peripheral access.

### Certification tests (ACT4)

105 of 105 selected tests pass (`make act4`), which completes the M5 gate. What the
number does not say:

- 14 of the 105 check nothing on this core, because every case in them needs S-mode
  or the hypervisor. `tests/act4/README.md` names them.
- 11 need more than 64 KiB, so they run on the same core with 256 KiB RAMs.
- External interrupts come from a register that only the testbench has.
- Versions: riscv-arch-test c7ca1b7, Sail 0.17.1, GCC 15.2.0.

### Repeated on the final chip RTL

The multiplier and the memory address path changed after the first layout trials.
On the result (commit 369bcac) lint, unit, instruction, trap, interrupt and SoC tests
pass again, and so does ACT4 with 105 of 105. New is `make memory`: both sides of every
memory boundary, forwarded addresses, multiplies in a row and data read from the ROM.
All 49 planted bugs were caught, and so was a 50th added later, which breaks reads from
the ROM. The random programs and benchmarks below are from this version too.

## M6: SoC

`make soc`: 4 of 4 pass. The SoC starts from the boot ROM with random RAM contents,
loads a program through its serial pins and prints "hello world", on the pipeline
and on the single-cycle core. The other two tests check the peripherals over the
bus and that the ROM matches its source.

## Core synthesis

`make synth`, IHP SG13G2, 50 MHz, before layout: 22,025 cells and 0.333 mm² of
cell area (final chip RTL, commit 369bcac). Setup slack at the slow corner is 8.3 ns
overall and 13.0 ns between registers.

These figures are optimistic: there are no wire delays, and the port delays that
stand for the SRAMs and the address decode are estimates (`asic/core/core.sdc`).
The area includes the registers of the retire trace, which the chip does not
have. Hold is not met yet, which is normal before the clock tree exists.

## M7: benchmarks

Simulated at 50 MHz from on-chip RAM, compiled with GCC 13.2.0.

| Benchmark | Score | Flags |
| --- | --- | --- |
| CoreMark 1.0, performance run | **2.73 CoreMark/MHz** (136.5 iterations/s, 13.2 s, CPI 1.31) | `-O3 -funroll-loops -march=rv32im_zicsr_zifencei -mabi=ilp32` |
| Dhrystone 2.2 | **1.33 DMIPS/MHz** (429 cycles per run, 2.6 s, CPI 1.31) | `-O2 -fno-inline` |

- Both CoreMark runs (1800 iterations with the performance and the validation
  seeds) last over 10 s and report correct operation, as a valid score requires.
- Measured on the final chip RTL (commit 369bcac). CoreMark was 2.80 when a multiply
  took two cycles instead of three.
- To repeat: `make run-coremark COREMARK_ITERATIONS=1800`, the same with
  `COREMARK_RUN=VALIDATION`, and `make run-dhrystone DHRY_RUNS=300000`.

## M3: random programs

| Check | Result |
| --- | --- |
| Random programs against Spike | 268 programs, 10,041,336 instructions, 147,176 interrupts, no mismatches (final chip RTL, seeds from 2000000) |
| Hazard coverage | 72 of 72 cases seen at least 10 times in 1.0 million instructions |
| CPI | 1.91 on these programs, which are full of hazards, divides and wait states; 1.31 on CoreMark |

### Formal checks

`make formal` on the final chip RTL (commit 369bcac): 62 of 62 checks pass. Each one
holds for every program and input, but only up to a number of cycles after reset:

| Checks | Depth in cycles |
| --- | --- |
| Liveness | 28 |
| All others | 20 |

9 of 9 bugs injected into the core were found, and all 45 RV32IM instructions can be
reached where the checks look at them (`make formal-cover`). Not covered:

- the arithmetic of the multiplier and the divider, which are replaced by simpler
  stand-ins; the unit tests and random programs check it
- trap causes, `mtval`, `mepc`, interrupt priority and the counters
- whether the memory ignores requests outside its range; `make memory` and the random
  programs check that

The M3 gate, depth 20 in every check, is met. At first the checks ran in several batches.
The nightly CI job has since passed all 62 in one `make formal`, in 36 minutes (commit
41abca1), together with 105 of 105 certification tests and 10,056,873 new random
instructions without a mismatch. In the batches, the slowest were `bus_dmem` (1,891 s) and `reg` (2,388 s).

## M8: chip layout

The full chip: SoC, 16 SRAM macros, pads, seal ring and metal fill, 4.324 × 2.434 mm,
in IHP SG13G2 at 50 MHz. It has not been fabricated. How it was built, and more on
each exception, is in [asic/README.md](../asic/README.md).

Layout file: SHA-256 `4d57e904b1880fe32abb1a88a60540484e0e10b07b8252692a3f5e31c796c72b`

| Worst slack in ns | Slow, 1.08 V, 125 °C | Typical, 1.20 V, 25 °C | Fast, 1.32 V, −40 °C |
| --- | --- | --- | --- |
| Setup | +1.559 | +8.187 | +11.762 |
| Hold | +0.739 | +0.378 | +0.174 |

Timing uses the wires extracted from the routed layout, at the nominal extraction
corner. The PDK has no SRAM library at −40 °C, so the fast corner uses the one for
−55 °C; hold from flip-flops into the SRAM may be slightly optimistic.

| Check | Result |
| --- | --- |
| LVS (Netgen), wiring between cells | 38,981 instances and 38,558 nets match, 0 differences |
| Layout exported by Magic and by KLayout | 0 differences |
| Routing rules and antenna (OpenROAD) | 0 violations |
| Maximum capacitance, power grid connections | 0 violations |
| Density (KLayout) | 0 violations |
| Antenna (KLayout) | 0 violations |
| KLayout DRC, main deck | 0 violations: 37 of 37 tables, 550 rules |
| KLayout DRC, second deck | 272 of 272 rules: no required rule violated; one recommended rule, Pad.d1R, not met in 72 places (accepted, see below) |
| Magic DRC in flat windows, without the SRAM interiors | 0 errors in 493 of 493 windows; all 112 planted errors found |
| Metal fill | All 24 tiles are filled, no fill shape is too narrow, and nothing but the seal ring and fill changed |
| Supplies traced through the real pads, Metal1 to TopMetal2 | Pass: no supply or signal pads connected to each other |
| Overlaps between pads and the metal above | 0 on the pads' real shapes, Metal2 and up only |

What the DRC decks are, all from the IHP Open PDK at commit e73adb4:

- **Main deck:** `ihp-sg13g2.drc`, 37 tables, without its recommended rules, as IHP's
  LibreLane configuration sets it. IHP's own `run_drc.py` checks them by default.
- **Second deck:** `sg13g2_maximal.drc`, 272 rules, seven of them recommended.
  IHP says that these rules have not been verified or tested. LibreLane does not run them.
- KLayout version 0.30.14 ran both.

### Magic DRC of the full chip

Magic's `drc(full)` ran on the final layout, with metal fill and seal ring, in 493
overlapping windows. Each window was flattened first, because Magic can miss errors inside
cells ([details](../asic/README.md#magic-drc-in-flat-windows)). It reported 0 errors. As a
test, 112 errors of ten rules, 11 of them beside an SRAM, were planted in 12 windows, and
Magic found all of them ([record](signoff/chip/magic_windows.json)).

Magic did not check:

- the SRAMs, except their Metal1 to Metal4 shapes that come within 15 µm of the edge, nor
  the distance from the chip's own shapes to everything left out;
- wires that lie wholly on metal fill of the same layer. KLayout's main deck does not
  report them either, so `asic/chip/fill_on_metal.py` looked for them in the final layout:
  no fill shape touches a drawn shape of its layer.

KLayout's main deck, without its recommended rules, and its second deck ran on the complete
layout, SRAMs and fill included. The project owner decided to finish the milestone without the SRAM interiors in Magic.
A clean Magic DRC of the complete chip is required before manufacturing.

`asic/check_signoff.py --magic-drc-windows` ends with
([whole output](signoff/chip/check_signoff.txt)):

> SIGN-OFF PASSED, with the exceptions above. Magic DRC: in flat windows; in the SRAMs it
> saw only the Metal1 to Metal4 shapes within 15 um of the edge

Without that option it fails, because LibreLane's own Magic step was not completed on the
full chip.

### Accepted exceptions

- **Slew on two GPIO pads.** `gpio[2]` and `gpio[4]` take 3.508 ns when their output
  switches off, at the slow corner. The limit is 3.500 ns. The edges that they drive meet it.
- **Fanout.** 31 nets have more loads than the cell library's default of 8, only
  because of antenna diodes. None drives more than 8 gates.
- **One open pin.** The input side of the UART transmit pad, `u_pad_uart_tx/p2c`,
  is not used.
- **Paths without a timing check.** The reset pad up to its synchroniser is not checked
  at all. The first flip-flops of the 17 input synchronisers are exempt from hold.
  These pads are asynchronous.
- **Pad.d1R, a recommended rule.** The rule recommends 11.2 µm between the opening of a
  bond pad and active area. In 72 places, to the IO cell and the `sg13g2_Filler200` next
  to it, it is less: 8.1 µm in 36 and 10.9 µm on the diagonal in the other 36. IHP's own
  cells and bond pad cause it. IHP should be asked before a tape-out.

The main deck's 12 recommended rules were run once, apart from sign-off. Only `Pad.fR`,
in its six variants from Metal2 to TopMetal2, is not met, with 602 markers. It recommends
that metal leaves a bond pad for 7 µm. The markers are at all 36 pads, where the bond pad
meets IHP's IO cell, and none is in the chip's own wiring. In the one pad looked at closely
the metal leaves for 3 µm. This is another question for IHP.

### Trimmed power straps

The 46 power straps in TopMetal2 came out of the flow 6 µm wide and 2 µm apart. The
recommended rule TM2.bR asks for 5 µm next to lines wider than 5 µm. The project owner
decided to meet it: a separate step trims the straps to 5 µm, with 4 µm between them.
No place breaks the rule now (`asic/chip/strap_spacing.py`). All six slacks
are the same as before the trim.

### Limits

- LVS compares the wiring between cells. The insides of IHP's standard cells, SRAMs and
  pads are not compared; they are used as IHP delivers them. The extraction reads the
  routed DEF, not the GDS.
- The gate-level simulation below has no delays. Timing rests on static analysis alone.
- Wire extraction and timing were done before the metal fill was added. The fill's extra
  capacitance is not in the slacks.
- IR drop is for information only. It assumes the tool's default activity, not a real
  program, and has no limit to pass.
- The overlap check on the pads' real shapes used the layout before metal fill. It does not
  cover Metal1 and below, where DRC checks widths and spacings but not wrong connections.
  It also missed a planted conflict with a MIM capacitor.

Required before manufacturing:

- a clean Magic DRC of the complete chip, SRAM interiors included;
- an LVS down to the transistors, with IHP's KLayout deck;
- IHP's answer about the two recommended pad rules, Pad.d1R and Pad.fR;
- timing with the metal fill included.

### The core alone

The first step of the gate: the core without memories, 0.80 × 0.82 mm, at 50 MHz.
`asic/check_signoff.py --magic-drc-windows` passes with no exceptions (`asic/core_layout`,
commit 82d181b); its output is in [signoff/core](signoff/core/check_signoff.txt).

| Worst slack in ns | Slow, 1.08 V, 125 °C | Typical, 1.20 V, 25 °C | Fast, 1.32 V, −40 °C |
| --- | --- | --- | --- |
| Setup | +2.284 | +5.916 | +6.610 |
| Hold | +0.807 | +0.402 | +0.162 |

- KLayout DRC (main deck without its recommended rules), LVS, antenna, slew, capacitance
  and fanout: 0 violations. LVS compares the wiring between cells: 25,917 instances and
  26,079 nets match.
- Magic DRC in flat windows: 0 errors in 36 of 36 windows, and all 42 planted errors found
  ([record](signoff/core/magic_windows.json)). LibreLane's own Magic step also reported 0.
- This layout has no metal fill, so all of its checks saw it without fill. Fill is added on
  the whole chip only, and density and KLayout's antenna rules are checked there. The second
  KLayout deck was not run on the core.
- The slacks include assumed delays for the memories outside the core
  (`asic/core_layout/core.sdc`).
- An earlier trial had passed before the fanout check existed. Run again, it failed that
  check: ten nets drove 10 or 16 gates, and the cell library allows 8. Other settings for
  the clock tree and the fanout limit fixed it.

Layout file: SHA-256 `3aaf7fff7cd409cdc68b06cc15792e026f3923f94b809d0fbfd131cc557f79ff`

### Post-route sign-off simulation

The final routed netlist of the full chip, with the PDK's models of the cells, pads
and SRAMs. It is zero-delay: it checks logic, not timing.

| Check | Result |
| --- | --- |
| Netlist | SHA-256 `ba37ad105f5dfac55bf963d78a84495c18ca8aa914d489807d4fb5e6a12be952` |
| Reset | Clears 12 of 12 random power-up states |
| Verilator, random power-up state | 73 of 73 runs pass: the chip boots from ROM, loads "hello" programs over UART and runs them, and the ISA tests pass |
| Icarus, every flip-flop unknown at power-up | 3 of 3 pass: `rv32ui-add`, `rv32um-mul`, `rv32ui-fence_i` |

Command: `tests/gate/run.py --signoff --netlist FILE --sha256 SUM`; `rv32ui-fence_i` was
a separate run in Icarus.
