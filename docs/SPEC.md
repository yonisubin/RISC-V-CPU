# RISC-V CPU Specification

Dec 1, 2026 · @Yoni

## Overview

The core is a 32-bit, in-order, single-issue RV32IM processor with a classic 5-stage pipeline, running bare-metal C. It is taken through a fully open-source flow to a tapeout-ready chip layout (GDSII) in the IHP SG13G2 130 nm process. It runs in Machine mode only and is sized for a first build. Each later extension (compressed instructions, caches, User mode) is an optional step that can be added without redesigning the pipeline.

| Parameter | Value |
| --- | --- |
| ISA | RV32IM + Zicsr + Zifencei |
| Privilege | Machine mode only (M) |
| Pipeline | 5 stages: IF, ID, EX, MEM, WB; in-order, single issue |
| Word / address width | 32 bits / 32 bits, little-endian |
| Target process | IHP SG13G2, 130 nm, open PDK |
| Target clock | 50 MHz at the slow corner (1.08 V, 125 °C) |
| Target CPI | \~1.2 on integer code with forwarding and static branch prediction |
| Memory | Harvard: separate on-chip instruction and data SRAM, 64 KiB each (parameter), plus a boot ROM |
| HDL | SystemVerilog (synthesizable subset) |
| Compliance | Passes the official RISC-V architecture tests for RV32IM |

The reasons behind these choices are recorded in [decisions.md](decisions.md).

## Instruction set

The core implements 57 instructions: 37 user-level RV32I instructions, 6 system instructions (FENCE, FENCE.I, ECALL, EBREAK, MRET, WFI), the 6 Zicsr instructions and the 8 M-extension instructions. It reports `misa` = RV32IM.

| Group | Instructions | Notes |
| --- | --- | --- |
| Integer ALU (R/I) | ADD, SUB, SLL, SLT, SLTU, XOR, SRL, SRA, OR, AND + immediate forms | 1-cycle EX |
| Upper immediate | LUI, AUIPC | 1-cycle EX |
| Branches | BEQ, BNE, BLT, BGE, BLTU, BGEU | Resolved in EX |
| Jumps | JAL, JALR | JAL target computed in ID |
| Loads | LB, LH, LW, LBU, LHU | 1-cycle synchronous SRAM |
| Stores | SB, SH, SW | Byte-enable write |
| Multiply (M) | MUL, MULH, MULHSU, MULHU | 3 cycles, built from logic cells |
| Divide (M) | DIV, DIVU, REM, REMU | Iterative, 33 cycles, stalls the pipeline |
| CSR (Zicsr) | CSRRW, CSRRS, CSRRC + immediate forms | Executed in EX, serializing |
| System | ECALL, EBREAK, MRET, WFI, FENCE, FENCE.I | FENCE = no-op; FENCE.I flushes the fetch path |

Instruction formats are the standard six: R, I, S, B, U and J. Opcode bits \[1:0\] are always 11; any other value raises an illegal-instruction exception until the C extension is added.

Divide by zero returns all ones for DIV/DIVU and the dividend for REM/REMU, and signed overflow (−2^31 ÷ −1) returns −2^31 with remainder 0, as the spec requires. Neither raises a trap.

## Microarchitecture

Each stage takes one cycle, and pipeline registers (IF/ID, ID/EX, EX/MEM, MEM/WB) sit between stages. EX resolves branches and JALR. ID computes JAL and predicted-taken branch targets.

*Diagram: Five in-order stages, with forwarding into EX and redirects from EX (pipeline · 5 stages, forwarding, redirect, hazard unit)*

+ operand forwarding from EX/MEM and MEM/WB
+ IF · Fetch · PC, I-RAM read static predict
+ ID · Decode
  + regfile read
  + imm gen, JAL
+ EX · Execute (highlighted)
  + ALU, branches
  + MUL/DIV, CSR
