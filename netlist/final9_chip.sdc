###############################################################################
# Created by write_sdc
###############################################################################
current_design chip
###############################################################################
# Timing Constraints
###############################################################################
create_clock -name clk -period 20.0000 [get_pins {u_pad_clk/p2c}]
set_clock_transition 0.1500 [get_clocks {clk}]
set_clock_uncertainty 0.2500 clk
set_propagated_clock [get_clocks {clk}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[0]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[0]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[10]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[10]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[11]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[11]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[12]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[12]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[13]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[13]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[14]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[14]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[15]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[15]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[1]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[1]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[2]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[2]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[3]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[3]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[4]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[4]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[5]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[5]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[6]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[6]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[7]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[7]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[8]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[8]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {gpio_pad[9]}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {gpio_pad[9]}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {rst_n_pad}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {rst_n_pad}]
set_input_delay 0.0000 -clock [get_clocks {clk}] -min -add_delay [get_ports {uart_rx_pad}]
set_input_delay 4.0000 -clock [get_clocks {clk}] -max -add_delay [get_ports {uart_rx_pad}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[0]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[10]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[11]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[12]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[13]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[14]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[15]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[1]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[2]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[3]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[4]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[5]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[6]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[7]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[8]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {gpio_pad[9]}]
set_output_delay 4.0000 -clock [get_clocks {clk}] -add_delay [get_ports {uart_tx_pad}]
set_false_path -hold\
    -from [list [get_ports {gpio_pad[0]}]\
           [get_ports {gpio_pad[10]}]\
           [get_ports {gpio_pad[11]}]\
           [get_ports {gpio_pad[12]}]\
           [get_ports {gpio_pad[13]}]\
           [get_ports {gpio_pad[14]}]\
           [get_ports {gpio_pad[15]}]\
           [get_ports {gpio_pad[1]}]\
           [get_ports {gpio_pad[2]}]\
           [get_ports {gpio_pad[3]}]\
           [get_ports {gpio_pad[4]}]\
           [get_ports {gpio_pad[5]}]\
           [get_ports {gpio_pad[6]}]\
           [get_ports {gpio_pad[7]}]\
           [get_ports {gpio_pad[8]}]\
           [get_ports {gpio_pad[9]}]\
           [get_ports {uart_rx_pad}]]
set_false_path\
    -from [get_ports {rst_n_pad}]
###############################################################################
# Environment
###############################################################################
set_load -pin_load 10.0000 [get_ports {uart_tx_pad}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[15]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[14]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[13]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[12]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[11]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[10]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[9]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[8]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[7]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[6]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[5]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[4]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[3]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[2]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[1]}]
set_load -pin_load 10.0000 [get_ports {gpio_pad[0]}]
set_timing_derate -early 0.9500
set_timing_derate -late 1.0500
###############################################################################
# Design Rules
###############################################################################
set_max_fanout 10.0000 [current_design]
