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
