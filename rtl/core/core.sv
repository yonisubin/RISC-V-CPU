// Five-stage in-order pipeline: IF, ID, EX, MEM, WB.
//
// Memory ports expect synchronous RAM: a request in one cycle returns data in
// the next. Data requests are made from EX, so the data arrives in MEM.
//
// Every exception is known by the end of EX and travels with its instruction to
// WB, where the trap is taken. An instruction in EX may only act if nothing ahead
// of it in MEM or WB carries an exception, which keeps traps precise. Interrupts
// are attached to the instruction in ID and then behave like its exception.
//
// CSR instructions wait in EX until MEM and WB are empty and take effect there.
// Peripherals are accessed from MEM, the only stage that can wait for them.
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
    input  logic        dmem_err_i,    // address is not mapped
    input  logic        dmem_mmio_i,   // address belongs to a peripheral
    input  logic [31:0] dmem_rdata_i,

    // Peripheral port. An access completes in the cycle ready is high.
    output logic        mmio_valid_o,
    output logic        mmio_we_o,
    output logic [ 3:0] mmio_be_o,
    output logic [31:0] mmio_addr_o,
    output logic [31:0] mmio_wdata_o,
    input  logic [31:0] mmio_rdata_i,
    input  logic        mmio_ready_i,

    input logic        irq_software_i,
    input logic        irq_timer_i,
    input logic        irq_external_i,
    input logic [63:0] mtime_i,

    output retire_t retire_o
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
    logic        irq;              // the exception is an interrupt
    logic [ 3:0] cause;
    logic [31:0] tval;
  } id_ex_t;

  typedef struct packed {
    logic        valid;
    logic        exc;
    logic        irq;
    logic [ 3:0] cause;
    logic [31:0] pc;
    logic [31:0] instr;
    logic        rd_we;
    logic        is_load;
    logic        is_csr;
    logic        is_mmio;
    logic [31:0] result;   // everything except load data; mtval with exc
    mem_trace_t  mem;
    logic [31:0] rs1;      // trace only, like rs2 and next_pc
    logic [31:0] rs2;
    logic [31:0] next_pc;
  } ex_mem_t;

  typedef struct packed {
    logic        valid;
    logic        exc;
    logic        irq;
    logic [ 3:0] cause;
    logic [31:0] pc;
    logic [31:0] instr;
    logic        rd_we;
    logic        is_csr;
    logic [31:0] data;     // mtval with exc
    mem_trace_t  mem;
    logic [31:0] rs1;
    logic [31:0] rs2;
    logic [31:0] next_pc;
  } mem_wb_t;

  if_id_t if_id_q;
  id_ex_t id_ex_q, id_ex_d;
  ex_mem_t ex_mem_q, ex_mem_d;
  mem_wb_t mem_wb_q, mem_wb_d;

  // ------------------------------------------------------------------ control

  // A stage that stalls holds everything behind it too.
  logic stall_id, stall_ex, stall_mem;
  logic redirect_id, redirect_ex, trap, redirect, older_exc;
  logic [31:0] target_id, target_ex, trap_vector;

  assign trap      = mem_wb_q.exc;
  assign older_exc = ex_mem_q.exc || mem_wb_q.exc;
  assign redirect  = trap || redirect_ex || redirect_id;

  // ----------------------------------------------------------------------- IF

  logic if_valid;
  logic [31:0] if_pc;

  fetch #(
      .RESET_PC(RESET_PC)
  ) u_fetch (
      .clk_i,
      .rst_ni,
      .stall_i   (stall_id),
      .redirect_i(redirect),
      .target_i  (trap ? trap_vector : redirect_ex ? target_ex : target_id),
      .imem_req_o,
      .imem_addr_o,
      .imem_gnt_i,
      .valid_o   (if_valid),
      .pc_o      (if_pc)
  );

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) if_id_q <= '0;
    else if (redirect) if_id_q.valid <= 1'b0;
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
  assign stall_id = stall_ex || (if_id_q.valid && load_use);

  // Static prediction: backward branches are taken, forward ones are not.
  assign target_id     = if_id_q.pc + imm_id;
  assign predict_taken = ctrl_id.jal || (ctrl_id.branch && imm_id[31]);
  assign redirect_id   = if_id_q.valid && !if_id_q.fetch_err && !stall_id && predict_taken;

  // While a CSR instruction or MRET is in EX, the interrupt enables may be about
  // to change, so the interrupt waits for the next instruction.
  logic irq_pending, take_irq;
  logic [31:0] irq_cause;
  assign take_irq = irq_pending && !(id_ex_q.valid && (id_ex_q.ctrl.csr || id_ex_q.ctrl.mret));

  always_comb begin
    id_ex_d.valid           = if_id_q.valid && !stall_id && !redirect_ex && !trap;
    id_ex_d.pc              = if_id_q.pc;
    id_ex_d.instr           = if_id_q.instr;
    id_ex_d.ctrl            = ctrl_id;
    id_ex_d.rs1             = rs1_id;
    id_ex_d.rs2             = rs2_id;
    id_ex_d.imm             = imm_id;
    id_ex_d.target          = target_id;
    id_ex_d.predicted_taken = predict_taken;
    id_ex_d.exc             = 1'b1;
    id_ex_d.irq             = 1'b0;
    id_ex_d.cause           = EXC_ILLEGAL;
    id_ex_d.tval            = '0;
    if (take_irq) begin
      id_ex_d.irq   = 1'b1;
      id_ex_d.cause = irq_cause[3:0];
    end else if (if_id_q.fetch_err) begin
      id_ex_d.cause = EXC_INSTR_FAULT;
      id_ex_d.tval  = if_id_q.pc;
    end else if (ctrl_id.illegal) begin
      id_ex_d.tval = if_id_q.instr;
    end else if (ctrl_id.ecall) begin
      id_ex_d.cause = EXC_ECALL_M;
    end else if (ctrl_id.ebreak) begin
      id_ex_d.cause = EXC_BREAKPOINT;
      id_ex_d.tval  = if_id_q.pc;
    end else begin
      id_ex_d.exc = 1'b0;
    end
  end

  logic [31:0] rs1_ex, rs2_ex;  // after forwarding, see EX
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) id_ex_q <= '0;
    else if (!stall_ex) id_ex_q <= id_ex_d;
    else begin
      // The instructions being forwarded from move on, so keep their values.
      id_ex_q.rs1 <= rs1_ex;
      id_ex_q.rs2 <= rs2_ex;
    end
  end

  // ----------------------------------------------------------------------- EX

  logic [31:0] op_a, op_b, alu_result, pc4_ex;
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

  // Loads, stores and JALR get their address from an adder of their own. The ALU
  // computes the same sum, but later than the memories can take it.
  logic [31:0] addr_ex;
  assign addr_ex = rs1_ex + id_ex_q.imm;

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
      .offset_i    (addr_ex[1:0]),
      .data_i      (rs2_ex),
      .be_o        (dmem_be_o),
      .data_o      (dmem_wdata_o),
      .misaligned_o(misaligned)
  );

  // An instruction in EX may act only if nothing ahead of it is trapping.
  assign ok_ex = id_ex_q.valid && !id_ex_q.exc && !older_exc;

  logic [31:0] mul_result, div_result, csr_rdata, mepc;
  logic div_done, csr_illegal, csr_wait, wfi_wake, wfi_wake_q, mul_busy_q, mul_ready_q;

  // A multiply takes three cycles. The first stores the forwarded operands in
  // id_ex_q, as every stall does, where they stay. The second forms the partial
  // products from there and the third adds them up.
  mul u_mul (
      .clk_i,
      .rst_ni,
      .op_i    (id_ex_q.instr[13:12]),
      .a_i     (id_ex_q.rs1),
      .b_i     (id_ex_q.rs2),
      .result_o(mul_result)
  );

  // The result lasts one cycle, so a divide only starts once MEM cannot stall.
  /* verilator lint_off PINCONNECTEMPTY */
  div u_div (
      .clk_i,
      .rst_ni,
      .start_i (ok_ex && ctrl_ex.div && !stall_mem),
      .flush_i (trap),
      .op_i    (id_ex_q.instr[13:12]),
      .a_i     (rs1_ex),
      .b_i     (rs2_ex),
      .busy_o  (),
      .done_o  (div_done),
      .result_o(div_result)
  );
  /* verilator lint_on PINCONNECTEMPTY */

  // MEM and WB must be empty so that minstret has counted all older instructions.
  // The CSR instruction itself is then counted here instead of in WB.
  logic csr_commit, retire_count;
  assign csr_wait     = ctrl_ex.csr && (ex_mem_q.valid || mem_wb_q.valid);
  assign csr_commit   = ok_ex && ctrl_ex.csr && !stall_ex && !csr_illegal;
  assign retire_count = csr_commit || (mem_wb_q.valid && !mem_wb_q.exc && !mem_wb_q.is_csr);

  csr u_csr (
      .clk_i,
      .rst_ni,
      .addr_i       (id_ex_q.instr[31:20]),
      .op_i         (id_ex_q.instr[13:12]),
      .wdata_i      (id_ex_q.instr[14] ? {27'b0, id_ex_q.instr[19:15]} : rs1_ex),
      .we_i         (id_ex_q.instr[13:12] == 2'b01 || id_ex_q.instr[19:15] != '0),
      .commit_i     (csr_commit),
      .rdata_o      (csr_rdata),
      .illegal_o    (csr_illegal),
      .trap_i       (trap),
      .trap_pc_i    (mem_wb_q.pc),
      .trap_cause_i ({mem_wb_q.irq, 27'b0, mem_wb_q.cause}),
      .trap_tval_i  (mem_wb_q.data),
      .mret_i       (ok_ex && ctrl_ex.mret && !stall_ex),
      .trap_vector_o(trap_vector),
      .mepc_o       (mepc),
      .retire_i     (retire_count),
      .mtime_i,
      .irq_software_i,
      .irq_timer_i,
      .irq_external_i,
      .irq_pending_o(irq_pending),
      .irq_cause_o  (irq_cause),
      .wfi_wake_o   (wfi_wake)
  );

  assign stall_ex = stall_mem || (ok_ex && ((ctrl_ex.mul && !mul_ready_q) ||
      (ctrl_ex.div && !div_done) || csr_wait || (ctrl_ex.wfi && !wfi_wake_q)));

  // The interrupt lines come from a long comparison in the CLINT, so WFI looks
  // at them one cycle late to keep them out of the fetch address path.
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      mul_busy_q  <= 1'b0;
      mul_ready_q <= 1'b0;
      wfi_wake_q  <= 1'b0;
    end else begin
      mul_busy_q  <= ok_ex && ctrl_ex.mul && stall_ex;
      mul_ready_q <= ok_ex && ctrl_ex.mul && stall_ex && mul_busy_q;
      wfi_wake_q  <= wfi_wake;
    end
  end

  // Redirect when fetch did not follow the right path. FENCE.I refetches what
  // comes after it; stores ahead of it have already been written.
  always_comb begin
    redirect_ex = 1'b0;
    target_ex   = pc4_ex;
    if (ctrl_ex.jalr) begin
      redirect_ex = ok_ex && !stall_ex;
      target_ex   = {addr_ex[31:1], 1'b0};
    end else if (ctrl_ex.branch) begin
      redirect_ex = ok_ex && !stall_ex && taken != id_ex_q.predicted_taken;
      target_ex   = taken ? id_ex_q.target : pc4_ex;
    end else if (ctrl_ex.mret) begin
      redirect_ex = ok_ex && !stall_ex;
      target_ex   = mepc;
    end else if (ctrl_ex.fence_i) begin
      redirect_ex = ok_ex && !stall_ex;
    end
  end

  logic jump_misaligned;
  assign jump_misaligned = (ctrl_ex.jalr && addr_ex[1]) ||
      ((ctrl_ex.jal || (ctrl_ex.branch && taken)) && id_ex_q.target[1]);

  assign access       = ctrl_ex.load || ctrl_ex.store;
  assign dmem_addr_o  = addr_ex;
  assign dmem_req_o   = ok_ex && !stall_mem && access && !misaligned && !dmem_err_i && !dmem_mmio_i;
  assign dmem_we_o    = ctrl_ex.store;

  // Peripheral registers only take whole words.
  logic access_fault;
  assign access_fault = dmem_err_i || (dmem_mmio_i && id_ex_q.instr[13:12] != 2'b10);

  always_comb begin
    ex_mem_d.valid   = id_ex_q.valid && !older_exc && !stall_ex;
    ex_mem_d.pc      = id_ex_q.pc;
    ex_mem_d.instr   = id_ex_q.instr;
    ex_mem_d.is_load = ctrl_ex.load;
    ex_mem_d.is_csr  = ctrl_ex.csr;
    ex_mem_d.is_mmio = access && dmem_mmio_i;
    ex_mem_d.rs1     = rs1_ex;
    ex_mem_d.rs2     = rs2_ex;
    ex_mem_d.next_pc = ctrl_ex.jal ? id_ex_q.target : target_ex;
    ex_mem_d.mem     = '{
        req: access,
        we: ctrl_ex.store,
        be: dmem_be_o,
        addr: addr_ex,
        wdata: dmem_wdata_o,
        rdata: '0
    };

    ex_mem_d.exc    = ex_mem_d.valid;
    ex_mem_d.irq    = id_ex_q.irq;
    ex_mem_d.cause  = id_ex_q.cause;
    ex_mem_d.result = id_ex_q.tval;
    if (id_ex_q.exc) begin
    end else if (ctrl_ex.csr && csr_illegal) begin
      ex_mem_d.cause  = EXC_ILLEGAL;
      ex_mem_d.result = id_ex_q.instr;
    end else if (jump_misaligned) begin
      ex_mem_d.cause  = EXC_INSTR_MISALIGNED;
      ex_mem_d.result = ex_mem_d.next_pc;
    end else begin
      if (access && misaligned) ex_mem_d.cause = ctrl_ex.store ? EXC_STORE_MISALIGNED : EXC_LOAD_MISALIGNED;
      else if (access && access_fault) ex_mem_d.cause = ctrl_ex.store ? EXC_STORE_FAULT : EXC_LOAD_FAULT;
      else ex_mem_d.exc = 1'b0;

      if (ctrl_ex.mul) ex_mem_d.result = mul_result;
      else if (ctrl_ex.div) ex_mem_d.result = div_result;
      else if (ctrl_ex.csr) ex_mem_d.result = csr_rdata;
      else if (ctrl_ex.wb == WB_PC4) ex_mem_d.result = pc4_ex;
      else ex_mem_d.result = alu_result;  // also the address of a faulting access
    end

    ex_mem_d.rd_we = ex_mem_d.valid && !ex_mem_d.exc && ctrl_ex.rd_we;
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) ex_mem_q <= '0;
    else if (!stall_mem) ex_mem_q <= ex_mem_d;
  end

  // ---------------------------------------------------------------------- MEM

  logic [31:0] load_data;
  load_align u_load_align (
      .funct3_i(ex_mem_q.instr[14:12]),
      .offset_i(ex_mem_q.result[1:0]),
      .data_i  (dmem_rdata_i),
      .data_o  (load_data)
  );

  // Nothing ahead of an instruction in MEM can trap any more.
  assign mmio_valid_o = ex_mem_q.valid && !ex_mem_q.exc && ex_mem_q.is_mmio;
  assign mmio_we_o    = ex_mem_q.mem.we;
  assign mmio_be_o    = ex_mem_q.mem.be;
  assign mmio_addr_o  = ex_mem_q.result;
  assign mmio_wdata_o = ex_mem_q.mem.wdata;
  assign stall_mem    = mmio_valid_o && !mmio_ready_i;

  always_comb begin
    mem_wb_d = '{
        valid: ex_mem_q.valid && !stall_mem,
        exc: ex_mem_q.exc,
        irq: ex_mem_q.irq,
        cause: ex_mem_q.cause,
        pc: ex_mem_q.pc,
        instr: ex_mem_q.instr,
        rd_we: ex_mem_q.rd_we && !stall_mem,
        is_csr: ex_mem_q.is_csr,
        data: ex_mem_q.result,
        mem: ex_mem_q.mem,
        rs1: ex_mem_q.rs1,
        rs2: ex_mem_q.rs2,
        next_pc: ex_mem_q.next_pc
    };
    if (!ex_mem_q.exc && ex_mem_q.is_load)
      mem_wb_d.data = ex_mem_q.is_mmio ? mmio_rdata_i : load_data;
    mem_wb_d.mem.rdata = ex_mem_q.is_mmio ? mmio_rdata_i : dmem_rdata_i;
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) mem_wb_q <= '0;
    else mem_wb_q <= mem_wb_d;
  end

  // ----------------------------------------------------------------------- WB

  // Decoded for ID only, or already folded into the exception fields.
  logic unused;
  assign unused = &{ctrl_ex.illegal, ctrl_ex.imm, ctrl_ex.uses_rs1, ctrl_ex.uses_rs2,
                    ctrl_ex.ecall, ctrl_ex.ebreak, irq_cause[31:4]};

  assign retire_o = '{
      valid: mem_wb_q.valid && !mem_wb_q.exc,
      trap: mem_wb_q.exc,
      irq: mem_wb_q.irq,
      cause: mem_wb_q.cause,
      pc: mem_wb_q.pc,
      instr: mem_wb_q.instr,
      rs1: mem_wb_q.rs1,
      rs2: mem_wb_q.rs2,
      rd_we: mem_wb_q.rd_we,
      rd_data: mem_wb_q.data,
      next_pc: trap ? trap_vector : mem_wb_q.next_pc,
      mem: mem_wb_q.mem
  };

endmodule