+ MEM · Memory · D-RAM / MMIO load align
+ WB · Writeback
  + regfile write
  + retire, traps
+ Hazard unit · load-use and DIV stalls
+ IF · Fetch → ID · Decode
+ ID · Decode → EX · Execute
+ EX · Execute → MEM · Memory
+ MEM · Memory → WB · Writeback
+ EX · Execute → IF · Fetch: branch / jump redirect, flush IF and ID (highlighted)
+ MEM · Memory → EX · Execute
+ WB · Writeback → EX · Execute
+ Hazard unit → ID · Decode: stall
+ Hazard unit → IF · Fetch

Forwarding feeds EX from EX/MEM and MEM/WB. The hazard unit stalls IF and ID for load-use, multiplies and the iterative divider.

| Hazard | Handling | Penalty |
| --- | --- | --- |
| ALU → ALU dependency | Forward from EX/MEM or MEM/WB | 0 cycles |
| Load → use | Stall 1 cycle, then forward from MEM/WB | 1 cycle |
| Register write and read in the same cycle | Internal bypass in the register file | 0 cycles |
| Branch mispredicted | Static: backward taken, forward not-taken; flush IF and ID | 2 cycles |
| Branch correctly predicted taken | Target computed in ID | 1 cycle |
| Data access to instruction RAM | Data port wins; fetch stalls | 1 cycle |
| JAL | Target computed in ID | 1 cycle |
| JALR | Target computed in EX | 2 cycles |
| MUL | First cycle stores the forwarded operands, second adds up the partial products, third propagates the carries | 2 cycles |
| DIV / REM | Stall until the iterative divider finishes | 32 cycles |
| CSR instruction | Waits in EX until MEM and WB are empty | Up to 2 cycles |
| MRET, FENCE.I | Flush IF and ID, redirect from EX | 2 cycles |
| Trap | Flush everything younger, redirect from WB | 4 cycles |

**SRAM timing.** The SRAMs are synchronous: an address given at one clock edge returns data in the following cycle. Fetch therefore addresses the RAM with the *next* PC, and loads and stores launch their address from EX so that data arrives in MEM. Loads, stores and JALR compute rs1 + immediate in an adder of their own, because the path to the RAM address is the tightest one in the chip.

**Memory requests.** The core requests every aligned load and store as soon as it has the address. The memory decodes the address and answers in the same cycle whether it is unmapped or belongs to a peripheral. In both cases the request must change nothing and must not take the instruction RAM's port. A store to the boot ROM counts as unmapped.

**Precise stores.** Because a RAM store launches from EX, it must not commit when an older instruction is about to trap. All memory exceptions are detected by the end of EX, an interrupt is attached to an instruction in ID, and a store is blocked while any older instruction in MEM or WB carries a trap. Peripheral (MMIO) accesses are performed in MEM under the same rule.

PC reset vector: `0x0001_0000` (boot ROM); it is a parameter so simulation can start directly in RAM. Trap entry writes `mepc`, `mcause` and `mtval` in WB so that exceptions are precise. An instruction that faults never updates architectural state.

## Registers, CSRs and privilege

The core has 32 general-purpose 32-bit registers, with x0 hardwired to zero. The register file has 2 read ports and 1 write port and is built from flip-flops. Only Machine mode is implemented, so every CSR access runs at M-level and no PMP is required.

