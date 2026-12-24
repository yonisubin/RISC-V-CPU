// DIV, DIVU, REM and REMU by restoring division, one quotient bit per cycle.
// op_i is funct3[1:0]. The operands are sampled in the start cycle; done_o
// follows 32 cycles later, so an instruction spends 33 cycles in EX.
module div (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        start_i,  // ignored while busy, including the done cycle
    input  logic        flush_i,  // abort; also blocks a start in the same cycle
    input  logic [ 1:0] op_i,
    input  logic [31:0] a_i,
    input  logic [31:0] b_i,
    output logic        busy_o,
    output logic        done_o,
    output logic [31:0] result_o  // valid only with done_o
);

  logic [4:0] count;
  logic [31:0] rem, quot, divisor;  // quot also holds the dividend bits still to come
  logic is_rem, negate;

  // Work on magnitudes and fix the sign at the end.
  logic a_neg, b_neg;
  assign a_neg = !op_i[0] && a_i[31];
  assign b_neg = !op_i[0] && b_i[31];

  logic [32:0] shifted, diff;
  logic [31:0] rem_next, quot_next, magnitude;
  assign shifted   = {rem, quot[31]};
  assign diff      = shifted - {1'b0, divisor};
  assign rem_next  = diff[32] ? shifted[31:0] : diff[31:0];
  assign quot_next = {quot[30:0], !diff[32]};

  assign done_o    = busy_o && count == 5'd31;
  assign magnitude = is_rem ? rem_next : quot_next;
  assign result_o  = (magnitude ^ {32{negate}}) + 32'(negate);

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      busy_o  <= 1'b0;
      count   <= '0;
      rem     <= '0;
      quot    <= '0;
      divisor <= '0;
      is_rem  <= 1'b0;
      negate  <= 1'b0;
    end else if (flush_i) begin
      busy_o <= 1'b0;
    end else if (busy_o) begin
      busy_o <= !done_o;
      count  <= count + 5'd1;
      rem    <= rem_next;
      quot   <= quot_next;
    end else if (start_i) begin
      busy_o  <= 1'b1;
      count   <= '0;
      rem     <= '0;
      quot    <= a_neg ? -a_i : a_i;
      divisor <= b_neg ? -b_i : b_i;
      is_rem  <= op_i[1];
      // Division by zero gives an all-ones quotient, which must stay as it is.
      negate  <= op_i[1] ? a_neg : (a_neg != b_neg && b_i != '0);
    end
  end

endmodule
