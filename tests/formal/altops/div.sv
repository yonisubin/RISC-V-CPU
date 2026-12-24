// Stands in for rtl/core/div.sv: same handshake, riscv-formal's replacement
// operations, and three cycles instead of 33 so that a bounded check can see
// past a division. The real divider is covered by the unit tests only.
module div (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        start_i,
    input  logic        flush_i,
    input  logic [ 1:0] op_i,
    input  logic [31:0] a_i,
    input  logic [31:0] b_i,
    output logic        busy_o,
    output logic        done_o,
    output logic [31:0] result_o
);
  logic last;
  logic [31:0] mask, value;

  always_comb begin
    unique case (op_i)
      2'b00: mask = 32'h7f8529ec;
      2'b01: mask = 32'h10e8fd70;
      2'b10: mask = 32'h8da68fa5;
      2'b11: mask = 32'h3138d0e1;
    endcase
  end

  assign done_o   = busy_o && last;
  // Garbage outside the done cycle, as with the real divider.
  assign result_o = done_o ? value : ~value;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      busy_o <= 1'b0;
      last   <= 1'b0;
      value  <= '0;
    end else if (flush_i) begin
      busy_o <= 1'b0;
    end else if (busy_o) begin
      busy_o <= !last;
      last   <= 1'b1;
    end else if (start_i) begin
      busy_o <= 1'b1;
      last   <= 1'b0;
      value  <= (a_i - b_i) ^ mask;
    end
  end
endmodule
