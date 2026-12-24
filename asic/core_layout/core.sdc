# 50 MHz. The memories sit right outside the core, so most of the cycle on
# their pins belongs to them: read data arrives after the SRAM's 9 ns access
# time, bank mux and clock insertion delay, and an address needs time to reach
# all banks before the next edge.
create_clock -name clk_i -period $::env(CLOCK_PERIOD) [get_ports clk_i]
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks clk_i]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks clk_i]
# The flow asks for an ideal clock until the clock tree is built.
if {![info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] || !$::env(OPENLANE_SDC_IDEAL_CLOCKS)} {
  set_propagated_clock [get_clocks clk_i]
}

set data_in [all_inputs -no_clocks]
set_input_delay -max 4 -clock clk_i $data_in
set_input_delay -min 2 -clock clk_i $data_in
set_input_delay -max 12 -clock clk_i [get_ports *rdata_i*]
# Address decode replies in the same cycle, after the core's address is out.
set replies [get_ports -quiet {dmem_err_i dmem_mmio_i imem_gnt_i}]
if {[llength $replies] > 0} {
  set_input_delay -max 12 -clock clk_i $replies
}
set_output_delay -max 5 -clock clk_i [all_outputs]
set_output_delay -min 0 -clock clk_i [all_outputs]

set_driving_cell -lib_cell sg13g2_buf_4 -pin X [all_inputs]
set_load [expr {$::env(OUTPUT_CAP_LOAD) / 1000.0}] [all_outputs]
set_max_fanout $::env(MAX_FANOUT_CONSTRAINT) [current_design]
set_timing_derate -early [expr {1 - $::env(TIME_DERATING_CONSTRAINT) / 100.0}]
set_timing_derate -late [expr {1 + $::env(TIME_DERATING_CONSTRAINT) / 100.0}]
