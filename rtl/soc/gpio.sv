// General-purpose I/O. Registers are 32 bits; bits without a pad read as 0 and
// ignore writes.
//
//   0x0  IN   pad levels, two clocks late; read only
//   0x4  OUT  output levels
//   0x8  OE   1 = drive the pad; resets to 0
module gpio #(
    parameter int unsigned WIDTH = 16  // bonded out, at most 31
) (
    input  logic             clk_i,
    input  logic             rst_ni,
    input  logic             we_i,
    input  logic [      3:0] addr_i,
    input  logic [     31:0] wdata_i,
    output logic [     31:0] rdata_o,
    input  logic [WIDTH-1:0] gpio_i,
    output logic [WIDTH-1:0] gpio_o,
    output logic [WIDTH-1:0] gpio_oe_o
);

  logic [WIDTH-1:0] meta_q, in_q, out_q, oe_q;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      meta_q <= '0;
      in_q   <= '0;
      out_q  <= '0;
      oe_q   <= '0;
    end else begin
      meta_q <= gpio_i;
      in_q   <= meta_q;
      if (we_i && addr_i == 4'h4) out_q <= wdata_i[WIDTH-1:0];
      if (we_i && addr_i == 4'h8) oe_q <= wdata_i[WIDTH-1:0];
    end
  end

  always_comb begin
    unique case (addr_i)
      4'h0:    rdata_o = 32'(in_q);
      4'h4:    rdata_o = 32'(out_q);
      4'h8:    rdata_o = 32'(oe_q);
      default: rdata_o = '0;
    endcase
  end

  assign gpio_o    = out_q;
  assign gpio_oe_o = oe_q;

  logic unused;
  assign unused = &{wdata_i[31:WIDTH]};

endmodule
