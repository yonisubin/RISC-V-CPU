// The core's retire trace as RVFI.
module core_rvfi (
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
    output logic        rvfi_valid,
    output logic [63:0] rvfi_order,
    output logic [31:0] rvfi_insn,
    output logic        rvfi_trap,
    output logic        rvfi_intr,
    output logic [ 4:0] rvfi_rs1_addr,
    output logic [ 4:0] rvfi_rs2_addr,
    output logic [31:0] rvfi_rs1_rdata,
    output logic [31:0] rvfi_rs2_rdata,
    output logic [ 4:0] rvfi_rd_addr,
    output logic [31:0] rvfi_rd_wdata,
    output logic [31:0] rvfi_pc_rdata,
    output logic [31:0] rvfi_pc_wdata,
    output logic [31:0] rvfi_mem_addr,
    output logic [ 3:0] rvfi_mem_rmask,
    output logic [ 3:0] rvfi_mem_wmask,
    output logic [31:0] rvfi_mem_rdata,
    output logic [31:0] rvfi_mem_wdata
);

  rv_pkg::retire_t r;
  core u_core (
      .retire_o(r),
      .*
  );

  // A register field the instruction does not use is reported as x0: the core
  // does not wait for a load to it, so the traced value may be stale.
  rv_pkg::ctrl_t ctrl;
  decoder u_decoder (
      .instr_i(r.instr),
      .ctrl_o (ctrl)
  );

  // An interrupt replaces an instruction that has not run. It is not reported
  // itself; the next instruction is marked as the first of the handler.
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      rvfi_order <= '0;
      rvfi_intr  <= 1'b0;
    end else begin
      if (rvfi_valid) rvfi_order <= rvfi_order + 64'd1;
      if (r.trap && r.irq) rvfi_intr <= 1'b1;
      else if (rvfi_valid) rvfi_intr <= 1'b0;
    end
  end

  logic write, access;
  assign write          = r.valid && r.rd_we && r.instr[11:7] != '0;
  assign access         = r.valid && r.mem.req;
  assign rvfi_valid     = r.valid || (r.trap && !r.irq);
  assign rvfi_insn      = r.instr;
  assign rvfi_trap      = r.trap;
  assign rvfi_rs1_addr  = ctrl.uses_rs1 ? r.instr[19:15] : '0;
  assign rvfi_rs2_addr  = ctrl.uses_rs2 ? r.instr[24:20] : '0;
  assign rvfi_rs1_rdata = rvfi_rs1_addr != '0 ? r.rs1 : '0;
  assign rvfi_rs2_rdata = rvfi_rs2_addr != '0 ? r.rs2 : '0;
  assign rvfi_rd_addr   = write ? r.instr[11:7] : '0;
  assign rvfi_rd_wdata  = write ? r.rd_data : '0;
  assign rvfi_pc_rdata  = r.pc;
  assign rvfi_pc_wdata  = r.next_pc;
  assign rvfi_mem_addr  = {r.mem.addr[31:2], 2'b00};
  assign rvfi_mem_rmask = access && !r.mem.we ? r.mem.be : '0;
  assign rvfi_mem_wmask = access && r.mem.we ? r.mem.be : '0;
  assign rvfi_mem_rdata = r.mem.rdata;
  assign rvfi_mem_wdata = r.mem.wdata;

endmodule
