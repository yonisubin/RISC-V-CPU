# 50 MHz. Port delays stand for what surrounds the core on the chip: SRAM data
# arrives about 9 ns after the clock at the slow corner, and addresses need some
# time for decoding, bank selection and SRAM setup.
create_clock -name clk -period 20 [get_ports clk_i]
set_clock_uncertainty 0.25 [get_clocks clk]
set_clock_transition 0.15 [get_clocks clk]

set_input_delay 2 -clock clk [all_inputs -no_clocks]
set_input_delay 10 -clock clk [get_ports {imem_rdata_i* dmem_rdata_i*}]
set_output_delay 2 -clock clk [all_outputs]
# The trace has no pads.
set_false_path -to [get_ports retire_o*]
set_false_path -from [get_ports rst_ni]

set_driving_cell -lib_cell sg13g2_buf_4 -pin X [all_inputs -no_clocks]
set_load 0.05 [all_outputs]
