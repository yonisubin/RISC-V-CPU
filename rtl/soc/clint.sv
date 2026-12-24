// Machine timer and software interrupt, at the standard CLINT offsets.
//
//   0x0000  msip       bit 0
//   0x4000  mtimecmp   low half, high half at +4; resets to all ones
//   0xBFF8  mtime      low half, high half at +4; counts microseconds
//
// Other offsets read as 0 and ignore writes.
module clint #(
    parameter int unsigned CLK_HZ = 50_000_000  // a multiple of 1 MHz
) (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        we_i,
    input  logic [15:0] addr_i,
    input  logic [31:0] wdata_i,
    output logic [31:0] rdata_o,
    output logic [63:0] mtime_o,
    output logic        irq_timer_o,
    output logic        irq_software_o
);

  localparam int unsigned DIV = CLK_HZ / 1_000_000;
  localparam int unsigned DIV_W = DIV > 1 ? $clog2(DIV) : 1;

  logic [DIV_W-1:0] presc_q;
  logic tick, msip_q;
  logic [63:0] mtime_q, mtime_d, mtimecmp_q;

  assign tick = presc_q == DIV_W'(DIV - 1);

  // A write to one half of mtime does not lose a carry into the other.
  always_comb begin
    mtime_d = mtime_q + 64'(tick);
    if (we_i && addr_i == 16'hBFF8) mtime_d[31:0] = wdata_i;
    if (we_i && addr_i == 16'hBFFC) mtime_d[63:32] = wdata_i;
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      presc_q    <= '0;
      mtime_q    <= '0;
      mtimecmp_q <= '1;
      msip_q     <= 1'b0;
    end else begin
      presc_q <= tick ? '0 : presc_q + 1'b1;
      mtime_q <= mtime_d;
      if (we_i && addr_i == 16'h4000) mtimecmp_q[31:0] <= wdata_i;
      if (we_i && addr_i == 16'h4004) mtimecmp_q[63:32] <= wdata_i;
      if (we_i && addr_i == 16'h0000) msip_q <= wdata_i[0];
    end
  end

  always_comb begin
    unique case (addr_i)
      16'h0000: rdata_o = {31'b0, msip_q};
      16'h4000: rdata_o = mtimecmp_q[31:0];
      16'h4004: rdata_o = mtimecmp_q[63:32];
      16'hBFF8: rdata_o = mtime_q[31:0];
      16'hBFFC: rdata_o = mtime_q[63:32];
      default:  rdata_o = '0;
    endcase
  end

  assign mtime_o        = mtime_q;
  assign irq_timer_o    = mtime_q >= mtimecmp_q;
  assign irq_software_o = msip_q;

endmodule
