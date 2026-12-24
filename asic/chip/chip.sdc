# 50 MHz. The clock is defined where it enters the core, after its input pad.
# All other pads are asynchronous to it: the RTL synchronises reset, UART and
# GPIO, so the delays below only keep the paths bounded.
create_clock -name clk -period $::env(CLOCK_PERIOD) [get_pins u_pad_clk/p2c]
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) [get_clocks clk]
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) [get_clocks clk]
# The flow asks for an ideal clock until the clock tree is built.
if {![info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] || !$::env(OPENLANE_SDC_IDEAL_CLOCKS)} {
  set_propagated_clock [get_clocks clk]
}

set in_pads  [get_ports {rst_n_pad uart_rx_pad gpio_pad[*]}]
set out_pads [get_ports {uart_tx_pad gpio_pad[*]}]
set_input_delay -min 0 -clock clk $in_pads
set_input_delay -max 4 -clock clk $in_pads
set_output_delay 4 -clock clk $out_pads
set_load 10 $out_pads

# The reset pad is asynchronous and drives only the two flip-flops of the reset
# synchroniser (rst_sync), so recovery and removal from the pad mean nothing.
# The synchronised reset to all other flip-flops stays checked.
set_false_path -from [get_ports rst_n_pad]

# The UART and GPIO inputs are asynchronous too, and reach only the first
# flip-flop of a two-stage synchroniser each. Setup from these pads is checked.
set_false_path -hold -from [get_ports {uart_rx_pad gpio_pad[*]}]

set_max_fanout $::env(MAX_FANOUT_CONSTRAINT) [current_design]
set_timing_derate -early [expr {1 - $::env(TIME_DERATING_CONSTRAINT) / 100.0}]
set_timing_derate -late [expr {1 + $::env(TIME_DERATING_CONSTRAINT) / 100.0}]
