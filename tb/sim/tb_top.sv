// Simulation top level. For now it holds only the two memories, with their
// ports driven by the C++ harness; the core is added here in M1.
module tb_top (
    input  logic        clk_i,
    input  logic        imem_req_i,
    input  logic [13:0] imem_addr_i,
    output logic [31:0] imem_rdata_o,
    input  logic        dmem_req_i,
    input  logic [13:0] dmem_addr_i,
    output logic [31:0] dmem_rdata_o
);

  sram_wrap #(.WORDS(16384)) u_imem (
      .clk_i,
      .req_i  (imem_req_i),
      .we_i   (1'b0),
      .be_i   ('0),
      .addr_i (imem_addr_i),
      .wdata_i('0),
      .rdata_o(imem_rdata_o)
  );

  sram_wrap #(.WORDS(16384)) u_dmem (
      .clk_i,
      .req_i  (dmem_req_i),
      .we_i   (1'b0),
      .be_i   ('0),
      .addr_i (dmem_addr_i),
      .wdata_i('0),
      .rdata_o(dmem_rdata_o)
  );

endmodule
