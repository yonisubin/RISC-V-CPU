// MUL, MULH, MULHSU and MULHU. op_i is funct3[1:0].
//
// Two stages. The first adds up the 34 partial products without propagating
// carries, which leaves two numbers in registers; the second adds those two. The
// operands must not change until the result has been used.
module mul (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic [ 1:0] op_i,
    input  logic [31:0] a_i,
    input  logic [31:0] b_i,
    output logic [31:0] result_o
);

  // Weights of the operands' top bits: -2^32 if signed and set, otherwise none.
  logic a_neg, b_neg;
  assign a_neg = op_i != 2'b11 && a_i[31];
  assign b_neg = !op_i[1] && b_i[31];

  // Partial products, modulo 2^64. Row i is a * b[i] * 2^i. Its sign bit has the
  // weight -2^(32+i); storing the inverted bit with a positive weight instead adds
  // 2^(32+i) too much, which over all 32 rows is -2^32 modulo 2^64. Row 32
  // subtracts a * 2^32 if b is negative, by inverting and adding one. Row 33 holds
  // both corrections: 2^32 for the signs, and another 2^32 if b is negative.
  localparam int ROWS = 34;
  logic [ROWS-1:0][63:0] rows;
  always_comb begin
    for (int i = 0; i < 32; i++)
      rows[i] = 64'({!(a_neg && b_i[i]), a_i & {32{b_i[i]}}}) << i;
    rows[32] = {~a_i & {32{b_neg}}, 32'b0};
    rows[33] = {30'b0, b_neg, !b_neg, 32'b0};
  end

  // Each level of full adders turns three rows into two: 34, 23, 16, 11, 8, 6, 4,
  // 3, 2. Rows left over pass through.
  function automatic int rows_at(int level);
    int n = ROWS;
    for (int i = 0; i < level; i++) n = n - n / 3;
    return n;
  endfunction

  localparam int LEVELS = 8;
  for (genvar l = 0; l <= LEVELS; l++) begin : g_level
    logic [rows_at(l)-1:0][63:0] r;
    if (l == 0) begin : g_first
      assign r = rows;
    end else begin : g_next
      localparam int N = rows_at(l - 1);
      for (genvar k = 0; k < N / 3; k++) begin : g_add
        logic [63:0] x, y, z, carry;
        assign x          = g_level[l-1].r[3*k];
        assign y          = g_level[l-1].r[3*k+1];
        assign z          = g_level[l-1].r[3*k+2];
        assign carry      = (x & y) | (x & z) | (y & z);
        assign r[2*k]     = x ^ y ^ z;
        assign r[2*k+1]   = {carry[62:0], 1'b0};
        logic unused;
        assign unused = carry[63];
      end
      for (genvar k = 0; k < N % 3; k++) begin : g_pass
        assign r[2*(N/3)+k] = g_level[l-1].r[3*(N/3)+k];
      end
    end
  end

  logic [63:0] sum_q, carry_q, product;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      sum_q   <= '0;
      carry_q <= '0;
    end else begin
      sum_q   <= g_level[LEVELS].r[0];
      carry_q <= g_level[LEVELS].r[1];
    end
  end

  assign product  = sum_q + carry_q;
  assign result_o = (op_i == 2'b00) ? product[31:0] : product[63:32];

endmodule
