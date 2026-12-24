// Five-stage in-order pipeline: IF, ID, EX, MEM, WB.
//
// Memory ports expect synchronous RAM: a request in one cycle returns data in
// the next. Data requests are made from EX, so the data arrives in MEM.
//
// Every exception is known by the end of EX and travels with its instruction to
// WB. An instruction in EX can only change memory if nothing ahead of it in MEM
// or WB carries an exception, which keeps traps precise.
//
// There are no CSRs yet, so a trap cannot be taken: the core stops with trap_o
// high once the faulting instruction reaches WB.
module core
  import rv_pkg::*;
#(
    parameter logic [31:0] RESET_PC = 32'h0
) (
    input logic clk_i,
    input logic rst_ni,

    // Instruction port. gnt low means the data port has the RAM this cycle.
    output logic        imem_req_o,
    output logic [31:0] imem_addr_o,
    input  logic        imem_gnt_i,
    input  logic [31:0] imem_rdata_i,
    input  logic        imem_err_i,    // with rdata: address is not executable

    // Data port. err is combinational, in the request cycle.
    output logic        dmem_req_o,
    output logic        dmem_we_o,
    output logic [ 3:0] dmem_be_o,
    output logic [31:0] dmem_addr_o,
    output logic [31:0] dmem_wdata_o,
    input  logic        dmem_err_i,
    input  logic [31:0] dmem_rdata_i,

    output retire_t retire_o,
    output logic    trap_o,
    output exc_e    trap_cause_o
);

  // ---------------------------------------------------------------- registers

  typedef struct packed {
    logic        valid;
    logic [31:0] pc;
    logic [31:0] instr;
    logic        fetch_err;
  } if_id_t;

  typedef struct packed {
    logic        valid;
    logic [31:0] pc;
    logic [31:0] instr;
    ctrl_t       ctrl;
    logic [31:0] rs1;
    logic [31:0] rs2;
    logic [31:0] imm;
    logic [31:0] target;           // pc + imm
    logic        predicted_taken;  // ID already redirected fetch to target
    logic        exc;
    exc_e        cause;
  } id_ex_t;

  typedef struct packed {
    logic        valid;
    logic        exc;
    exc_e        cause;
    logic [31:0] pc;
    logic [31:0] instr;
    logic        rd_we;
    logic        is_load;
    logic [31:0] result;  // everything except load data
    mem_trace_t  mem;
  } ex_mem_t;

  typedef struct packed {
    logic        valid;
    logic        exc;
    exc_e        cause;
    logic [31:0] pc;
    logic [31:0] instr;
    logic        rd_we;
    logic [31:0] data;
    mem_trace_t  mem;
  } mem_wb_t;

  if_id_t if_id_q;
  id_ex_t id_ex_q, id_ex_d;
  ex_mem_t ex_mem_q, ex_mem_d;
  mem_wb_t mem_wb_q, mem_wb_d;

  // ------------------------------------------------------------------ control

  logic stall_id, redirect_id, redirect_ex, older_exc, halt;
  logic [31:0] target_id, target_ex;

  assign halt      = mem_wb_q.exc;
  assign older_exc = ex_mem_q.exc || mem_wb_q.exc;

  // ----------------------------------------------------------------------- IF

  logic if_valid;
  logic [31:0] if_pc;

  fetch #(
      .RESET_PC(RESET_PC)
  ) u_fetch (
      .clk_i,
      .rst_ni,
      .stall_i   (stall_id),
      .redirect_i(redirect_ex || redirect_id),
      .target_i  (redirect_ex ? target_ex : target_id),
      .imem_req_o,
      .imem_addr_o,
      .imem_gnt_i,
      .valid_o   (if_valid),
      .pc_o      (if_pc)
  );

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) if_id_q <= '0;
    else if (redirect_ex || redirect_id) if_id_q.valid <= 1'b0;
    else if (!stall_id)
      if_id_q <= '{valid: if_valid, pc: if_pc, instr: imem_rdata_i, fetch_err: imem_err_i};
  end

  // ----------------------------------------------------------------------- ID

  ctrl_t ctrl_id;
  logic [31:0] rs1_id, rs2_id, imm_id;
  logic predict_taken;

  decoder u_decoder (
      .instr_i(if_id_q.instr),
      .ctrl_o (ctrl_id)
  );
  immgen u_immgen (
      .instr_i(if_id_q.instr[31:7]),
      .sel_i  (ctrl_id.imm),
      .imm_o  (imm_id)
  );
  regfile #(
      .BYPASS(1'b1)
  ) u_regfile (
      .clk_i,
      .rst_ni,
      .rs1_addr_i(if_id_q.instr[19:15]),
      .rs1_data_o(rs1_id),
      .rs2_addr_i(if_id_q.instr[24:20]),
      .rs2_data_o(rs2_id),
      .we_i      (mem_wb_q.rd_we),
      .rd_addr_i (mem_wb_q.instr[11:7]),
      .rd_data_i (mem_wb_q.data)
  );

  // Load-use: the loaded value is only available to EX from WB.
  logic load_use;
  assign load_use = id_ex_q.valid && id_ex_q.ctrl.load && id_ex_q.instr[11:7] != '0 &&
      ((ctrl_id.uses_rs1 && if_id_q.instr[19:15] == id_ex_q.instr[11:7]) ||
       (ctrl_id.uses_rs2 && if_id_q.instr[24:20] == id_ex_q.instr[11:7]));
  assign stall_id = if_id_q.valid && load_use;

  // Static prediction: backward branches are taken, forward ones are not.
  assign target_id     = if_id_q.pc + imm_id;
  assign predict_taken = ctrl_id.jal || (ctrl_id.branch && imm_id[31]);
  assign redirect_id   = if_id_q.valid && !if_id_q.fetch_err && !stall_id && predict_taken;

  always_comb begin
    id_ex_d.valid           = if_id_q.valid && !stall_id && !redirect_ex;
    id_ex_d.pc              = if_id_q.pc;
    id_ex_d.instr           = if_id_q.instr;
    id_ex_d.ctrl            = ctrl_id;
    id_ex_d.rs1             = rs1_id;
    id_ex_d.rs2             = rs2_id;
    id_ex_d.imm             = imm_id;
    id_ex_d.target          = target_id;
    id_ex_d.predicted_taken = predict_taken;
    id_ex_d.exc             = 1'b1;
    id_ex_d.cause           = EXC_ILLEGAL;
    if (if_id_q.fetch_err) id_ex_d.cause = EXC_INSTR_FAULT;
    else if (ctrl_id.illegal) id_ex_d.cause = EXC_ILLEGAL;
    else if (ctrl_id.ecall) id_ex_d.cause = EXC_ECALL_M;
    else if (ctrl_id.ebreak) id_ex_d.cause = EXC_BREAKPOINT;
    else id_ex_d.exc = 1'b0;
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) id_ex_q <= '0;
    else id_ex_q <= id_ex_d;
  end

  // ----------------------------------------------------------------------- EX

  logic [31:0] rs1_ex, rs2_ex, op_a, op_b, alu_result, pc4_ex;
  logic taken, access, misaligned, ok_ex;
  ctrl_t ctrl_ex;
  assign ctrl_ex = id_ex_q.ctrl;
  assign pc4_ex  = id_ex_q.pc + 32'd4;

  // Forward from MEM (never load data, see load_use) or WB. MEM is newer.
  always_comb begin
    rs1_ex = id_ex_q.rs1;
    rs2_ex = id_ex_q.rs2;
    if (id_ex_q.instr[19:15] != '0) begin
      if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[19:15]) rs1_ex = ex_mem_q.result;
      else if (mem_wb_q.rd_we && mem_wb_q.instr[11:7] == id_ex_q.instr[19:15])
        rs1_ex = mem_wb_q.data;
    end
    if (id_ex_q.instr[24:20] != '0) begin
      if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[24:20]) rs2_ex = ex_mem_q.result;
      else if (mem_wb_q.rd_we && mem_wb_q.instr[11:7] == id_ex_q.instr[24:20])
        rs2_ex = mem_wb_q.data;
    end
  end

  always_comb begin
    unique case (ctrl_ex.op_a)
      OP_A_PC:   op_a = id_ex_q.pc;
      OP_A_ZERO: op_a = '0;
      default:   op_a = rs1_ex;
    endcase
  end
  assign op_b = ctrl_ex.op_b_imm ? id_ex_q.imm : rs2_ex;

  alu u_alu (
      .op_i    (ctrl_ex.alu_op),
      .a_i     (op_a),
      .b_i     (op_b),
      .result_o(alu_result)
  );
  branch u_branch (
      .funct3_i(id_ex_q.instr[14:12]),
      .rs1_i   (rs1_ex),
      .rs2_i   (rs2_ex),
      .taken_o (taken)
  );
  store_align u_store_align (
      .size_i      (id_ex_q.instr[13:12]),
      .offset_i    (alu_result[1:0]),
      .data_i      (rs2_ex),
      .be_o        (dmem_be_o),
      .data_o      (dmem_wdata_o),
      .misaligned_o(misaligned)
  );

  // An instruction in EX may act only if nothing ahead of it is trapping.
  assign ok_ex = id_ex_q.valid && !id_ex_q.exc && !older_exc;

  // Redirect when fetch did not follow the right path. FENCE.I refetches what
  // comes after it; stores ahead of it have already been written.
  always_comb begin
    redirect_ex = 1'b0;
    target_ex   = pc4_ex;
    if (ctrl_ex.jalr) begin
      redirect_ex = ok_ex;
      target_ex   = {alu_result[31:1], 1'b0};
    end else if (ctrl_ex.branch) begin
      redirect_ex = ok_ex && taken != id_ex_q.predicted_taken;
      target_ex   = taken ? id_ex_q.target : pc4_ex;
    end else if (ctrl_ex.fence_i) begin
      redirect_ex = ok_ex;
    end
  end

  logic jump_misaligned;
  assign jump_misaligned = (ctrl_ex.jalr && alu_result[1]) ||
      ((ctrl_ex.jal || (ctrl_ex.branch && taken)) && id_ex_q.target[1]);

  assign access       = ctrl_ex.load || ctrl_ex.store;
  assign dmem_addr_o  = alu_result;
  assign dmem_req_o   = ok_ex && access && !misaligned && !dmem_err_i;
  assign dmem_we_o    = ctrl_ex.store;

  always_comb begin
    ex_mem_d.valid   = id_ex_q.valid && !older_exc;
    ex_mem_d.pc      = id_ex_q.pc;
    ex_mem_d.instr   = id_ex_q.instr;
    ex_mem_d.is_load = ctrl_ex.load;
    ex_mem_d.result  = ctrl_ex.wb == WB_PC4 ? pc4_ex : alu_result;
    ex_mem_d.mem     = '{
        req: access,
        we: ctrl_ex.store,
        be: dmem_be_o,
        addr: alu_result,
        wdata: dmem_wdata_o
    };

    ex_mem_d.exc   = ex_mem_d.valid;
    ex_mem_d.cause = id_ex_q.cause;
    if (id_ex_q.exc) ex_mem_d.cause = id_ex_q.cause;
    else if (jump_misaligned) ex_mem_d.cause = EXC_INSTR_MISALIGNED;
    else if (access && misaligned)
      ex_mem_d.cause = ctrl_ex.store ? EXC_STORE_MISALIGNED : EXC_LOAD_MISALIGNED;
    else if (access && dmem_err_i) ex_mem_d.cause = ctrl_ex.store ? EXC_STORE_FAULT : EXC_LOAD_FAULT;
    else ex_mem_d.exc = 1'b0;

    ex_mem_d.rd_we = ex_mem_d.valid && !ex_mem_d.exc && ctrl_ex.rd_we;
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) ex_mem_q <= '0;
    else ex_mem_q <= ex_mem_d;
  end

  // ---------------------------------------------------------------------- MEM

  logic [31:0] load_data;
  load_align u_load_align (
      .funct3_i(ex_mem_q.instr[14:12]),
      .offset_i(ex_mem_q.result[1:0]),
      .data_i  (dmem_rdata_i),
      .data_o  (load_data)
  );

  always_comb begin
    mem_wb_d = '{
        valid: ex_mem_q.valid,
        exc: ex_mem_q.exc,
        cause: ex_mem_q.cause,
        pc: ex_mem_q.pc,
        instr: ex_mem_q.instr,
        rd_we: ex_mem_q.rd_we,
        data: ex_mem_q.is_load ? load_data : ex_mem_q.result,
        mem: ex_mem_q.mem
    };
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) mem_wb_q <= '0;
    else if (!halt) mem_wb_q <= mem_wb_d;
  end

  // ----------------------------------------------------------------------- WB

  // Decoded for ID only, or already folded into the exception fields.
  logic unused;
  assign unused = &{ctrl_ex.illegal, ctrl_ex.imm, ctrl_ex.uses_rs1, ctrl_ex.uses_rs2,
                    ctrl_ex.ecall, ctrl_ex.ebreak};

  assign trap_o       = mem_wb_q.exc;
  assign trap_cause_o = mem_wb_q.cause;
  assign retire_o     = '{
      valid: mem_wb_q.valid && !mem_wb_q.exc,
      pc: mem_wb_q.pc,
      instr: mem_wb_q.instr,
      rd_we: mem_wb_q.rd_we,
      rd_data: mem_wb_q.data,
      mem: mem_wb_q.mem
  };

endmodule
