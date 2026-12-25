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

## From source to a checked chip

There is no single command. These are the steps in order; paths are relative to `asic/`,
and each script explains its arguments at its top. "From" and "to" are LibreLane's
`--from` and `--to`, and each run gets the state of the one before with
`--with-initial-state`.

1. **Place and route:** `make chip-route`. It adds a first set of 19 buffers, listed in
   `chip/config.yaml`, and stops after `OpenROAD.DetailedRouting`.
2. **Repair long wires:** two more runs from `Odb.InsertECOBuffers`, the first with
   `chip/config.yaml chip/eco_routed.yaml` (21 buffers), the second, on its result, with
   `chip/config.yaml chip/eco_routed2.yaml` (2 buffers). See
   [Buffers added after routing](#buffers-added-after-routing).
3. **Trim the power straps:** `chip/trim_straps.py`, with the `state_out.json` of
   `Odb.RemoveRoutingObstructions` from the last buffer run. See
   [Trimmed power straps](#trimmed-power-straps).
4. **Finish the layout,** in this order:
   1. From `OpenROAD.CheckAntennas-1` to `KLayout.StreamOut`, with the trimmed state: wire,
      pin and antenna checks, filler cells, wire extraction, timing, IR drop and the GDS.
   2. From that state, `KLayout.SealRing` to `Magic.Filler`: seal ring and metal fill.
   3. `KLayout.Density` and `KLayout.Antenna` on the filled GDS; `KLayout.XOR`,
      `Magic.SpiceExtraction` and `Netgen.LVS` on the state before the fill.
5. **Check the GDS,** in any order or side by side:
   - filled: `chip/klayout_drc.py` and `chip/klayout_maximal.py` (KLayout's two decks),
     `chip/magic_drc_windows.py` (Magic), `chip/fill_on_metal.py`, and `chip/check_fill.py`,
     which also needs the unfilled GDS;
   - with the DEF as well: `chip/check_supplies.py` and `chip/strap_spacing.py`;
   - before the fill: `chip/pad_ring.py`.
6. **Join the results:** `chip/combine_signoff.py` puts them into one folder and refuses any that
   belong to another layout. Add Magic's merged record as `final/magic_windows.json`, and
   run `chip/pad_slew.tcl` on the folder with `openroad -exit`.
7. **Decide:** `check_signoff.py --magic-drc-windows FOLDER`.

### Rebuilding version 1

The layout of version 1 came from several restarted runs, and these steps do not give exactly
the same chip. Steps 1 and 2 were repeated from a clean copy of commit 41abca1, on four cores
with at most 2 GB of memory: 19 minutes for step 1, then 14 and 4 minutes for the two
runs of step 2, the last one up to `OpenROAD.STAPostPNR`. Steps 3 to 7 were not repeated.

| | Version 1 | Rebuilt |
| --- | --- | --- |
| Standard cells | 38,617 | 38,608 |
| Worst setup slack, slow / typical / fast | 1.559 / 8.187 / 11.762 ns | 1.520 / 8.156 / 11.757 ns |
| Worst hold slack, slow / typical / fast | 0.739 / 0.378 / 0.174 ns | 0.755 / 0.386 / 0.180 ns |
| Routing, antenna and capacitance violations | 0 | 0 |
| Slew violations besides the two GPIO pads | 0 | 1 pin, at all three corners |

The pin is `A_ADDR[7]` of `u_soc.u_mem.u_imem.gen_bank[7].u_ram`, with 0.613 ns against a limit of
0.595 ns at the slow corner. `check_signoff.py` accepts no such violation, so a rebuilt chip needs
another buffer there and all checks of its own. One difference is known: for version 1, both runs of
step 2 started one step later, from the state of `OpenROAD.RepairAntennasPostDRT`. Whether that
is the cause was not examined.

### After a change to the design

All three buffer lists fit only the netlist of version 1. After a change, empty the list in `chip/config.yaml` and leave out step 2 at first. The timing report then
shows which wires need buffers, and the accepted exceptions have to be judged again.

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

## Slew exception on two GPIO pads

The slew check is not clean. `gen_gpio[2]` and `[4]` exceed the 3.50 ns limit on
`pad` at the slow corner, by 0.008 ns on the routed chip. `check_signoff.py`
accepts exactly these two pins, at that corner, up to 3.60 ns. It fails on any
other pin and on any larger value.

The violating value is the library's figure for switching the output off, when
the pad stops driving the wire. It is not an edge that the pad drives. Measured
before routing:

- Lowering the assumed load from 10 pF to 5 pF does not change it.
- Without the arcs from the output enable, the slowest pad edge is 2.58 ns.
- It meets the limit only if the edge on the output enable is faster than about
  0.11 ns.

The other fourteen GPIO pads meet the limit, most of them through a buffer next
to the enable pin. SRAMs lie beside these two, so the nearest place for a buffer
is more than 300 um away. A buffer of twice the size there still gave 3.52 ns.

The driven edges stay checked. The timing report shows only the slowest edge of
each pin, so `chip/pad_slew.tcl` measures them separately after routing, and
`check_signoff.py` fails without its result.

## Fanout

The fanout check is not clean: 31 nets of the routed chip have more than 8 loads,
the worst 36. The 8 is the default in IHP's cell library, which counts pins and
gives no limit for single cells. None of these nets drives more than 8 gates. The
other loads are the diodes that protect the gates from antenna damage. What a
driver can handle is checked with the extracted wires, as slew and capacitance.
`check_signoff.py` counts the gates on each listed net in the netlist and fails
above 8.

## IR drop

This is for information only: the flow sets no limit. At the typical corner the
worst drop is 0.29 mV on VDD and 0.17 mV on VSS. The figure is optimistic. It
assumes the tool's default switching activity, which gives 2.4 mW for the whole
chip, and not the activity of a real program. The drop grows in proportion to the
power, so 100 times the power would give about 29 mV, or 2.4% of 1.2 V.

## Buffers added after routing

The wires extracted from the routed chip were longer than the estimate before
routing. Weak drivers on wires of up to 1.8 mm broke slew and capacitance limits
inside the core. `chip/eco_routed.yaml` and `chip/eco_routed2.yaml` add buffers
to the routed chip, and only the nets around them are routed again. The second
file is needed because rerouting for the first moved two other nets over a limit.

## The one open pin

The UART transmit pad is a bidirectional pad used only as an output, because the
output-only pad caused antenna errors. Its input side, `u_pad_uart_tx/p2c`, is
left open on purpose. `check_signoff.py` requires that the report of disconnected
pins lists exactly this pin.

## Magic DRC and the SRAMs

Magic's DRC of the whole chip takes very long, probably because the power straps
cross all 16 SRAMs and it works through their contents again. `check_signoff.py`
asks for this full run by default, and once it has finished, its result decides.

`chip/magic_drc_reduced.yaml` gives Magic only the outline of the SRAM. With
`--reduced-magic-drc`, `check_signoff.py` accepts that run while the full one has
not finished, and says so in its result. The reduced run does not check:

- the inside of the SRAMs;
- the spacing between the chip's wires and the real shapes in the SRAMs. It only
  checks the spacing to the outline.

KLayout's DRC checks both, with the rules of `ihp-sg13g2.drc` (see below). Neither this
run nor LibreLane's full one proves that there are no errors; see the next section.

LibreLane exits with 0 and may count 0 violations even when Magic is killed
halfway. `magic_done.py` therefore accepts a Magic DRC or extraction only if Magic
wrote its last message, and if its log, its report and the metric give the same
number. All scripts here that use such a result apply it.

### Magic DRC in flat windows

LibreLane's Magic step does not prove that there are no errors. On a layout with cells,
Magic skips errors inside a cell depending on where the cell lies: IHP's output pad alone
gives 116 at the origin and 0 at its place in the chip. Flattened, it gives 0 at both, so
those 116 come only from how its shapes are divided between cells.

`chip/magic_drc_windows.py` therefore cuts the final layout, with fill and seal ring, into
overlapping windows, flattens each one and runs Magic's `drc(full)` on it. The windows can
run on several machines. `--plant` puts errors of several rules into cells in cells, turned
and mirrored, and Magic must report all of them. Give `merge --json` the folder with all
windows and planted tests, and store the record as `RUN/final/magic_windows.json`.

With `--magic-drc-windows`, `check_signoff.py` asks for that record. It must belong to the
final GDS and to this script, with no window missing, no planted error missed and no error
found. In the SRAMs, Magic sees only the Metal1 to Metal4 shapes that come within 15 um of
the edge. It does not check anything else in them, or the distance to it: vias, wells and
all layers below Metal1 included. KLayout's decks run on the complete layout.

Magic does not report a wire that lies wholly on fill of the same layer, and KLayout's
spacing rule for fill does not either. `chip/fill_on_metal.py` checks that separately.

Before a tape-out, Magic's DRC in flat windows must also cover the SRAM interiors, without
errors. The record of the final chip is in [docs/signoff/chip](../docs/signoff/chip/magic_windows.json).

## KLayout's rule decks

IHP has several DRC decks for KLayout. `chip/klayout_drc.py` runs all tables of
`ihp-sg13g2.drc`, the deck LibreLane uses, without the recommended rules. LibreLane
runs `density.drc` and `antenna.drc` as steps of their own.

`sg13g2_maximal.drc` is a separate deck. 270 of its 272 rules are in none of the
others, among them minimum metal areas, contact enclosures and rules for wells,
latch-up and the seal ring. LibreLane does not run it; IHP's own `run_drc.py` does.
It is too large for one run on this chip and runs in parts with
`chip/klayout_maximal.py`. Its merge step proves that every part is an unchanged
piece of the deck and that all 272 rules have a result. `check_signoff.py` needs
that record. It counts the deck's seven recommended pad rules apart. Violations of
either kind fail unless it lists them by rule, place and number.

## Recommended rules

IHP marks some rules with an R: they are recommended, not required.
`chip/klayout_drc.py` runs KLayout with `no_recommended`, so it does not check
them. `sg13g2_maximal.drc` has seven for the pads, and Magic's `drc(full)` has
TM2.bR, Pad.aR, Pad.bR and Pad.kR.

### Accepted: Pad.d1R

This rule recommends 11.2 um between the opening of a pad and active area. The chip
has less in 72 places: each of the 36 openings to the IO cell and to the filler cell
`sg13g2_Filler200` next to it. It is 8.1 um in 36 of them and 10.9 um, on the
diagonal, in the other 36. The bondpad comes from IHP's LibreLane template and stands
directly against IHP's IO ring. No cell breaks the rule by itself. `check_signoff.py`
accepts exactly these 72, each between a `bondpad_70x70_novias` and one of these
cells. Ask IHP about this distance before a tape-out.

## Trimmed power straps

TM2.bR asks for 5 um between TopMetal2 lines if one is wider than 5 um and they run
side by side for more than 50 um. The VDD and VSS straps come out of the power grid
step 6 um wide and 2 um apart. `chip/trim_straps.py` makes them 5 um wide with a gap
of 4 um, in the routed database and without new placement or routing.

It is a fixed step. LibreLane has no place for it, so the flow is run in two pieces:

1. up to and including `Odb.RemoveRoutingObstructions`;
2. `trim_straps.py STATE OUT_DIR`, with the `state_out.json` of the last step of the
   first piece that changed the database;
3. from `OpenROAD.CheckAntennas-1` on, with `OUT_DIR/state.json` as initial state.

`chip/strap_spacing.py` checks the rule on the finished GDS, because KLayout's
version of it does not report such straps. `check_signoff.py` fails without its
record, or if it lists any place. So a chip that skipped the trim does not pass.

## Narrow fill squares

IHP's Magic rules for the fill mean to drop squares that something has cut, but
keep those that lost up to 10 nm. On this chip that left five TopMetal2 squares of
4.995 um, below the minimum of 5 um. `chip/fill_parallel.py` drops such shapes on
all layers, and `chip/check_fill.py` fails if one is left.

## What LVS compares

LVS compares the wiring between cells, for the chip, the core alone and the counter.
Magic extracts the routed DEF, not the GDS, with every cell as an outline from its
LEF file. Netgen then matches the instances and nets with the netlist. The insides of
IHP's standard cells, SRAMs and pads are not compared; they are used as IHP delivers
them. That is how LibreLane sets it up for this PDK.

A full LVS down to the transistors should be done before a tape-out. IHP has a deck
for it, `libs.tech/klayout/tech/lvs`. It has not been run here.

## Timing without the metal fill

The wires are extracted, and timing is checked, before the metal fill is added. The
fill adds some capacitance to the wires near it, which is not in the slacks. Extract
the filled layout before a tape-out.

## Checks on the pads' real layout

Because LVS sees the pads only as outlines, two things need checks of their own.

Magic reports thousands of illegal overlaps between these outlines and the metal
above them: the pin shapes on the bondpads, and the power vias that land on the
pads. The sign-off report shows this count but does not judge it. Instead the
extraction runs once more on the GDS (`Magic.SpiceExtraction` with
`MAGIC_EXT_USE_GDS`), where the pads have their real shapes, and there the count
must be zero.

On the whole chip that takes very long. `chip/pad_ring.py` may stand in until it
has finished. It cuts the pad ring out of the GDS, with everything that touches
it, for the same extraction, and requires that:

- every overlap on the outlines lies in the pad ring, on a layer that the cut-out
  covers;
- the cut-out has no overlap;
- two planted conflicts, in Metal3 and TopMetal1, are reported.

The cut-out covers Metal2 to TopMetal2. Metal1 and the layers below it are not
covered, and a planted conflict with a MIM capacitor was not reported. There,
KLayout's DRC checks widths and spacings but not wrong connections. If the
extraction of the whole chip finishes, its count decides.

LVS also cannot tell which supply rail inside a pad a power via lands on.
`chip/check_supplies.py` follows the real metal instead. Every bondpad of a
supply must be on one net, and no two supplies or signal pads may be connected.

`check_signoff.py` fails if one of these results is missing or belongs to
another GDS.

## Third-party files

`chip/bondpad/` is copied from IHP's
[ihp-sg13g2-librelane-template](https://github.com/IHP-GmbH/ihp-sg13g2-librelane-template)
(Apache License 2.0), because the PDK does not include a bondpad yet. The chip
configuration follows that template.
