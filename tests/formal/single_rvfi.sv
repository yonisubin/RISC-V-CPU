// RVFI for the single-cycle reference core. The core stops at its first trap,
// so the trapping instruction is reported once and nothing follows it.
module single_rvfi (
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic [31:0] imem_addr_o,
    input  logic [31:0] imem_rdata_i,
    input  logic        imem_err_i,
    output logic [31:0] dmem_addr_o,
    output logic [ 3:0] dmem_be_o,
    output logic        dmem_store_o,
    input  logic [31:0] dmem_rdata_i,
    input  logic        dmem_err_i,
    output logic        rvfi_valid,
    output logic [63:0] rvfi_order,
    output logic [31:0] rvfi_insn,
    output logic        rvfi_trap,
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

  logic req, we, retire, rd_we, stopped;
  logic [31:0] rd_data;

  core_single u_core (
      .clk_i,
      .rst_ni,
      .imem_addr_o,
      .imem_rdata_i,
      .imem_err_i,
      .dmem_req_o      (req),
      .dmem_we_o       (we),
      .dmem_be_o,
      .dmem_addr_o,
      .dmem_wdata_o    (rvfi_mem_wdata),
      .dmem_rdata_i,
      .dmem_err_i,
      .retire_o        (retire),
      .retire_pc_o     (rvfi_pc_rdata),
      .retire_instr_o  (rvfi_insn),
      .retire_rd_we_o  (rd_we),
      .retire_rd_data_o(rd_data),
      .trap_o          (rvfi_trap),
      .trap_cause_o    ()
  );

  assign dmem_store_o = u_core.ctrl.store;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      stopped    <= 1'b0;
      rvfi_order <= '0;
    end else if (rvfi_valid) begin
      stopped    <= rvfi_trap;
      rvfi_order <= rvfi_order + 64'd1;
    end
  end

  logic write;
  assign write          = rd_we && rvfi_insn[11:7] != 5'd0;
  assign rvfi_valid     = rst_ni && !stopped;
  assign rvfi_rs1_addr  = rvfi_insn[19:15];
  assign rvfi_rs2_addr  = rvfi_insn[24:20];
  assign rvfi_rs1_rdata = u_core.rs1;
  assign rvfi_rs2_rdata = u_core.rs2;
  assign rvfi_rd_addr   = write ? rvfi_insn[11:7] : 5'd0;
  assign rvfi_rd_wdata  = write ? rd_data : 32'd0;
  assign rvfi_pc_wdata  = u_core.redirect ? u_core.target : u_core.pc4;
  assign rvfi_mem_addr  = {dmem_addr_o[31:2], 2'b00};
  assign rvfi_mem_rmask = (retire && req && !we) ? dmem_be_o : 4'b0000;
  assign rvfi_mem_wmask = we ? dmem_be_o : 4'b0000;
  assign rvfi_mem_rdata = dmem_rdata_i;

endmodule
