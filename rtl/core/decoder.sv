// Instruction word to control signals. Purely combinational.
module decoder
  import rv_pkg::*;
(
    input  logic  [31:0] instr_i,
    output ctrl_t        ctrl_o
);

  // RV32IM major opcodes, instr[6:0].
  localparam logic [6:0] LOAD = 7'b0000011;
  localparam logic [6:0] MISC_MEM = 7'b0001111;
  localparam logic [6:0] OP_IMM = 7'b0010011;
  localparam logic [6:0] AUIPC = 7'b0010111;
  localparam logic [6:0] STORE = 7'b0100011;
  localparam logic [6:0] OP = 7'b0110011;
  localparam logic [6:0] LUI = 7'b0110111;
  localparam logic [6:0] BRANCH = 7'b1100011;
  localparam logic [6:0] JALR = 7'b1100111;
  localparam logic [6:0] JAL = 7'b1101111;
  localparam logic [6:0] SYSTEM = 7'b1110011;

  logic [2:0] funct3;
  logic [6:0] funct7;
  assign funct3 = instr_i[14:12];
  assign funct7 = instr_i[31:25];

  ctrl_t c;
  logic  legal;

  always_comb begin
    c     = '0;
    legal = 1'b0;

    unique case (instr_i[6:0])
      LUI: begin
        legal      = 1'b1;
        c.op_a     = OP_A_ZERO;
        c.op_b_imm = 1'b1;
        c.imm      = IMM_U;
        c.rd_we    = 1'b1;
      end

      AUIPC: begin
        legal      = 1'b1;
        c.op_a     = OP_A_PC;
        c.op_b_imm = 1'b1;
        c.imm      = IMM_U;
        c.rd_we    = 1'b1;
      end

      JAL: begin
        legal   = 1'b1;
        c.jal   = 1'b1;
        c.imm   = IMM_J;
        c.wb    = WB_PC4;
        c.rd_we = 1'b1;
      end

      JALR: begin
        legal      = funct3 == 3'b000;
        c.jalr     = 1'b1;
        c.uses_rs1 = 1'b1;
        c.op_b_imm = 1'b1;
        c.imm      = IMM_I;
        c.wb       = WB_PC4;
        c.rd_we    = 1'b1;
      end

      BRANCH: begin
        legal      = funct3[2:1] != 2'b01;
        c.branch   = 1'b1;
        c.uses_rs1 = 1'b1;
        c.uses_rs2 = 1'b1;
        c.imm      = IMM_B;
      end

      LOAD: begin
        legal      = funct3 inside {3'b000, 3'b001, 3'b010, 3'b100, 3'b101};
        c.load     = 1'b1;
        c.uses_rs1 = 1'b1;
        c.op_b_imm = 1'b1;
        c.imm      = IMM_I;
        c.wb       = WB_MEM;
        c.rd_we    = 1'b1;
      end

      STORE: begin
        legal      = funct3 inside {3'b000, 3'b001, 3'b010};
        c.store    = 1'b1;
        c.uses_rs1 = 1'b1;
        c.uses_rs2 = 1'b1;
        c.op_b_imm = 1'b1;
        c.imm      = IMM_S;
      end

      OP_IMM: begin
        unique case (funct3)
          3'b001:  legal = funct7 == 7'b0000000;
          3'b101:  legal = funct7 inside {7'b0000000, 7'b0100000};
          default: legal = 1'b1;
        endcase
        // Only the right shift uses bit 30; elsewhere it belongs to the immediate.
        c.alu_op   = alu_op_e'({funct3 == 3'b101 && funct7[5], funct3});
        c.uses_rs1 = 1'b1;
        c.op_b_imm = 1'b1;
        c.imm      = IMM_I;
        c.rd_we    = 1'b1;
      end

      OP: begin
        legal = funct7 == 7'b0000000 ||
                (funct7 == 7'b0100000 && funct3 inside {3'b000, 3'b101});
        c.alu_op   = alu_op_e'({funct7[5], funct3});
        c.uses_rs1 = 1'b1;
        c.uses_rs2 = 1'b1;
        c.rd_we    = 1'b1;
        if (funct7 == 7'b0000001) begin
          legal    = 1'b1;
          c.alu_op = ALU_ADD;
          c.mul    = !funct3[2];
          c.div    = funct3[2];
        end
      end

      MISC_MEM: begin
        // FENCE is a no-op. Both forms must ignore their reserved fields.
        legal     = funct3 inside {3'b000, 3'b001};
        c.fence_i = funct3[0];
      end

      SYSTEM: begin
        if (funct3 == 3'b000) begin
          c.ecall  = instr_i[31:20] == 12'h000;
          c.ebreak = instr_i[31:20] == 12'h001;
          c.mret   = instr_i[31:20] == 12'h302;
          c.wfi    = instr_i[31:20] == 12'h105;
          legal    = instr_i[19:7] == '0 && (c.ecall || c.ebreak || c.mret || c.wfi);
        end else begin
          // Whether the CSR exists and may be written is checked in EX.
          legal      = funct3 != 3'b100;
          c.csr      = 1'b1;
          c.uses_rs1 = !funct3[2];
          c.rd_we    = 1'b1;
        end
      end

      default: ;
    endcase

    if (legal) ctrl_o = c;
    else begin
      ctrl_o         = '0;
      ctrl_o.illegal = 1'b1;
    end
  end

endmodule
