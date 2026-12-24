# Layout

| Directory | Contents |
| --- | --- |
| `smoke/` | Counter that proves the flow |
| `core_layout/` | Core alone, without memories (`config.yaml`) |
| `chip/` | Full chip: SoC, 16 SRAM macros, pad ring, seal ring, fill (`config.yaml`) |
| `placeholder/` | Stand-in logic for the `placeholder.yaml` trial runs; not a processor |
| `tests/` | Proves `rtl/tech/sram_wrap.sv` equal to the behavioural model |

`check_signoff.py RUN_DIR` decides whether a run passes. A `placeholder.yaml`
run is a trial and never counts as sign-off.

## SRAM and standard-cell corners

| Corner | Standard cells | IO pads | SRAM |
| --- | --- | --- | --- |
| Slow | 1.08 V, 125 °C | 1.08 V, 125 °C | 1.08 V, 125 °C |
| Typical | 1.20 V, 25 °C | 1.20 V, 25 °C | 1.20 V, 25 °C |
| Fast | 1.32 V, −40 °C | 1.32 V, −40 °C | 1.32 V, **−55 °C** |

The PDK has no SRAM library at −40 °C, so the fast corner
(`nom_fast_1p32V_m40C`) uses the −55 °C one. This corner decides hold timing:

- **From the SRAM to flip-flops** this is expected to be on the safe side: data
  should leave a colder SRAM earlier, which makes hold harder to meet.
- **From flip-flops to the SRAM** it may be slightly optimistic. The SRAM's hold
  requirement shrinks towards the fast corner (address pins, worst table entry:
  1.38 ns slow, 0.93 ns typical, 0.64 ns fast), so at −40 °C it could be a little
  larger than the value checked. The libraries do not say by how much. Look at
  the hold slack of these paths before tapeout, not only at its sign.

Setup is decided by the slow corner, where all libraries agree.

## Timing exceptions

`chip/chip.sdc` contains two. Read the sign-off results with them in mind.

| Path | Not checked | Reason |
| --- | --- | --- |
| `rst_n_pad` to the reset synchroniser (`rst_sync`, two flip-flops) | Everything, in effect recovery and removal | The pad is asynchronous, and the synchroniser exists to absorb that. The pad reaches no other flip-flop. |
| `uart_rx_pad` and `gpio_pad[*]` to the first flip-flop of their two-stage synchronisers (17 flip-flops) | Hold only | The pads are asynchronous. They reach no other flip-flop. |

The synchronised reset to all other flip-flops is checked at every corner. Both
statements about what the pads reach must be checked again after an RTL change.

## Third-party files

`chip/bondpad/` is copied from IHP's
[ihp-sg13g2-librelane-template](https://github.com/IHP-GmbH/ihp-sg13g2-librelane-template)
(Apache License 2.0), because the PDK does not include a bondpad yet. The chip
configuration follows that template.
