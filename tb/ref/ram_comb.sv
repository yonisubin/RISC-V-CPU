// RAM with combinational reads, for the single-cycle core. Simulation only.
module ram_comb #(
    parameter  int unsigned WORDS  = 16384,
    localparam int unsigned ADDR_W = $clog2(WORDS)
) (
    input  logic              clk_i,
    input  logic [ADDR_W-1:0] fetch_addr_i,
    output logic [      31:0] fetch_rdata_o,
    input  logic              we_i,
    input  logic [       3:0] be_i,
    input  logic [ADDR_W-1:0] addr_i,
    input  logic [      31:0] wdata_i,
    output logic [      31:0] rdata_o
);

  logic [31:0] mem[WORDS]  /* verilator public_flat_rw */;

  assign fetch_rdata_o = mem[fetch_addr_i];
  assign rdata_o       = mem[addr_i];

  always_ff @(posedge clk_i) begin
    for (int i = 0; i < 4; i++) begin
      if (we_i && be_i[i]) mem[addr_i][8*i+:8] <= wdata_i[8*i+:8];
    end
  end

endmodule
