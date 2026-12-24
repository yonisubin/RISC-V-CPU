// Stands in for the core in tests of the SoC around it: the testbench drives
// the core's outputs through the *_q signals.
module core
  import rv_pkg::*;
#(
    parameter logic [31:0] RESET_PC = 32'h0
) (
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
    input  logic [63:0] mtime_i,
    output retire_t     retire_o
);

  /* verilator lint_off UNDRIVEN */
  logic ireq_q  /* verilator public_flat_rw */;
  logic [31:0] iaddr_q  /* verilator public_flat_rw */;
  logic dreq_q  /* verilator public_flat_rw */;
  logic mreq_q  /* verilator public_flat_rw */;
  logic we_q  /* verilator public_flat_rw */;
  logic [3:0] be_q  /* verilator public_flat_rw */;
  logic [31:0] addr_q  /* verilator public_flat_rw */;
  logic [31:0] wdata_q  /* verilator public_flat_rw */;
  /* verilator lint_on UNDRIVEN */

  assign imem_req_o   = ireq_q;
  assign imem_addr_o  = iaddr_q;
  assign dmem_req_o   = dreq_q && !dmem_err_i;
  assign dmem_we_o    = we_q;
  assign dmem_be_o    = be_q;
  assign dmem_addr_o  = addr_q;
  assign dmem_wdata_o = wdata_q;
  assign mmio_valid_o = mreq_q;
  assign mmio_we_o    = we_q;
  assign mmio_be_o    = be_q;
  assign mmio_addr_o  = addr_q;
  assign mmio_wdata_o = wdata_q;
  assign retire_o     = '0;

  logic unused;
  assign unused = &{clk_i, rst_ni, imem_gnt_i, imem_rdata_i, imem_err_i, dmem_mmio_i, dmem_rdata_i,
                    mmio_rdata_i, mmio_ready_i, irq_software_i, irq_timer_i, irq_external_i,
                    mtime_i, RESET_PC};

endmodule
