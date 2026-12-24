// Stands in for rtl/core/mul.sv: riscv-formal's cheap replacement operations,
// with the real module's register between its two stages. It shows operands,
// results and hazards are routed correctly. It says nothing about the real
// multiplier's arithmetic, which the unit tests cover.
module mul (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic [ 1:0] op_i,
    input  logic [31:0] a_i,
    input  logic [31:0] b_i,
    output logic [31:0] result_o
);
  logic [31:0] mask, value_q;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) value_q <= '0;
    else value_q <= op_i == 2'b10 ? a_i - b_i : a_i + b_i;
  end

  always_comb begin
    unique case (op_i)
      2'b00: mask = 32'h5876063e;
      2'b01: mask = 32'hf6583fb7;
      2'b10: mask = 32'hecfbe137;
      2'b11: mask = 32'h949ce5e8;
    endcase
  end
  assign result_o = value_q ^ mask;
endmodule
