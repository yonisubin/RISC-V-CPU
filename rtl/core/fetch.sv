// Instruction fetch for a synchronous RAM.
//
// The RAM is addressed with the *next* pc, so the instruction at pc_o is on
// the RAM's output during the cycle pc_o is current. The RAM holds its output
// while no fetch is requested, which is what lets a stalled instruction wait
// there. A data access to the instruction RAM (gnt low) overrides the fetch
// and may destroy that output, so the instruction is then fetched again.
module fetch #(
    parameter logic [31:0] RESET_PC = 32'h0
) (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        stall_i,        // decode cannot take an instruction
    input  logic        redirect_i,     // discard pc_o and continue at target_i
    input  logic [31:0] target_i,
    output logic        imem_req_o,
    output logic [31:0] imem_addr_o,
    input  logic        imem_gnt_i,
    output logic        valid_o,
    output logic [31:0] pc_o
);

  logic advance;
  assign advance = valid_o && !stall_i;

  always_comb begin
    if (redirect_i) imem_addr_o = target_i;
    else if (advance) imem_addr_o = pc_o + 32'd4;
    else imem_addr_o = pc_o;
  end

  // Nothing to fetch while a valid instruction waits on the RAM's output.
  assign imem_req_o = redirect_i || advance || !valid_o;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      valid_o <= 1'b0;
      pc_o    <= RESET_PC;
    end else begin
      valid_o <= imem_gnt_i;
      pc_o    <= imem_addr_o;
    end
  end

endmodule
