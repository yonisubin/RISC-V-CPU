// Pipelined core under riscv-formal. Everything the core reads is free every
// cycle: instructions, load data, grants, peripheral waits, interrupts, mtime.
module rvfi_wrapper (
    input clock,
    input reset,
    `RVFI_OUTPUTS
    `RVFI_BUS_OUTPUTS
);
  (* keep *) `rvformal_rand_reg        imem_gnt;
  (* keep *) `rvformal_rand_reg [31:0] imem_rdata;
  (* keep *) `rvformal_rand_reg [31:0] dmem_rdata;
  (* keep *) `rvformal_rand_reg [31:0] mmio_rdata;
  (* keep *) `rvformal_rand_reg        mmio_ready;
  (* keep *) `rvformal_rand_reg [ 2:0] irq;
  (* keep *) `rvformal_rand_reg [63:0] mtime;

  (* keep *) wire        imem_req, dmem_req, dmem_we, mmio_valid, mmio_we;
  (* keep *) wire [31:0] imem_addr, dmem_addr, dmem_wdata, mmio_addr, mmio_wdata;
  (* keep *) wire [ 3:0] dmem_be, mmio_be;
  wire [31:0] mem_addr, io_addr;

  wire x, r, w, io;
  formal_map u_imap (.address(imem_addr), .log2len(2'd2), .R(), .W(), .X(x), .IO());
  formal_map u_dmap (.address(dmem_addr), .log2len(2'd2), .R(r), .W(w), .X(), .IO(io));

  // The RAM holds its output while nothing is requested, and the core relies on
  // that. A lost grant means a data access has used the RAM: anything goes.
  reg held = 0, x_q = 0;
  reg [31:0] rdata_q;
  always @(posedge clock) begin
    held    <= !reset && !imem_req && imem_gnt;
    rdata_q <= imem_rdata;
    if (imem_req && imem_gnt) x_q <= x;
  end
  always @* if (held) assume (imem_rdata == rdata_q);

  core_rvfi uut (
      .clk_i         (clock),
      .rst_ni        (!reset),
      .imem_req_o    (imem_req),
      .imem_addr_o   (imem_addr),
      .imem_gnt_i    (imem_gnt),
      .imem_rdata_i  (imem_rdata),
      .imem_err_i    (!x_q),
      .dmem_req_o    (dmem_req),
      .dmem_we_o     (dmem_we),
      .dmem_be_o     (dmem_be),
      .dmem_addr_o   (dmem_addr),
      .dmem_wdata_o  (dmem_wdata),
      .dmem_err_i    (dmem_we ? !w : !r),
      .dmem_mmio_i   (io),
      .dmem_rdata_i  (dmem_rdata),
      .mmio_valid_o  (mmio_valid),
      .mmio_we_o     (mmio_we),
      .mmio_be_o     (mmio_be),
      .mmio_addr_o   (mmio_addr),
      .mmio_wdata_o  (mmio_wdata),
      .mmio_rdata_i  (mmio_rdata),
      .mmio_ready_i  (mmio_ready),
      .irq_software_i(irq[0]),
      .irq_timer_i   (irq[1]),
      .irq_external_i(irq[2]),
      .mtime_i       (mtime),
      .rvfi_valid, .rvfi_order, .rvfi_insn, .rvfi_trap, .rvfi_intr,
      .rvfi_rs1_addr, .rvfi_rs2_addr, .rvfi_rs1_rdata, .rvfi_rs2_rdata,
      .rvfi_rd_addr, .rvfi_rd_wdata, .rvfi_pc_rdata, .rvfi_pc_wdata,
      .rvfi_mem_addr(mem_addr), .rvfi_mem_rmask, .rvfi_mem_wmask,
      .rvfi_mem_rdata, .rvfi_mem_wdata
  );

  assign rvfi_halt = 1'b0;
  assign rvfi_mode = 2'd3;
  assign rvfi_ixl  = 2'd1;

  formal_subword_io u_io (
      .valid(rvfi_valid), .insn(rvfi_insn), .rs1_rdata(rvfi_rs1_rdata),
      .fault(rvfi_mem_fault), .addr(io_addr),
      .rmask(rvfi_mem_fault_rmask), .wmask(rvfi_mem_fault_wmask)
  );
  assign rvfi_mem_addr = rvfi_mem_fault ? io_addr : mem_addr;

`ifdef RISCV_FORMAL_FAIRNESS
  // For the checks that something eventually happens: no grant or peripheral
  // response is withheld for more than two cycles in a row, no interrupt is
  // taken in between, and so no WFI either, which would rightly wait forever.
  reg [1:0] imem_wait = 0, mmio_wait = 0;
  always @(posedge clock) begin
    imem_wait <= !imem_gnt ? imem_wait + 2'd1 : 2'd0;
    mmio_wait <= (mmio_valid && !mmio_ready) ? mmio_wait + 2'd1 : 2'd0;
    assume (imem_wait < 2'd3);
    assume (mmio_wait < 2'd3);
    assume (irq == 0);
    assume (imem_rdata != 32'h1050_0073);
  end
`endif

`ifdef RISCV_FORMAL_CSR_MSCRATCH
  // riscv-formal wants each CSR access described next to the instruction. This
  // derives it from the retired instructions alone: `model` is what mscratch
  // must hold after them, starting from its reset value. The csrc_any check
  // compares what later reads return with it.
  reg [31:0] model;
  wire csr = rvfi_valid && !rvfi_trap && rvfi_insn[6:0] == 7'b1110011 &&
             rvfi_insn[13:12] != 0 && rvfi_insn[31:20] == 12'h340;
  wire csr_write = csr && (!rvfi_insn[13] || rvfi_insn[19:15] != 0);
  wire [31:0] arg = rvfi_insn[14] ? {27'd0, rvfi_insn[19:15]} : rvfi_rs1_rdata;
  wire [31:0] next = !rvfi_insn[13] ? arg : rvfi_insn[12] ? model & ~arg : model | arg;
  always @(posedge clock) begin
    if (reset) model <= 0;
    else if (csr_write) model <= next;
  end
`ifdef NO_TRAPPED_CSR
  // csrc_any ignores the trap flag and would count an instruction that never
  // ran, such as one at an address that cannot be fetched. That mscratch
  // accesses do not trap without reason is the csrw check's job.
  always @* if (rvfi_valid && rvfi_trap)
    assume (rvfi_insn[6:0] != 7'b1110011 || rvfi_insn[31:20] != 12'h340);
`endif
  assign rvfi_csr_mscratch_rmask = csr ? 32'hFFFF_FFFF : 32'd0;
  assign rvfi_csr_mscratch_rdata = rvfi_insn[11:7] != 0 ? rvfi_rd_wdata : model;
  assign rvfi_csr_mscratch_wmask = csr_write ? 32'hFFFF_FFFF : 32'd0;
  assign rvfi_csr_mscratch_wdata = next;
`endif

`ifdef RISCV_FORMAL_BUS
  // Channel 0 fetch, 1 RAM data, 2 peripherals. RAM answers a cycle later.
  //
  // The core requests every aligned access, whatever its address. The memory
  // block ignores requests to peripherals, unmapped addresses and stores to the
  // ROM, so those are not accesses here either. dmem_rdata stays free after them.
  wire ram_access = dmem_req && !io && (dmem_we ? w : r);
  reg i_q = 0, d_q = 0, d_we_q;
  reg [31:0] i_addr_q, d_addr_q, d_wdata_q;
  reg [3:0] d_be_q;
  always @(posedge clock) begin
    i_q       <= !reset && imem_req && imem_gnt;
    i_addr_q  <= imem_addr;
    d_q       <= !reset && ram_access;
    d_we_q    <= dmem_we;
    d_be_q    <= dmem_be;
    d_addr_q  <= dmem_addr;
    d_wdata_q <= dmem_wdata;
  end
  assign rvfi_bus_valid = {!reset && mmio_valid && mmio_ready, d_q, i_q};
  assign rvfi_bus_insn  = 3'b001;
  assign rvfi_bus_data  = 3'b110;
  assign rvfi_bus_fault = 3'b000;
  assign rvfi_bus_addr  = {mmio_addr[31:2], 2'b00, d_addr_q[31:2], 2'b00, i_addr_q[31:2], 2'b00};
  assign rvfi_bus_rmask = {mmio_we ? 4'd0 : 4'hF, d_we_q ? 4'd0 : 4'hF, 4'hF};
  assign rvfi_bus_wmask = {mmio_we ? mmio_be : 4'd0, d_we_q ? d_be_q : 4'd0, 4'd0};
  assign rvfi_bus_rdata = {mmio_rdata, dmem_rdata, imem_rdata};
  assign rvfi_bus_wdata = {mmio_wdata, d_wdata_q, 32'd0};
`endif
endmodule
