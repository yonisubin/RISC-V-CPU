// Stands in for rtl/core/mul.sv: riscv-formal's cheap replacement operations.
// It shows operands, results and hazards are routed correctly. It says nothing
// about the real multiplier's arithmetic, which the unit tests cover.
module mul (
    input  logic [ 1:0] op_i,
    input  logic [31:0] a_i,
    input  logic [31:0] b_i,
    output logic [31:0] result_o
);
  always_comb begin
    unique case (op_i)
      2'b00: result_o = (a_i + b_i) ^ 32'h5876063e;
      2'b01: result_o = (a_i + b_i) ^ 32'hf6583fb7;
      2'b10: result_o = (a_i - b_i) ^ 32'hecfbe137;
      2'b11: result_o = (a_i + b_i) ^ 32'h949ce5e8;
    endcase
  end
endmodule
