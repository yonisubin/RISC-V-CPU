// Stand-in for the SoC, used only to try out the chip layout flow. It is NOT
// functional: the placeholder core, both RAMs and enough registers to stand in
// for the boot ROM, CLINT, UART and GPIO.
module soc (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        uart_rx_i,
    output logic        uart_tx_o,
    input  logic [15:0] gpio_i,
    output logic [15:0] gpio_o,
    output logic [15:0] gpio_oe_o
);

  // Reset synchroniser: asserts at once, releases after two edges
  logic [1:0] rst_q;
  logic rst_n;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) rst_q <= '0;
    else rst_q <= {rst_q[0], 1'b1};
  end
  assign rst_n = rst_q[1];

  // Peripheral-sized state: a 64-bit timer with compare, a 16-byte FIFO and the
  // GPIO registers
  logic [63:0] mtime, mtimecmp;
  logic [7:0] fifo[16];
  logic [31:0] gpio_q[4];
  logic timer_hit;

  logic imem_req, dmem_req, dmem_we;
  logic [31:0] imem_addr, dmem_addr, dmem_wdata, imem_rdata, dmem_rdata;
  logic [ 3:0] dmem_be;
  logic [31:0] i_rdata, d_rdata, periph_rdata_q;
  logic i_from_d;
  logic [1:0] rsel_q;

  core u_core (
      .clk_i,
      .rst_ni(rst_n),
      .imem_req_o(imem_req),
      .imem_addr_o(imem_addr),
      .imem_rdata_i(imem_rdata),
      .dmem_req_o(dmem_req),
      .dmem_we_o(dmem_we),
      .dmem_be_o(dmem_be),
      .dmem_addr_o(dmem_addr),
      .dmem_wdata_o(dmem_wdata),
      .dmem_rdata_i(dmem_rdata),
      .irq_i({fifo[0][0], gpio_q[1][0], timer_hit})
  );

  assign i_from_d = dmem_req && dmem_addr[31:16] == 16'h0000;

  sram_wrap u_imem (
      .clk_i,
      .req_i  (i_from_d || imem_req),
      .we_i   (i_from_d && dmem_we),
      .be_i   (dmem_be),
      .addr_i (i_from_d ? dmem_addr[15:2] : imem_addr[15:2]),
      .wdata_i(dmem_wdata),
      .rdata_o(i_rdata)
  );
  sram_wrap u_dmem (
      .clk_i,
      .req_i  (dmem_req && dmem_addr[31:16] == 16'h1000),
      .we_i   (dmem_we),
      .be_i   (dmem_be),
      .addr_i (dmem_addr[15:2]),
      .wdata_i(dmem_wdata),
      .rdata_o(d_rdata)
  );

  assign imem_rdata = i_rdata;
  assign dmem_rdata = rsel_q[1] ? periph_rdata_q : rsel_q[0] ? i_rdata : d_rdata;

  always_ff @(posedge clk_i or negedge rst_n) begin
    if (!rst_n) begin
      rsel_q <= '0;
      periph_rdata_q <= '0;
      mtime <= '0;
      mtimecmp <= '0;
      timer_hit <= 1'b0;
      uart_tx_o <= 1'b1;
      for (int i = 0; i < 16; i++) fifo[i] <= '0;
      for (int i = 0; i < 4; i++) gpio_q[i] <= '0;
    end else begin
      mtime <= mtime + 64'd1;
      timer_hit <= mtime >= mtimecmp;
      gpio_q[0] <= {15'b0, uart_rx_i, gpio_i};
      gpio_q[1] <= gpio_q[0];
      uart_tx_o <= ^fifo[dmem_addr[5:2]];
      if (dmem_req) rsel_q <= {dmem_addr[29], i_from_d};
      if (dmem_req && dmem_addr[29]) begin
        periph_rdata_q <= mtime[31:0] ^ mtimecmp[63:32] ^ gpio_q[dmem_addr[3:2]] ^
            {24'b0, fifo[dmem_addr[5:2]]};
        if (dmem_we) begin
          fifo[dmem_addr[5:2]] <= dmem_wdata[7:0];
          if (dmem_addr[12]) gpio_q[{1'b1, dmem_addr[2]}] <= dmem_wdata;
          else if (dmem_addr[2]) mtimecmp[63:32] <= dmem_wdata;
          else mtimecmp[31:0] <= dmem_wdata;
        end
      end
    end
  end
  assign gpio_o    = gpio_q[2][15:0];
  assign gpio_oe_o = gpio_q[3][15:0];

endmodule
