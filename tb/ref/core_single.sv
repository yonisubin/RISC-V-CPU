// Single-cycle RV32I core built from the real core's modules. Simulation only:
// it proves those modules before the pipeline exists and stays as a simple
// reference afterwards. It needs memories with combinational reads.
//
// There are no CSRs, so a trap cannot be taken. The faulting instruction does
// not retire, changes no state, and the core stops there with trap_o high.
module core_single
  import rv_pkg::*;
#(
    parameter logic [31:0] RESET_PC = 32'h0
) (
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic [31:0] imem_addr_o,
    input  logic [31:0] imem_rdata_i,
    input  logic        imem_err_i,
    output logic        dmem_req_o,
    output logic        dmem_we_o,
    output logic [ 3:0] dmem_be_o,
    output logic [31:0] dmem_addr_o,
    output logic [31:0] dmem_wdata_o,
    input  logic [31:0] dmem_rdata_i,
    input  logic        dmem_err_i,
    // Retire trace, valid during the cycle the instruction completes.
    output logic        retire_o,
    output logic [31:0] retire_pc_o,
    output logic [31:0] retire_instr_o,
    output logic        retire_rd_we_o,
    output logic [31:0] retire_rd_data_o,
    output logic        trap_o,
    output exc_e        trap_cause_o
);

  logic [31:0] pc, pc4, instr, imm, rs1, rs2, op_a, op_b, alu_result, load_data, target;
  logic taken, redirect, misaligned, access;
  ctrl_t decoded, ctrl;

  assign instr = imem_rdata_i;
  assign pc4   = pc + 32'd4;

  decoder u_decoder (
      .instr_i(instr),
      .ctrl_o (decoded)
  );
  // RV32I only: anything newer is an illegal instruction here.
  always_comb begin
    ctrl = decoded;
    if (decoded.csr || decoded.mul || decoded.div || decoded.mret || decoded.wfi) begin
      ctrl         = '0;
      ctrl.illegal = 1'b1;
    end
  end
  immgen u_immgen (
      .instr_i(instr[31:7]),
      .sel_i  (ctrl.imm),
      .imm_o  (imm)
  );
  regfile #(
      .BYPASS(1'b0)
  ) u_regfile (
      .clk_i,
      .rst_ni,
      .rs1_addr_i(instr[19:15]),
      .rs1_data_o(rs1),
      .rs2_addr_i(instr[24:20]),
      .rs2_data_o(rs2),
      .we_i      (retire_rd_we_o),
      .rd_addr_i (instr[11:7]),
      .rd_data_i (retire_rd_data_o)
  );

  always_comb begin
    unique case (ctrl.op_a)
      OP_A_PC:   op_a = pc;
      OP_A_ZERO: op_a = '0;
      default:   op_a = rs1;
    endcase
  end
  assign op_b = ctrl.op_b_imm ? imm : rs2;

  alu u_alu (
      .op_i    (ctrl.alu_op),
      .a_i     (op_a),
      .b_i     (op_b),
      .result_o(alu_result)
  );
  branch u_branch (
      .funct3_i(instr[14:12]),
      .rs1_i   (rs1),
      .rs2_i   (rs2),
      .taken_o (taken)
  );

  assign redirect = ctrl.jal || ctrl.jalr || (ctrl.branch && taken);
  assign target   = ctrl.jalr ? {alu_result[31:1], 1'b0} : pc + imm;

  // Data memory
  assign access = ctrl.load || ctrl.store;
  store_align u_store_align (
      .size_i      (instr[13:12]),
      .offset_i    (alu_result[1:0]),
      .data_i      (rs2),
      .be_o        (dmem_be_o),
      .data_o      (dmem_wdata_o),
      .misaligned_o(misaligned)
  );
  load_align u_load_align (
      .funct3_i(instr[14:12]),
      .offset_i(alu_result[1:0]),
      .data_i  (dmem_rdata_i),
      .data_o  (load_data)
  );
  assign imem_addr_o = pc;
  assign dmem_addr_o = alu_result;
  assign dmem_req_o  = access;
  assign dmem_we_o   = ctrl.store && retire_o;

  // Traps, highest priority first
  always_comb begin
    trap_o       = 1'b1;
    trap_cause_o = EXC_ILLEGAL;
    if (imem_err_i) trap_cause_o = EXC_INSTR_FAULT;
    else if (ctrl.illegal) trap_cause_o = EXC_ILLEGAL;
    else if (ctrl.ecall) trap_cause_o = EXC_ECALL_M;
    else if (ctrl.ebreak) trap_cause_o = EXC_BREAKPOINT;
    else if (redirect && target[1]) trap_cause_o = EXC_INSTR_MISALIGNED;
    else if (access && misaligned)
      trap_cause_o = ctrl.store ? EXC_STORE_MISALIGNED : EXC_LOAD_MISALIGNED;
    else if (access && dmem_err_i) trap_cause_o = ctrl.store ? EXC_STORE_FAULT : EXC_LOAD_FAULT;
    else trap_o = 1'b0;
  end

  // Writeback and retirement
  always_comb begin
    unique case (ctrl.wb)
      WB_MEM:  retire_rd_data_o = load_data;
      WB_PC4:  retire_rd_data_o = pc4;
      default: retire_rd_data_o = alu_result;
    endcase
  end
  assign retire_o       = rst_ni && !trap_o;
  assign retire_pc_o    = pc;
  assign retire_instr_o = instr;
  assign retire_rd_we_o = retire_o && ctrl.rd_we;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) pc <= RESET_PC;
    else if (retire_o) pc <= redirect ? target : pc4;
  end

  // FENCE.I needs no action without a pipeline; the uses_* flags are for the
  // pipeline's hazard logic.
  logic unused;
  assign unused = &{ctrl.fence_i, ctrl.uses_rs1, ctrl.uses_rs2, ctrl.csr, ctrl.mul, ctrl.div, ctrl.mret,
                    ctrl.wfi};

endmodule
