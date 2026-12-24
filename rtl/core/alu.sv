module alu
  import rv_pkg::*;
(
    input  alu_op_e        op_i,
    input  logic    [31:0] a_i,
    input  logic    [31:0] b_i,
    output logic    [31:0] result_o
);

  // One adder serves ADD, SUB and both comparisons.
  logic subtract, carry, lt, ltu;
  logic [31:0] sum;
  assign subtract     = op_i inside {ALU_SUB, ALU_SLT, ALU_SLTU};
  assign {carry, sum} = {1'b0, a_i} + {1'b0, b_i ^ {32{subtract}}} + 33'(subtract);
  assign ltu          = !carry;
  assign lt           = (a_i[31] != b_i[31]) ? a_i[31] : ltu;

  // One shifter serves both right shifts.
  logic signed [32:0] shifted;
  assign shifted = $signed({op_i == ALU_SRA && a_i[31], a_i}) >>> b_i[4:0];

  always_comb begin
    unique case (op_i)
      ALU_ADD, ALU_SUB: result_o = sum;
      ALU_SLL:          result_o = a_i << b_i[4:0];
      ALU_SLT:          result_o = {31'b0, lt};
      ALU_SLTU:         result_o = {31'b0, ltu};
      ALU_XOR:          result_o = a_i ^ b_i;
      ALU_SRL, ALU_SRA: result_o = shifted[31:0];
      ALU_OR:           result_o = a_i | b_i;
      ALU_AND:          result_o = a_i & b_i;
      default:          result_o = '0;
    endcase
  end

  logic unused;
  assign unused = shifted[32];

endmodule