| CSR | Address | Purpose | Implementation |
| --- | --- | --- | --- |
| `mstatus` | 0x300 | MIE / MPIE interrupt enable bits | MIE, MPIE, MPP (fixed to 11) |
| `misa` | 0x301 | ISA report | Reads RV32IM; writes are ignored |
| `mie` | 0x304 | Per-source interrupt enables | MSIE, MTIE, MEIE |
| `mtvec` | 0x305 | Trap vector base + mode | Direct and vectored modes |
| `mscratch` | 0x340 | Scratch for trap handlers | Full 32-bit R/W |
| `mepc` | 0x341 | PC of trapping instruction | Bit 0 forced to 0 (bits \[1:0\] without C) |
| `mcause` | 0x342 | Trap cause code | Interrupt bit + 31-bit code |
| `mtval` | 0x343 | Trap value | Address for misaligned accesses, access faults and jumps; instruction bits for illegal; PC for EBREAK; otherwise 0 |
| `mip` | 0x344 | Pending interrupts | MSIP, MTIP, MEIP (driven by SoC; writes are ignored) |
| `mcycle` / `mcycleh` | 0xB00 / 0xB80 | 64-bit cycle counter | Always counting |
| `minstret` / `minstreth` | 0xB02 / 0xB82 | 64-bit retired-instruction counter | Counts every instruction that completes |
| `cycle`, `time`, `instret` (+h) | 0xC00–0xC82 | Read-only shadows | `time` reads the CLINT `mtime` |
| `mvendorid`, `marchid`, `mimpid`, `mhartid`, `mconfigptr` | 0xF11–0xF15 | Identification | Read as 0 |
| `mstatush` | 0x310 | Upper half of `mstatus` | Reads as 0; writes are ignored |
| `mcountinhibit` | 0x320 | Counter inhibit | Reads as 0; writes are ignored |
| `mhpmcounter3–31` (+h) | 0xB03–0xB1F, 0xB83–0xB9F | Performance counters | Read as 0; writes are ignored |
| `mhpmevent3–31` | 0x323–0x33F | Event selectors | Read as 0; writes are ignored |

Access to an unimplemented CSR, or a write to a read-only CSR, raises an illegal-instruction exception.

## Memory system

Version 1 uses separate instruction and data ports to single-cycle on-chip SRAM macros, with no caches. The data port also reaches memory-mapped peripherals through a simple bus. Moving to external memory later means placing caches behind the same two ports.

| Region | Base | Size | Access |
| --- | --- | --- | --- |
| Instruction RAM | `0x0000_0000` | 64 KiB | Execute, read, write |
| Boot ROM (reset vector) | `0x0001_0000` | 4 KiB | Execute, read |
| Data RAM | `0x1000_0000` | 64 KiB | Read / write |
| CLINT (`mtime`, `mtimecmp`, `msip`) | `0x0200_0000` | 64 KiB | Read / write, word only |
| UART | `0x2000_0000` | 4 KiB | Read / write, word only |
| GPIO (LEDs, switches) | `0x2000_1000` | 4 KiB | Read / write, word only |
| Unmapped | everything else | — | Access fault |

- **Instruction RAM from the data port:** loads and stores may target the instruction RAM, which the bootloader, constants in the text section and self-modifying code all need. The RAM has one port, so fetch stalls for that cycle.
- **SRAM macros:** both memories use the byte-writable 2048×32 macro `RM_IHPSG13_1P_2048x32_c2_bm_bist`, eight per 64 KiB. SRAM contents are random at power-up.
- **Bus:** a simple valid/ready interface inside the core. A Wishbone B4 (or AXI4-Lite) bridge connects external IP. A peripheral may hold `ready` low to add wait states, which stalls MEM.
- **Alignment:** misaligned loads and stores raise address-misaligned exceptions (cause 4 / 6) rather than being split in hardware. Misaligned jump targets raise cause 0.
- **Byte lanes:** SB/SH/SW drive a 4-bit byte enable. LB/LH sign-extend and LBU/LHU zero-extend in MEM.
- **Ordering:** the core is in order with one outstanding access, so FENCE is a no-op. FENCE.I flushes and refetches everything younger than itself and is enough for self-modifying code while there is no I-cache.
- **Later (v2):** 4 KiB direct-mapped I-cache and D-cache, write-through with a 1-entry write buffer, in front of SDRAM or DDR.

## Exceptions and interrupts

All traps are precise and are taken in WB, in program order. Interrupts are sampled between instructions and outrank pending exceptions on younger instructions.

