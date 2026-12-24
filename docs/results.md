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

This used one parasitic extraction corner (nominal), the PDK's default.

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
