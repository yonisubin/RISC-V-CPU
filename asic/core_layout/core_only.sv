// The core with its simulation-only trace port left open, so that the layout
// has no pins for it.
module core_only (
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic        imem_req_o,
    output logic [31:0] imem_addr_o,
    input  logic        imem_gnt_i,
    input  logic [31:0] imem_rdata_i,
    input  logic        imem_err_i,
    output logic        dmem_req_o,
    output logic        dmem_we_o,
    output logic [ 3:0] dmem_be_o,
    output logic [31:0] dmem_addr_o,
    output logic [31:0] dmem_wdata_o,
    input  logic        dmem_err_i,
    input  logic        dmem_mmio_i,
    input  logic [31:0] dmem_rdata_i,
    output logic        mmio_valid_o,
    output logic        mmio_we_o,
    output logic [ 3:0] mmio_be_o,
    output logic [31:0] mmio_addr_o,
    output logic [31:0] mmio_wdata_o,
    input  logic [31:0] mmio_rdata_i,
    input  logic        mmio_ready_i,
    input  logic        irq_software_i,
    input  logic        irq_timer_i,
    input  logic        irq_external_i,
    input  logic [63:0] mtime_i
);

  /* verilator lint_off PINCONNECTEMPTY */
  core #(
      .RESET_PC(32'h0001_0000)
  ) u_core (
      .*,
      .retire_o()
  );
  /* verilator lint_on PINCONNECTEMPTY */

endmodule
