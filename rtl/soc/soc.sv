// The chip without its pads: core, memories, boot ROM and peripherals.
module soc #(
    parameter int unsigned CLK_HZ     = 50_000_000,
    parameter int unsigned BAUD       = 115_200,
    parameter int unsigned GPIO_WIDTH = 16,
    parameter logic [31:0] RESET_PC   = 32'h0001_0000  // boot ROM
) (
    input  logic                  clk_i,
    input  logic                  rst_ni,     // asynchronous, from the pad
    input  logic                  uart_rx_i,
    output logic                  uart_tx_o,
    input  logic [GPIO_WIDTH-1:0] gpio_i,
    output logic [GPIO_WIDTH-1:0] gpio_o,
    output logic [GPIO_WIDTH-1:0] gpio_oe_o,
    output rv_pkg::retire_t       retire_o    // simulation only, no pads
);

  logic rst_n;
  rst_sync u_rst_sync (
      .clk_i,
      .rst_ni,
      .rst_no(rst_n)
  );

  logic imem_req, imem_gnt, imem_err;
  logic dmem_req, dmem_we, dmem_err, dmem_mmio;
  logic mmio_valid, mmio_we, mmio_ready;
  logic irq_software, irq_timer, irq_external;
  logic [3:0] dmem_be, mmio_be;
  logic [31:0] imem_addr, imem_rdata, dmem_addr, dmem_wdata, dmem_rdata;
  logic [31:0] mmio_addr, mmio_wdata, mmio_rdata;
  logic [63:0] mtime;

  core #(
      .RESET_PC(RESET_PC)
  ) u_core (
      .clk_i,
      .rst_ni        (rst_n),
      .imem_req_o    (imem_req),
      .imem_addr_o   (imem_addr),
      .imem_gnt_i    (imem_gnt),
      .imem_rdata_i  (imem_rdata),
      .imem_err_i    (imem_err),
      .dmem_req_o    (dmem_req),
      .dmem_we_o     (dmem_we),
      .dmem_be_o     (dmem_be),
      .dmem_addr_o   (dmem_addr),
      .dmem_wdata_o  (dmem_wdata),
      .dmem_err_i    (dmem_err),
      .dmem_mmio_i   (dmem_mmio),
      .dmem_rdata_i  (dmem_rdata),
      .mmio_valid_o  (mmio_valid),
      .mmio_we_o     (mmio_we),
      .mmio_be_o     (mmio_be),
      .mmio_addr_o   (mmio_addr),
      .mmio_wdata_o  (mmio_wdata),
      .mmio_rdata_i  (mmio_rdata),
      .mmio_ready_i  (mmio_ready),
      .irq_software_i(irq_software),
      .irq_timer_i   (irq_timer),
      .irq_external_i(irq_external),
      .mtime_i       (mtime),
      .retire_o
  );

  memory u_mem (
      .clk_i,
      .rst_ni      (rst_n),
      .imem_req_i  (imem_req),
      .imem_addr_i (imem_addr),
      .imem_gnt_o  (imem_gnt),
      .imem_rdata_o(imem_rdata),
      .imem_err_o  (imem_err),
      .dmem_req_i  (dmem_req),
      .dmem_we_i   (dmem_we),
      .dmem_be_i   (dmem_be),
      .dmem_addr_i (dmem_addr),
      .dmem_wdata_i(dmem_wdata),
      .dmem_err_o  (dmem_err),
      .dmem_mmio_o (dmem_mmio),
      .dmem_rdata_o(dmem_rdata)
  );

  periph #(
      .CLK_HZ    (CLK_HZ),
      .BAUD      (BAUD),
      .GPIO_WIDTH(GPIO_WIDTH)
  ) u_periph (
      .clk_i,
      .rst_ni        (rst_n),
      .mmio_valid_i  (mmio_valid),
      .mmio_we_i     (mmio_we),
      .mmio_addr_i   (mmio_addr),
      .mmio_wdata_i  (mmio_wdata),
      .mmio_rdata_o  (mmio_rdata),
      .mmio_ready_o  (mmio_ready),
      .irq_software_o(irq_software),
      .irq_timer_o   (irq_timer),
      .irq_external_o(irq_external),
      .mtime_o       (mtime),
      .uart_rx_i,
      .uart_tx_o,
      .gpio_i,
      .gpio_o,
      .gpio_oe_o
  );

  logic unused;
  assign unused = &{mmio_be};  // always a whole word

endmodule
