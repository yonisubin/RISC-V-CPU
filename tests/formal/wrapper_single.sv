// Reference core under riscv-formal. Memory contents are free every cycle.
module rvfi_wrapper (
    input clock,
    input reset,
    `RVFI_OUTPUTS
);
  (* keep *) `rvformal_rand_reg [31:0] imem_rdata;
  (* keep *) `rvformal_rand_reg [31:0] dmem_rdata;
  (* keep *) wire [31:0] imem_addr, dmem_addr, mem_addr, io_addr;
  wire [3:0] dmem_be;
  wire dmem_store, x, r, w, io;

  formal_map u_imap (.address(imem_addr), .log2len(2'd2), .R(), .W(), .X(x), .IO());
  formal_map u_dmap (.address(dmem_addr), .log2len(2'd2), .R(r), .W(w), .X(), .IO(io));

  single_rvfi uut (
      .clk_i       (clock),
      .rst_ni      (!reset),
      .imem_addr_o (imem_addr),
      .imem_rdata_i(imem_rdata),
      .imem_err_i  (!x),
      .dmem_addr_o (dmem_addr),
      .dmem_be_o   (dmem_be),
      .dmem_store_o(dmem_store),
      .dmem_rdata_i(dmem_rdata),
      .dmem_err_i  ((dmem_store ? !w : !r) || (io && dmem_be != 4'b1111)),
      .rvfi_valid, .rvfi_order, .rvfi_insn, .rvfi_trap,
      .rvfi_rs1_addr, .rvfi_rs2_addr, .rvfi_rs1_rdata, .rvfi_rs2_rdata,
      .rvfi_rd_addr, .rvfi_rd_wdata, .rvfi_pc_rdata, .rvfi_pc_wdata,
      .rvfi_mem_addr(mem_addr), .rvfi_mem_rmask, .rvfi_mem_wmask,
      .rvfi_mem_rdata, .rvfi_mem_wdata
  );
  assign rvfi_halt = 1'b0;
  assign rvfi_intr = 1'b0;
  assign rvfi_mode = 2'd3;
  assign rvfi_ixl  = 2'd1;

  formal_subword_io u_io (
      .valid(rvfi_valid), .insn(rvfi_insn), .rs1_rdata(rvfi_rs1_rdata),
      .fault(rvfi_mem_fault), .addr(io_addr),
      .rmask(rvfi_mem_fault_rmask), .wmask(rvfi_mem_fault_wmask)
  );
  assign rvfi_mem_addr = rvfi_mem_fault ? io_addr : mem_addr;
endmodule
