// Types shared by the core's modules.
package rv_pkg;

  // {funct7[5], funct3} of the matching OP instruction.
  typedef enum logic [3:0] {
    ALU_ADD  = 4'b0_000,
    ALU_SUB  = 4'b1_000,
    ALU_SLL  = 4'b0_001,
    ALU_SLT  = 4'b0_010,
    ALU_SLTU = 4'b0_011,
    ALU_XOR  = 4'b0_100,
    ALU_SRL  = 4'b0_101,
    ALU_SRA  = 4'b1_101,
    ALU_OR   = 4'b0_110,
    ALU_AND  = 4'b0_111
  } alu_op_e;

  typedef enum logic [1:0] {
    OP_A_RS1,
    OP_A_PC,
    OP_A_ZERO
  } op_a_e;

  typedef enum logic [2:0] {
    IMM_I,
    IMM_S,
    IMM_B,
    IMM_U,
    IMM_J
  } imm_e;

  typedef enum logic [1:0] {
    WB_ALU,
    WB_MEM,
    WB_PC4
  } wb_e;

  // Everything the datapath needs to know about an instruction. An illegal
  // instruction has `illegal` set and every other field zero, so it cannot
  // change any state.
  typedef struct packed {
    logic    illegal;
    alu_op_e alu_op;
    op_a_e   op_a;
    logic    op_b_imm;  // ALU operand B: 1 = immediate, 0 = rs2
    imm_e    imm;
    wb_e     wb;
    logic    rd_we;
    logic    uses_rs1;
    logic    uses_rs2;
    logic    branch;
    logic    jal;
    logic    jalr;
    logic    load;
    logic    store;
    logic    fence_i;
    logic    ecall;
    logic    ebreak;
    logic    mret;
    logic    wfi;
    logic    csr;
    logic    mul;
    logic    div;  // DIV, DIVU, REM, REMU
  } ctrl_t;

  // mcause exception codes.
  typedef enum logic [3:0] {
    EXC_INSTR_MISALIGNED = 4'd0,
    EXC_INSTR_FAULT      = 4'd1,
    EXC_ILLEGAL          = 4'd2,
    EXC_BREAKPOINT       = 4'd3,
    EXC_LOAD_MISALIGNED  = 4'd4,
    EXC_LOAD_FAULT       = 4'd5,
    EXC_STORE_MISALIGNED = 4'd6,
    EXC_STORE_FAULT      = 4'd7,
    EXC_ECALL_M          = 4'd11
  } exc_e;

  // Retire trace, compared against a reference model in simulation. The chip
  // leaves it unconnected and synthesis removes the logic behind it.
  typedef struct packed {
    logic        req;
    logic        we;
    logic [3:0]  be;
    logic [31:0] addr;
    logic [31:0] wdata;
    logic [31:0] rdata;  // whole word, before alignment
  } mem_trace_t;

  typedef struct packed {
    logic        valid;    // an instruction completes
    logic        trap;     // or traps instead; never both
    logic        irq;      // with trap: interrupt, taken before this instruction
    logic [3:0]  cause;    // with trap
    logic [31:0] pc;
    logic [31:0] instr;
    logic [31:0] rs1;      // register values after forwarding
    logic [31:0] rs2;
    logic        rd_we;
    logic [31:0] rd_data;  // mtval with trap
    logic [31:0] next_pc;
    mem_trace_t  mem;
  } retire_t;

endpackage
