// rtl/soc/memory.sv with 256 KiB per RAM, for the few certification tests that do
// not fit the chip. Same ports and timing. There is no boot ROM: the instruction
// RAM covers its addresses. Simulation only.
module memory (
    input logic clk_i,
    input logic rst_ni,

    input  logic        imem_req_i,
    input  logic [31:0] imem_addr_i,
    output logic        imem_gnt_o,
    output logic [31:0] imem_rdata_o,
    output logic        imem_err_o,

    input  logic        dmem_req_i,
    input  logic        dmem_we_i,
    input  logic [ 3:0] dmem_be_i,
    input  logic [31:0] dmem_addr_i,
    input  logic [31:0] dmem_wdata_i,
    output logic        dmem_err_o,
    output logic        dmem_mmio_o,
    output logic [31:0] dmem_rdata_o
);

  localparam int unsigned WORDS = 65536;  // 256 KiB each

  logic fetch_ok, d_sel_imem, d_sel_dmem, d_use_imem;
  assign fetch_ok   = imem_addr_i[31:18] == '0;
  assign d_sel_imem = dmem_addr_i[31:18] == '0;
  assign d_sel_dmem = dmem_addr_i[31:18] == 14'(32'h1000_0000 >> 18);
  assign dmem_mmio_o = dmem_addr_i[31:16] == 16'h0200 || dmem_addr_i[31:13] == 19'(32'h2000_0000 >> 13);
  assign dmem_err_o = !d_sel_imem && !d_sel_dmem && !dmem_mmio_o;
  // As in the real one, a request must do nothing when either is set.
  assign d_use_imem = dmem_req_i && d_sel_imem;
  assign imem_gnt_o = !d_use_imem;

  // One access per cycle to the instruction side.
  logic i_req;
  logic [17:2] i_addr;
  assign i_req     = d_use_imem || imem_req_i;
  assign i_addr    = d_use_imem ? dmem_addr_i[17:2] : imem_addr_i[17:2];

  logic [31:0] i_rdata, d_rdata;

  sram_wrap #(
      .WORDS(WORDS)
  ) u_imem (
      .clk_i,
      .req_i  (i_req),
      .we_i   (d_use_imem && dmem_we_i),
      .be_i   (dmem_be_i),
      .addr_i (i_addr),
      .wdata_i(dmem_wdata_i),
      .rdata_o(i_rdata)
  );

  sram_wrap #(
      .WORDS(WORDS)
  ) u_dmem (
      .clk_i,
      .req_i  (dmem_req_i && d_sel_dmem),
      .we_i   (dmem_we_i),
      .be_i   (dmem_be_i),
      .addr_i (dmem_addr_i[17:2]),
      .wdata_i(dmem_wdata_i),
      .rdata_o(d_rdata)
  );

  // Which memory the read data belongs to, and whether the last fetch was legal.
  logic dsel_iram_q, dsel_dram_q, fetch_err_q;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      dsel_iram_q <= 1'b0;
      dsel_dram_q <= 1'b0;
      fetch_err_q <= 1'b0;
    end else begin
      dsel_iram_q <= dmem_req_i && d_sel_imem;
      dsel_dram_q <= dmem_req_i && d_sel_dmem;
      if (imem_req_i && imem_gnt_o) fetch_err_q <= !fetch_ok;
    end
  end

  assign imem_rdata_o = i_rdata;
  assign imem_err_o   = fetch_err_q;
  assign dmem_rdata_o = ({32{dsel_iram_q}} & i_rdata) | ({32{dsel_dram_q}} & d_rdata);

  logic unused;
  assign unused = &{imem_addr_i[1:0], dmem_addr_i[1:0]};

endmodule
