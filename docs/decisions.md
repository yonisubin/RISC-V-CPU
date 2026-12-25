# Design decisions

Why the design is the way it is. The specification says *what*; this says *why*.

| # | Decision | Reason |
| --- | --- | --- |
| 1 | Target a chip layout instead of an FPGA | Project goal: ready for a real IC, with open-source tools only. |
| 2 | IHP SG13G2 process | Of the open PDKs compared, it has the most suitable SRAM: a byte-writable 2048×32 macro (417 × 627 µm). 128 KiB takes 16 of them; GF180's largest macro is 512×8 and would take 256. |
| 3 | 50 MHz, no 100 MHz stretch goal | The SRAM macro alone takes about 9 ns from clock to data at the slow corner. |
| 4 | Boot ROM at `0x0001_0000`, UART bootloader in v1 | SRAM contents are random at power-up, so a chip cannot start from RAM. |
| 5 | Active-low reset, asynchronous assert, synchronous release | SG13G2 flip-flops have an asynchronous active-low reset pin, and the chip resets even before the clock runs. |
| 6 | Instruction RAM reachable from the data port | The bootloader and FENCE.I are useless without stores to it. It has one port, so fetch stalls for that cycle. |
| 7 | Same byte-writable macro for both RAMs | The larger 8192×32 macro saves about 10% area but has no byte enables, so SB and SH to instruction RAM would not work. |
| 8 | Memory exceptions detected by the end of EX | RAM stores launch from EX; anything later could let a store commit after an older instruction has trapped. |
| 9 | M-mode only, no provision for an RTOS or Linux | Goal is learning and bare-metal C. |
| 10 | ACT4 instead of RISCOF | RISCOF is deprecated upstream. |
| 11 | Own random program generator instead of `riscv-dv` | `riscv-dv` needs a UVM-capable simulator. |
| 12 | Formal verification required, not optional | A bug in silicon cannot be patched. |
| 13 | The single-cycle core lives in `tb/ref/`, not `rtl/` | It needs memories with combinational reads, which the SRAM macros do not have. It exists to prove the shared modules and to serve as a simple reference. |
| 14 | Reset every register in the register file | SG13G2 flip-flops all have a reset pin, so it costs little and makes simulation match the chip. |
| 15 | Patch two addresses in Spike | Its boot ROM and UART sit where this design has RAM, and no option moves them. Changing our memory map to suit a simulator would be the wrong way round. |
| 16 | The simulator keeps a shadow memory, changed only by retired stores | Comparing it with the real RAMs exposes stores from flushed or trapping instructions, which the retire trace cannot show. |
| 17 | Peripheral registers accept word accesses only; smaller ones fault | Byte lanes in every register would cost logic that no driver needs. |
| 18 | CSR instructions wait in EX until MEM and WB are empty | They then see an exact `minstret` and need no forwarding of their own. CSR access is rare, so up to two lost cycles do not matter. |
| 19 | An interrupt is attached to the instruction in ID, never behind a CSR write or MRET still in EX | Clearing `mstatus.MIE` must take effect at once, or an interrupt could enter a critical section. |
| 20 | A multiply takes three cycles in EX, split where only two numbers are left to add | With realistic wire loads in the trial layout, a two-cycle version missed 50 MHz by 8.6 ns at the slow corner. Splitting into four smaller products hardly helped, because each still ends in its own carry chain. |
| 21 | Loads, stores and JALR have their own address adder, and the core requests a memory access without waiting to hear whether the address is valid | Both shorten the path to the RAM address and write enable, the tightest one in the trial layout, at no cost in cycles. The memories ignore requests outside their range. |

## Flow notes

- **Pin spacing.** Clock nets are routed with extra spacing. With LibreLane's
  default pin pitch, a signal pin next to the clock pin is a violation the
  router cannot fix, and it iterates without converging. Set
  `IO_PIN_MIN_DISTANCE` for every block hardened with automatic pin placement.
- **KLayout.** The PyPI package is only the library. The PDK's DRC deck needs
  the application, which `tools/setup.sh` installs from klayout.org.
- **Filler rules.** The PDK's `gatpolyfiller` table takes about 30 minutes on
  the full chip, nearly all of it in one rule that compares the filler with
  every shape. `tests/drc/fast_filler.py` is a pre-check that looks only near
  the filler and takes one to two minutes per table. It runs on a copy of the rules
  and is not a sign-off result: the unmodified tables decide.
- **Sign-off.** LibreLane can skip a check with only a warning, so
  `asic/check_signoff.py` treats a missing result as a failure.
- **`timing__setup_r2r__ws` = `inf`** does not mean paths are untimed. It is
  reported when the worst path into every flip-flop starts at an input pin.
- **Wire estimate.** Without `SIGNAL_WIRE_RC_LAYERS` and `CLOCK_WIRE_RC_LAYERS`,
  LibreLane averages all seven metals. The PDK setup gives the two top metals no
  capacitance and Metal1 almost none, so wires look a third too light and timing
  repair stops early. `asic/chip/config.yaml` sets both to Metal2 to Metal5.
- **Corner metrics before sign-off.** The timing check in the middle of place and
  route updates only the typical corner. The slow and fast values in its
  `state_out.json` are left over from an earlier step: on the routed chip it still
  showed -54.97 ns setup at the slow corner, where sign-off gave +1.56 ns. Use only
  the results of `OpenROAD.STAPostPNR`.
