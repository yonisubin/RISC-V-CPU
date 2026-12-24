// Pipelined core with RAM ports only, through core_rvfi.sv. Instructions, load
// data and fetch grants are free every cycle.
module rvfi_wrapper (
    input clock,
    input reset,
    `RVFI_OUTPUTS
    `RVFI_BUS_OUTPUTS
);
  (* keep *) `rvformal_rand_reg        imem_gnt;
  (* keep *) `rvformal_rand_reg [31:0] imem_rdata;
  (* keep *) `rvformal_rand_reg [31:0] dmem_rdata;

  (* keep *) wire        imem_req, dmem_req, dmem_we;
  (* keep *) wire [31:0] imem_addr, dmem_addr, dmem_wdata;
  (* keep *) wire [ 3:0] dmem_be;
  wire [31:0] mem_addr, io_addr;
  wire x, r, w, io;

  // The RAM holds its output while nothing is requested, and the core relies on
  // that. A lost grant means a data access has used the RAM: anything goes.
  reg held = 0, fetched = 0, x_q = 0;
  reg [31:0] rdata_q, imem_addr_q;
  always @(posedge clock) begin
    held    <= !reset && !imem_req && imem_gnt;
    fetched <= !reset && imem_req && imem_gnt;
    rdata_q <= imem_rdata;
    if (imem_req && imem_gnt) begin
      x_q         <= x;
      imem_addr_q <= imem_addr;
    end
  end
  always @* if (held) assume (imem_rdata == rdata_q);

  formal_map u_imap (.address(imem_addr), .log2len(2'd2), .R(), .W(), .X(x), .IO());
  formal_map u_dmap (.address(dmem_addr), .log2len(2'd2), .R(r), .W(w), .X(), .IO(io));

  core_rvfi uut (
      .clk_i       (clock),
      .rst_ni      (!reset),
      .imem_req_o  (imem_req),
      .imem_addr_o (imem_addr),
      .imem_gnt_i  (imem_gnt),
      .imem_rdata_i(imem_rdata),
      .imem_err_i  (!x_q),
      .dmem_req_o  (dmem_req),
      .dmem_we_o   (dmem_we),
      .dmem_be_o   (dmem_be),
      .dmem_addr_o (dmem_addr),
      .dmem_wdata_o(dmem_wdata),
      .dmem_err_i  ((dmem_we ? !w : !r) || (io && dmem_be != 4'b1111)),
      .dmem_rdata_i(dmem_rdata),
      .rvfi_valid, .rvfi_order, .rvfi_insn, .rvfi_trap,
      .rvfi_rs1_addr, .rvfi_rs2_addr, .rvfi_rs1_rdata, .rvfi_rs2_rdata,
      .rvfi_rd_addr, .rvfi_rd_wdata, .rvfi_pc_rdata, .rvfi_pc_wdata,
      .rvfi_mem_addr(mem_addr), .rvfi_mem_rmask, .rvfi_mem_wmask,
      .rvfi_mem_rdata, .rvfi_mem_wdata
  );
  assign rvfi_halt = rvfi_trap;  // the core stops at a trap
  assign rvfi_intr = 1'b0;
  assign rvfi_mode = 2'd3;
  assign rvfi_ixl  = 2'd1;

  formal_subword_io u_io (
      .valid(rvfi_valid), .insn(rvfi_insn), .rs1_rdata(rvfi_rs1_rdata),
      .fault(rvfi_mem_fault), .addr(io_addr),
      .rmask(rvfi_mem_fault_rmask), .wmask(rvfi_mem_fault_wmask)
  );
  assign rvfi_mem_addr = rvfi_mem_fault ? io_addr : mem_addr;

`ifdef RISCV_FORMAL_FAIRNESS
  // For the checks that something eventually happens: no more than two lost
  // grants in a row.
  reg [1:0] lost = 0;
  always @(posedge clock) begin
    lost <= imem_gnt ? 2'd0 : lost + 2'd1;
    assume (lost < 2'd3);
  end
`endif

`ifdef RISCV_FORMAL_BUS
  // Channel 0 fetch, 1 data. RAM answers a cycle later.
  reg d_q = 0, d_we_q;
  reg [31:0] d_addr_q, d_wdata_q;
  reg [3:0] d_be_q;
  always @(posedge clock) begin
    d_q       <= !reset && dmem_req;
    d_we_q    <= dmem_we;
    d_be_q    <= dmem_be;
    d_addr_q  <= dmem_addr;
    d_wdata_q <= dmem_wdata;
  end
  assign rvfi_bus_valid = {1'b0, d_q, fetched};
  assign rvfi_bus_insn  = 3'b001;
  assign rvfi_bus_data  = 3'b110;
  assign rvfi_bus_fault = 3'b000;
  assign rvfi_bus_addr  = {32'd0, d_addr_q[31:2], 2'b00, imem_addr_q[31:2], 2'b00};
  assign rvfi_bus_rmask = {4'd0, d_we_q ? 4'd0 : 4'hF, 4'hF};
  assign rvfi_bus_wmask = {4'd0, d_we_q ? d_be_q : 4'd0, 4'd0};
  assign rvfi_bus_rdata = {32'd0, dmem_rdata, imem_rdata};
  assign rvfi_bus_wdata = {32'd0, d_wdata_q, 32'd0};
`endif
endmodule
