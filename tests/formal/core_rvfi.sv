// RVFI for a core that has none of its own: follows the instruction in EX to WB
// and reads the pipeline registers of rtl/core/core.sv by name. The core stops
// at its first trap, so the trapping instruction is reported once.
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
    input  logic [31:0] dmem_rdata_i,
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

  rv_pkg::retire_t r;

  core u_core (
      .clk_i,
      .rst_ni,
      .imem_req_o,
      .imem_addr_o,
      .imem_gnt_i,
      .imem_rdata_i,
      .imem_err_i,
      .dmem_req_o,
      .dmem_we_o,
      .dmem_be_o,
      .dmem_addr_o,
      .dmem_wdata_o,
      .dmem_err_i,
      .dmem_rdata_i,
      .retire_o    (r),
      .trap_o      (rvfi_trap),
      .trap_cause_o()
  );

  // Operands and next PC as EX saw them, carried to WB. The pipeline never
  // stalls behind EX. A register field the instruction does not use is reported
  // as x0: the core does not stall for it, so its value may be stale.
  typedef struct packed {
    logic [4:0] rs1_addr, rs2_addr;
    logic [31:0] rs1, rs2, next_pc;
  } seen_t;
  seen_t ex, mem_q, wb_q;
  logic [31:0] rdata_q;
  logic stopped;

  assign ex.rs1_addr = u_core.ctrl_ex.uses_rs1 ? u_core.id_ex_q.instr[19:15] : '0;
  assign ex.rs2_addr = u_core.ctrl_ex.uses_rs2 ? u_core.id_ex_q.instr[24:20] : '0;
  assign ex.rs1      = ex.rs1_addr != '0 ? u_core.rs1_ex : '0;
  assign ex.rs2      = ex.rs2_addr != '0 ? u_core.rs2_ex : '0;
  always_comb begin
    ex.next_pc = u_core.pc4_ex;
    if (u_core.ctrl_ex.jalr) ex.next_pc = {u_core.alu_result[31:1], 1'b0};
    else if (u_core.ctrl_ex.jal || (u_core.ctrl_ex.branch && u_core.taken))
      ex.next_pc = u_core.id_ex_q.target;
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      mem_q      <= '0;
      wb_q       <= '0;
      rdata_q    <= '0;
      stopped    <= 1'b0;
      rvfi_order <= '0;
    end else begin
      mem_q   <= ex;
      wb_q    <= mem_q;
      rdata_q <= dmem_rdata_i;
      if (rvfi_valid) begin
        stopped    <= rvfi_trap;
        rvfi_order <= rvfi_order + 64'd1;
      end
    end
  end

  logic write, access;
  assign write          = r.rd_we && r.instr[11:7] != '0;
  assign access         = r.valid && r.mem.req;
  assign rvfi_valid     = (r.valid || rvfi_trap) && !stopped;
  assign rvfi_insn      = r.instr;
  assign rvfi_rs1_addr  = wb_q.rs1_addr;
  assign rvfi_rs2_addr  = wb_q.rs2_addr;
  assign rvfi_rs1_rdata = wb_q.rs1;
  assign rvfi_rs2_rdata = wb_q.rs2;
  assign rvfi_rd_addr   = write ? r.instr[11:7] : '0;
  assign rvfi_rd_wdata  = write ? r.rd_data : '0;
  assign rvfi_pc_rdata  = r.pc;
  assign rvfi_pc_wdata  = wb_q.next_pc;
  assign rvfi_mem_addr  = {r.mem.addr[31:2], 2'b00};
  assign rvfi_mem_rmask = access && !r.mem.we ? r.mem.be : '0;
  assign rvfi_mem_wmask = access && r.mem.we ? r.mem.be : '0;
  assign rvfi_mem_rdata = rdata_q;
  assign rvfi_mem_wdata = r.mem.wdata;

endmodule
