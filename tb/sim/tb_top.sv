// Simulation top level: the pipelined core and its memories, with the retire
// trace brought out for the C++ harness. tb/ref/tb_top.sv has the same ports
// around the single-cycle core.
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
    output logic [ 3:0] trap_cause_o
);

  logic ireq, ignt, ierr, dreq, dwe, derr;
  logic [31:0] iaddr, irdata, daddr, dwdata, drdata;
  logic    [3:0] dbe;
  retire_t       retire;
  exc_e          cause;

  core u_core (
      .clk_i,
      .rst_ni,
      .imem_req_o  (ireq),
      .imem_addr_o (iaddr),
      .imem_gnt_i  (ignt),
      .imem_rdata_i(irdata),
      .imem_err_i  (ierr),
      .dmem_req_o  (dreq),
      .dmem_we_o   (dwe),
      .dmem_be_o   (dbe),
      .dmem_addr_o (daddr),
      .dmem_wdata_o(dwdata),
      .dmem_err_i  (derr),
      .dmem_rdata_i(drdata),
      .retire_o    (retire),
      .trap_o,
      .trap_cause_o(cause)
  );

  memory u_mem (
      .clk_i,
      .rst_ni,
      .imem_req_i  (ireq),
      .imem_addr_i (iaddr),
      .imem_gnt_o  (ignt),
      .imem_rdata_o(irdata),
      .imem_err_o  (ierr),
      .dmem_req_i  (dreq),
      .dmem_we_i   (dwe),
      .dmem_be_i   (dbe),
      .dmem_addr_i (daddr),
      .dmem_wdata_i(dwdata),
      .dmem_err_o  (derr),
      .dmem_rdata_o(drdata)
  );

  assign retire_o           = retire.valid;
  assign retire_pc_o        = retire.pc;
  assign retire_instr_o     = retire.instr;
  assign retire_rd_we_o     = retire.rd_we;
  assign retire_rd_data_o   = retire.rd_data;
  assign retire_mem_req_o   = retire.mem.req;
  assign retire_mem_we_o    = retire.mem.we && retire.valid;
  assign retire_mem_be_o    = retire.mem.be;
  assign retire_mem_addr_o  = retire.mem.addr;
  assign retire_mem_wdata_o = retire.mem.wdata;
  assign trap_cause_o       = cause;

endmodule
