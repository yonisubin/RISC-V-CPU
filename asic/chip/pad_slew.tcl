# Checks the driven edges of the GPIO pads that check_signoff.py excepts.
#
# Reports show only the slowest edge of a pin, which on these pads is the one
# for switching the output off. With the arcs from the enable input disabled,
# the edges that the pad drives remain, and they must meet the normal limit.
#
#   RUN_DIR=<run directory> PDK_DIR=<.../ihp-sg13g2> openroad -exit pad_slew.tcl
#
# Writes <run directory>/final/pad_slew.json.
set run $::env(RUN_DIR)
set lib $::env(PDK_DIR)/libs.ref
foreach {dir name} {
  sg13g2_stdcell sg13g2_stdcell_slow_1p08V_125C
  sg13g2_sram    RM_IHPSG13_1P_2048x32_c2_bm_bist_slow_1p08V_125C
  sg13g2_io      sg13g2_io_slow_1p08V_3p0V_125C
} {
  read_liberty $lib/$dir/lib/$name.lib
}
read_db [glob $run/final/odb/*.odb]
read_sdc [glob $run/final/sdc/*.sdc]
read_spef [glob $run/final/spef/nom*/*.spef]

set pads [get_cells gen_gpio*u_pad]
if {[llength $pads] != 16} { puts "FAIL: expected 16 GPIO pads, found [llength $pads]"; exit 1 }
set_disable_timing -from c2p_en -to pad $pads
set out {}
foreach pad $pads {
  set name [get_full_name $pad]
  set slew [get_property [get_pins $name/pad] slew_max]
  lappend out "  \"[string map {\\ {}} $name]/pad\": $slew"
}
set f [open $run/final/pad_slew.json w]
puts $f "{\n[join $out ",\n"]\n}"
close $f