| `mcause` | Type | Source |
| --- | --- | --- |
| 0 | Exception | Instruction address misaligned (branch/jump target not 4-byte aligned) |
| 1 | Exception | Instruction access fault (fetch from unmapped region) |
| 2 | Exception | Illegal instruction (bad opcode, unimplemented CSR, write to read-only CSR) |
| 3 | Exception | Breakpoint (EBREAK) |
| 4 / 6 | Exception | Load / store address misaligned |
| 5 / 7 | Exception | Load / store access fault |
| 11 | Exception | Environment call from M-mode (ECALL) |
| 0x8000\_0003 | Interrupt | Machine software interrupt (CLINT `msip`) |
| 0x8000\_0007 | Interrupt | Machine timer interrupt (`mtime` ≥ `mtimecmp`) |
| 0x8000\_000B | Interrupt | Machine external interrupt (one OR-ed line from peripherals) |

When interrupts arrive together, they are taken in the order external, software, timer, as the privileged spec requires.

**Trap entry**

1. Flush every instruction younger than the trapping one.
2. Write `mepc` (faulting PC, or the next PC for an interrupt), `mcause` and `mtval`.
3. Copy `mstatus.MIE` into `MPIE`, then clear `MIE`.
4. Jump to `mtvec`: BASE in direct mode, or BASE + 4 × cause for interrupts in vectored mode.

**MRET** restores `MIE` from `MPIE`, sets `MPIE` to 1 and jumps to `mepc`. **WFI** waits in EX until an enabled interrupt is pending, even if `MIE` is off.

## SoC peripherals and debug

Version 1 keeps the SoC to the smallest set that can boot a program, print over a serial link and take timer interrupts.

| Block | Spec |
| --- | --- |
| CLINT | 64-bit `mtime` at a 1 MHz tick divided from the clock, 64-bit `mtimecmp`, `msip` bit. Drives MTIP and MSIP. |
| UART | 8N1, 115200 baud default, divisor register, TX/RX data + status, 16-byte RX FIFO, RX interrupt into MEIP |
| GPIO | 32-bit output, input and output-enable registers; inputs synchronised; bits 0–15 are bonded out as bidirectional pads, the rest read as 0 |
| Pads | 20 signal pads: clock, reset, UART RX, UART TX and 16 GPIO. Outputs use 30 mA drivers. UART TX uses a bidirectional pad that is always an output, which keeps the pad ring within the antenna limits. |
| Boot | A small boot ROM built from logic cells. It receives a program over UART into instruction RAM and jumps to `0x0000_0000`. |
| Reset | Active-low pad; asserts asynchronously, releases through a 2-flop synchroniser. No RTL `initial` blocks. |
| Debug (v1) | Simulation only, not brought to pads: signature/tohost port and a retire trace port (PC, instruction, rd, value) for comparison against the reference model |
| Debug (v2) | RISC-V Debug Spec module over JTAG so OpenOCD + GDB can halt, step and set breakpoints |

## Verification plan

The core is done when it passes the RISC-V architectural certification tests for its configuration, matches a reference model instruction-for-instruction on random programs, and the chip layout passes sign-off. Each layer below catches bugs the one before it misses.

