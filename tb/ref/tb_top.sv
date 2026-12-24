// Simulation top level: core plus instruction and data RAM, with the retire
// trace brought out for the C++ harness.
module tb_top
  import rv_pkg::*;
(
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic        retire_o,
    output logic [31:0] retire_pc_o,
    output logic [31:0] retire_instr_o,
    output logic        retire_rd_we_o,
    output logic [31:0] retire_rd_data_o,
    output logic        retire_mem_req_o,
    output logic        retire_mem_we_o,
    output logic [ 3:0] retire_mem_be_o,
    output logic [31:0] retire_mem_addr_o,
    output logic [31:0] retire_mem_wdata_o,
    output logic        trap_o,
    output logic        trap_irq_o,
    output logic [ 3:0] trap_cause_o,
    input  logic        mmio_wait_i,  // hold off a peripheral access
    input  logic [ 2:0] irq_i         // external, timer, software; besides the real ones
);

  logic [31:0] iaddr, irdata, daddr, dwdata, drdata, drdata_imem, drdata_dmem;
  logic dreq, dwe, isel, dsel_imem, dsel_dmem;
  logic [3:0] dbe;
  logic [31:0] dmem_fetch_unused;
  exc_e       cause;

  // 64 KiB each at 0x0000_0000 and 0x1000_0000; anything else faults.
  assign isel      = iaddr[31:16] == 16'h0000;
  assign dsel_imem = daddr[31:16] == 16'h0000;
  assign dsel_dmem = daddr[31:16] == 16'h1000;
  assign drdata    = dsel_dmem ? drdata_dmem : drdata_imem;

  core_single u_core (
      .clk_i,
      .rst_ni,
      .imem_addr_o (iaddr),
      .imem_rdata_i(irdata),
      .imem_err_i  (!isel),
      .dmem_req_o  (dreq),
      .dmem_we_o   (dwe),
      .dmem_be_o   (dbe),
      .dmem_addr_o (daddr),
      .dmem_wdata_o(dwdata),
      .dmem_rdata_i(drdata),
      .dmem_err_i  (!(dsel_imem || dsel_dmem)),
      .retire_o,
      .retire_pc_o,
      .retire_instr_o,
      .retire_rd_we_o,
      .retire_rd_data_o,
      .trap_o,
      .trap_cause_o(cause)
  );

  ram_comb u_imem (
      .clk_i,
      .fetch_addr_i (iaddr[15:2]),
      .fetch_rdata_o(irdata),
      .we_i         (dwe && dsel_imem),
      .be_i         (dbe),
      .addr_i       (daddr[15:2]),
      .wdata_i      (dwdata),
      .rdata_o      (drdata_imem)
  );

  ram_comb u_dmem (
      .clk_i,
      .fetch_addr_i ('0),
      .fetch_rdata_o(dmem_fetch_unused),
      .we_i         (dwe && dsel_dmem),
      .be_i         (dbe),
      .addr_i       (daddr[15:2]),
      .wdata_i      (dwdata),
      .rdata_o      (drdata_dmem)
  );

  assign retire_mem_req_o   = dreq;
  assign retire_mem_we_o    = dwe;
  assign retire_mem_be_o    = dbe;
  assign retire_mem_addr_o  = daddr;
  assign retire_mem_wdata_o = dwdata;
  assign trap_cause_o       = cause;

  logic unused;
  assign unused = &{iaddr[1:0], dmem_fetch_unused};

  assign trap_irq_o = 1'b0;

  logic unused_inputs;
  assign unused_inputs = &{mmio_wait_i, irq_i};

endmodule
