// Single-port synchronous RAM with byte enables. This is the only module that
// instantiates memory, so the behavioural model below can be swapped for the
// process SRAM macros without touching anything else.
//
// An access presented at a rising edge returns read data after that edge.
// rdata_o holds its value while no read is requested, including during writes.
module sram_wrap #(
    parameter  int unsigned WORDS  = 16384,
    localparam int unsigned ADDR_W = $clog2(WORDS)
) (
    input  logic              clk_i,
    input  logic              req_i,
    input  logic              we_i,
    input  logic [       3:0] be_i,
    input  logic [ADDR_W-1:0] addr_i,   // word address
    input  logic [      31:0] wdata_i,
    output logic [      31:0] rdata_o
);

  // Public so the simulator can preload programs and randomise power-up state.
  logic [31:0] mem[WORDS]  /* verilator public_flat_rw */;

  always_ff @(posedge clk_i) begin
    if (req_i) begin
      if (we_i) begin
        for (int i = 0; i < 4; i++) begin
          if (be_i[i]) mem[addr_i][8*i+:8] <= wdata_i[8*i+:8];
        end
      end else begin
        rdata_o <= mem[addr_i];
      end
    end
  end

endmodule
