// MUL, MULH, MULHSU and MULHU. op_i is funct3[1:0].
module mul (
    input  logic [ 1:0] op_i,
    input  logic [31:0] a_i,
    input  logic [31:0] b_i,
    output logic [31:0] result_o
);

  // A 33rd bit makes both operands signed, so one multiplier serves all four.
  logic signed [32:0] a, b;
  logic signed [65:0] product;
  assign a        = $signed({op_i != 2'b11 && a_i[31], a_i});
  assign b        = $signed({!op_i[1] && b_i[31], b_i});
  assign product  = a * b;
  assign result_o = (op_i == 2'b00) ? product[31:0] : product[63:32];

  logic unused;
  assign unused = ^product[65:64];

endmodule
