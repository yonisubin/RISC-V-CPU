// Single-port synchronous RAM built from SG13G2 SRAM macros. Drop-in
// replacement for the behavioural rtl/soc/sram_wrap.sv: same name, ports and
// timing. Compile one or the other.
//
// Each macro holds 2048 words. Only the addressed bank is enabled. The bank a
// read came from is remembered until the next read, and a macro keeps its
// output while it is not being read, so rdata_o holds as in the model.
module sram_wrap #(
    parameter  int unsigned WORDS  = 16384,  // multiple of 2048, at least 4096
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

  localparam int unsigned MACRO_AW = 11;
  localparam int unsigned BANKS = WORDS >> MACRO_AW;
  localparam int unsigned BANK_W = ADDR_W - MACRO_AW;

  logic [BANK_W-1:0] bank, rbank_q;
  logic [31:0] bit_mask;
  logic [31:0] bank_rdata[BANKS];

  assign bank     = addr_i[ADDR_W-1:MACRO_AW];
  assign bit_mask = {{8{be_i[3]}}, {8{be_i[2]}}, {8{be_i[1]}}, {8{be_i[0]}}};

  // No reset, like the RAM contents: nothing is valid before the first read.
  always_ff @(posedge clk_i) begin
    if (req_i && !we_i) rbank_q <= bank;
  end
  assign rdata_o = bank_rdata[rbank_q];

  for (genvar i = 0; i < BANKS; i++) begin : gen_bank
    RM_IHPSG13_1P_2048x32_c2_bm_bist u_ram (
        .A_CLK      (clk_i),
        .A_MEN      (req_i && bank == BANK_W'(i)),
        .A_WEN      (we_i),
        .A_REN      (!we_i),
        .A_ADDR     (addr_i[MACRO_AW-1:0]),
        .A_DIN      (wdata_i),
        .A_DLY      (1'b1),  // must be tied high
        .A_DOUT     (bank_rdata[i]),
        .A_BM       (bit_mask),
        .A_BIST_CLK (1'b0),
        .A_BIST_EN  (1'b0),
        .A_BIST_MEN (1'b0),
        .A_BIST_WEN (1'b0),
        .A_BIST_REN (1'b0),
        .A_BIST_ADDR('0),
        .A_BIST_DIN ('0),
        .A_BIST_BM  ('0)
    );
  end

endmodule
