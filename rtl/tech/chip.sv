// Chip top: the SoC behind SG13G2 IO pads.
module chip (
`ifdef USE_POWER_PINS
    inout  wire        IOVDD,
    inout  wire        IOVSS,
    inout  wire        VDD,
    inout  wire        VSS,
`endif
    inout  wire        clk_pad,
    inout  wire        rst_n_pad,
    inout  wire        uart_rx_pad,
    inout  wire        uart_tx_pad,
    inout  wire [15:0] gpio_pad
);

`ifdef USE_POWER_PINS
  `define PAD_POWER .iovdd(IOVDD), .iovss(IOVSS), .vdd(VDD), .vss(VSS)
  `define PAD_POWER_COMMA `PAD_POWER,
`else
  `define PAD_POWER
  `define PAD_POWER_COMMA
`endif

  logic clk, rst_n, uart_rx, uart_tx;
  logic [15:0] gpio_in, gpio_out, gpio_oe;

  sg13g2_IOPadIn u_pad_clk (
      `PAD_POWER_COMMA
      .pad(clk_pad),
      .p2c(clk)
  );
  sg13g2_IOPadIn u_pad_rst_n (
      `PAD_POWER_COMMA
      .pad(rst_n_pad),
      .p2c(rst_n)
  );
  sg13g2_IOPadIn u_pad_uart_rx (
      `PAD_POWER_COMMA
      .pad(uart_rx_pad),
      .p2c(uart_rx)
  );
  // Always an output. The gate of the unused input buffer keeps the antenna
  // ratio of the supply rail that runs around the pad ring below its limit.
  /* verilator lint_off PINCONNECTEMPTY */
  sg13g2_IOPadInOut30mA u_pad_uart_tx (
      `PAD_POWER_COMMA
      .pad   (uart_tx_pad),
      .c2p   (uart_tx),
      .c2p_en(1'b1),
      .p2c   ()
  );
  /* verilator lint_on PINCONNECTEMPTY */
  for (genvar i = 0; i < 16; i++) begin : gen_gpio
    sg13g2_IOPadInOut30mA u_pad (
        `PAD_POWER_COMMA
        .pad   (gpio_pad[i]),
        .c2p   (gpio_out[i]),
        .c2p_en(gpio_oe[i]),
        .p2c   (gpio_in[i])
    );
  end

  // One set of supply pads per side
  for (genvar i = 0; i < 4; i++) begin : gen_supply
    (* keep *) sg13g2_IOPadVdd u_vdd (`PAD_POWER);
    (* keep *) sg13g2_IOPadVss u_vss (`PAD_POWER);
    (* keep *) sg13g2_IOPadIOVdd u_iovdd (`PAD_POWER);
    (* keep *) sg13g2_IOPadIOVss u_iovss (`PAD_POWER);
  end

  // retire_o, the simulation-only trace port, is left open.
  /* verilator lint_off PINMISSING */
  soc u_soc (
      .clk_i    (clk),
      .rst_ni   (rst_n),
      .uart_rx_i(uart_rx),
      .uart_tx_o(uart_tx),
      .gpio_i   (gpio_in),
      .gpio_o   (gpio_out),
      .gpio_oe_o(gpio_oe)
  );
  /* verilator lint_on PINMISSING */

endmodule