| Layer | Tool | What it proves | Exit criterion |
| --- | --- | --- | --- |
| Unit tests | Verilator + cocotb (Python) | ALU, decoder, regfile, multiplier, divider, CSR file each correct in isolation | All directed + edge cases (overflow, divide-by-zero, x0 writes) pass |
| ISA tests | `riscv-tests` (rv32ui, rv32um, rv32mi) | Each instruction and trap behaves per spec | 100% pass; any test that does not apply is listed with a reason |
| Compliance | RISC-V ACT4 (`riscv-arch-test`) | Results match the Sail reference model | 100% pass for RV32IM + Zicsr + Zifencei |
| Lockstep compare | Spike as golden model, retire-trace diff | Pipeline hazards, forwarding, flush logic | Zero mismatches over 10^7 instructions |
| Random programs | Custom Python generator | Corner-case hazard sequences | Zero mismatches; functional coverage of all hazard rows |
| Formal | `riscv-formal` + SymbiYosys | Instruction semantics hold for every input | All checks pass to depth 20 |
| Fault injection | Known bugs added on purpose | The test suite can actually catch bugs | Every injected bug is detected |
| Software | CoreMark, Dhrystone, hello-world over UART | Real code runs on the simulated chip | Valid runs; CoreMark/MHz recorded |
| Gate level | Netlist simulation with random power-up state | Reset, boot and synthesis are sound | Boot, hello-world and an ISA subset pass |
| Physical sign-off | OpenROAD/OpenSTA, Magic, KLayout, Netgen | The layout is manufacturable | Timing met at all corners; DRC, LVS, antenna and density clean |

Every push runs lint, unit and ISA tests in CI, plus synthesis from M2 on. Compliance, formal and long random runs go nightly.

## Toolchain and target platform

The whole flow uses open-source tools. `tools/setup.sh` installs them at pinned versions.

| Purpose | Tool |
| --- | --- |
| HDL | SystemVerilog (synthesizable subset), lint with Verilator |
| Simulation | Verilator with a C++ harness; Icarus Verilog for gate-level runs; waves in GTKWave or Surfer |
| Testbench | cocotb (Python) |
| Compiler | `riscv64-unknown-elf-gcc` with `-march=rv32im_zicsr_zifencei -mabi=ilp32`, picolibc |
| Reference model | Spike, Sail RISC-V |
| Layout flow | LibreLane (Yosys, OpenROAD, OpenSTA, Magic, KLayout, Netgen) |
| Process kit | IHP Open PDK, SG13G2: standard cells, SRAM macros, IO pads |
| CI | GitHub Actions |

**Repository layout:** `rtl/` (core + SoC), `tb/` (unit tests and simulator harness), `tests/` (ISA, compliance, random, formal), `sw/` (linker scripts, crt0, bootloader, demos), `asic/` (layout configuration), `tools/` (setup), `docs/` (this spec, decisions, results).

## Milestones

Each step ends at a test gate, so a bug can't hide behind later complexity. Results are recorded in [results.md](results.md).

- [x] **M0 — Tools and flow.** Gate: lint and tests pass locally and in CI; a counter goes through the full flow to a clean GDSII.
- [x] **M1 — Single-cycle RV32I in simulation.** Gate: unit tests and all applicable `rv32ui` tests pass in Verilator (`ma_data` expects misaligned accesses to work, so it does not apply).
- [x] **M2 — 5-stage pipeline.** Gate: all applicable `rv32ui` tests still pass; lockstep diff against Spike is clean on 10^6 instructions.
- [x] **M3 — Hazards and forwarding hardened.** Gate: random programs are clean over 10^7 instructions; formal checks pass; CPI measured.
- [x] **M4 — Zicsr, traps and interrupts.** Gate: applicable `rv32mi` tests pass; interrupt tests work.
- [x] **M5 — M extension.** Gate: `rv32um` passes; ACT4 is 100% for RV32IM + Zicsr + Zifencei.
- [x] **M6 — SoC.** Gate: the simulated chip boots from ROM, loads a program over UART and prints "hello world".
- [x] **M7 — Benchmarks.** Gate: CoreMark and Dhrystone run in simulation; scores recorded.
- [x] **M8 — Chip layout.** Gate: core, then full chip with SRAMs and pads, pass physical sign-off at 50 MHz; gate-level simulation boots. Magic DRC of the full chip left out the SRAM interiors; a complete one is required before manufacturing, see [results](results.md#m8-chip-layout).
- [ ] **M9 — v2 options.** Pick from: scan chain, JTAG debug, I/D caches, C extension, branch predictor (BHT/BTB).
