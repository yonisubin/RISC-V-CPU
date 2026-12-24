// Peripherals behind the core's MMIO port, and the address decode between them.
// None of them needs wait states. Accesses are whole words; the core faults
// anything smaller, and anything outside the three regions.
module periph #(
    parameter int unsigned CLK_HZ     = 50_000_000,
    parameter int unsigned BAUD       = 115_200,
    parameter int unsigned GPIO_WIDTH = 16
) (
    input logic clk_i,
    input logic rst_ni,

    input  logic        mmio_valid_i,
    input  logic        mmio_we_i,
    input  logic [31:0] mmio_addr_i,
    input  logic [31:0] mmio_wdata_i,
    output logic [31:0] mmio_rdata_o,
    output logic        mmio_ready_o,

    output logic        irq_software_o,
    output logic        irq_timer_o,
    output logic        irq_external_o,
    output logic [63:0] mtime_o,

    input  logic                  uart_rx_i,
    output logic                  uart_tx_o,
    input  logic [GPIO_WIDTH-1:0] gpio_i,
    output logic [GPIO_WIDTH-1:0] gpio_o,
    output logic [GPIO_WIDTH-1:0] gpio_oe_o
);

  logic sel_clint, sel_uart, sel_gpio, wr;
  logic [31:0] clint_rdata, uart_rdata, gpio_rdata;

  assign sel_clint = mmio_addr_i[31:16] == 16'h0200;
  assign sel_uart  = mmio_addr_i[31:12] == 20'h2000_0;
  assign sel_gpio  = mmio_addr_i[31:12] == 20'h2000_1;
  assign wr        = mmio_valid_i && mmio_we_i;

  // Registers repeat every 16 bytes within the UART and GPIO regions.
  clint #(
      .CLK_HZ(CLK_HZ)
  ) u_clint (
      .clk_i,
      .rst_ni,
      .we_i   (wr && sel_clint),
      .addr_i (mmio_addr_i[15:0]),
      .wdata_i(mmio_wdata_i),
      .rdata_o(clint_rdata),
      .mtime_o,
      .irq_timer_o,
      .irq_software_o
  );

  uart #(
      .DIV_RESET(16'((CLK_HZ + BAUD / 2) / BAUD))
  ) u_uart (
      .clk_i,
      .rst_ni,
      .re_i   (mmio_valid_i && !mmio_we_i && sel_uart),
      .we_i   (wr && sel_uart),
      .addr_i (mmio_addr_i[3:0]),
      .wdata_i(mmio_wdata_i),
      .rdata_o(uart_rdata),
      .irq_o  (irq_external_o),
      .rx_i   (uart_rx_i),
      .tx_o   (uart_tx_o)
  );

  gpio #(
      .WIDTH(GPIO_WIDTH)
  ) u_gpio (
      .clk_i,
      .rst_ni,
      .we_i   (wr && sel_gpio),
      .addr_i (mmio_addr_i[3:0]),
      .wdata_i(mmio_wdata_i),
      .rdata_o(gpio_rdata),
      .gpio_i,
      .gpio_o,
      .gpio_oe_o
  );

  assign mmio_ready_o = 1'b1;
  always_comb begin
    mmio_rdata_o = '0;
    if (sel_clint) mmio_rdata_o = clint_rdata;
    if (sel_uart) mmio_rdata_o = uart_rdata;
    if (sel_gpio) mmio_rdata_o = gpio_rdata;
  end

endmodule
