// Reset synchroniser: asserts at once, releases two clock edges after rst_ni
// goes high.
module rst_sync (
    input  logic clk_i,
    input  logic rst_ni,
    output logic rst_no
);

  // The output is an asynchronous reset made by a flip-flop, which is the point.
  /* verilator lint_off SYNCASYNCNET */
  logic [1:0] sync_q;
  /* verilator lint_on SYNCASYNCNET */

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) sync_q <= '0;
    else sync_q <= {sync_q[0], 1'b1};
  end

  assign rst_no = sync_q[1];

endmodule
