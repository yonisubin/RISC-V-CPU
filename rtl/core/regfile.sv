// 32 x 32-bit register file: two combinational read ports, one write port.
// x0 always reads as zero.
module regfile #(
    // Forward a value being written to a read of the same register in the same
    // cycle. The pipeline needs this; a single-cycle core must turn it off, as
    // its write data depends on its read data.
    parameter bit BYPASS = 1'b1
) (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic [ 4:0] rs1_addr_i,
    output logic [31:0] rs1_data_o,
    input  logic [ 4:0] rs2_addr_i,
    output logic [31:0] rs2_data_o,
    input  logic        we_i,
    input  logic [ 4:0] rd_addr_i,
    input  logic [31:0] rd_data_i
);

  logic [31:0] regs[1:31];

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      for (int i = 1; i < 32; i++) regs[i] <= '0;
    end else if (we_i && rd_addr_i != '0) begin
      regs[rd_addr_i] <= rd_data_i;
    end
  end

  always_comb begin
    if (rs1_addr_i == '0) rs1_data_o = '0;
    else if (BYPASS && we_i && rd_addr_i == rs1_addr_i) rs1_data_o = rd_data_i;
    else rs1_data_o = regs[rs1_addr_i];

    if (rs2_addr_i == '0) rs2_data_o = '0;
    else if (BYPASS && we_i && rd_addr_i == rs2_addr_i) rs2_data_o = rd_data_i;
    else rs2_data_o = regs[rs2_addr_i];
  end

endmodule
