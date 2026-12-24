// Branch condition for BEQ, BNE, BLT, BGE, BLTU and BGEU.
module branch (
    input  logic [ 2:0] funct3_i,
    input  logic [31:0] rs1_i,
    input  logic [31:0] rs2_i,
    output logic        taken_o
);

  logic eq, lt, is_signed;
  assign is_signed = !funct3_i[1];
  assign eq        = rs1_i == rs2_i;
  assign lt        = $signed({is_signed && rs1_i[31], rs1_i}) <
                     $signed({is_signed && rs2_i[31], rs2_i});

  // funct3[2] picks less-than over equal; funct3[0] inverts the result.
  assign taken_o = (funct3_i[2] ? lt : eq) ^ funct3_i[0];

endmodule
