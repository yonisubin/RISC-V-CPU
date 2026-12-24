// Instruction and data RAM behind the core's two ports.
//
// Both RAMs are reachable from the data port. The instruction RAM has a single
// port, so a data access there takes priority and the fetch is not granted.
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
    output logic [31:0] dmem_rdata_o
);

  localparam int unsigned WORDS = 16384;  // 64 KiB each

  logic fetch_ok, d_sel_imem, d_sel_dmem, d_use_imem;
  assign fetch_ok   = imem_addr_i[31:16] == 16'h0000;
  assign d_sel_imem = dmem_addr_i[31:16] == 16'h0000;
  assign d_sel_dmem = dmem_addr_i[31:16] == 16'h1000;
  assign dmem_err_o = !d_sel_imem && !d_sel_dmem;
  assign d_use_imem = dmem_req_i && d_sel_imem;
  assign imem_gnt_o = !d_use_imem;

  logic [31:0] i_rdata, d_rdata;

  sram_wrap #(
      .WORDS(WORDS)
  ) u_imem (
      .clk_i,
      .req_i  (d_use_imem || imem_req_i),
      .we_i   (d_use_imem && dmem_we_i),
      .be_i   (dmem_be_i),
      .addr_i (d_use_imem ? dmem_addr_i[15:2] : imem_addr_i[15:2]),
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
      .addr_i (dmem_addr_i[15:2]),
      .wdata_i(dmem_wdata_i),
      .rdata_o(d_rdata)
  );

  // Which RAM the read data belongs to, and whether the last fetch was legal.
  logic rsel_imem_q, fetch_err_q;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      rsel_imem_q <= 1'b0;
      fetch_err_q <= 1'b0;
    end else begin
      if (dmem_req_i) rsel_imem_q <= d_sel_imem;
      if (imem_req_i && imem_gnt_o) fetch_err_q <= !fetch_ok;
    end
  end

  assign imem_rdata_o = i_rdata;
  assign imem_err_o   = fetch_err_q;
  assign dmem_rdata_o = rsel_imem_q ? i_rdata : d_rdata;

  logic unused;
  assign unused = &{imem_addr_i[1:0], dmem_addr_i[1:0]};

endmodule
