// Boot ROM, built from logic cells. Generated from sw/boot/boot.S by
// sw/boot/mkrom.py (make -f sw/boot/boot.mk rom); do not edit.
//
// Same timing as sram_wrap: data follows the clock edge that takes the request
// and holds until the next one. Unused words read as 0, an illegal instruction.
module boot_rom (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        req_i,
    input  logic [ 9:0] addr_i,  // word address
    output logic [31:0] rdata_o
);

  logic [9:0] addr_q;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) addr_q <= '0;
    else if (req_i) addr_q <= addr_i;
  end

  always_comb begin
    unique case (addr_q)
      10'h000: rdata_o = 32'h20000437;
      10'h001: rdata_o = 32'hedb884b7;
      10'h002: rdata_o = 32'h32048493;
      10'h003: rdata_o = 32'h00842983;
      10'h004: rdata_o = 32'h00a99993;
      10'h005: rdata_o = 32'h05200513;
      10'h006: rdata_o = 32'h0c8000ef;
      10'h007: rdata_o = 32'h0b8000ef;
      10'h008: rdata_o = 32'hfe050ee3;
      10'h009: rdata_o = 32'h00042503;
      10'h00a: rdata_o = 32'h0a500293;
      10'h00b: rdata_o = 32'hfe5518e3;
      10'h00c: rdata_o = 32'hfff00913;
      10'h00d: rdata_o = 32'h108000ef;
      10'h00e: rdata_o = 32'h00058a13;
      10'h00f: rdata_o = 32'h100000ef;
      10'h010: rdata_o = 32'h00058a93;
      10'h011: rdata_o = 32'hefff02b7;
      10'h012: rdata_o = 32'h0142f2b3;
      10'h013: rdata_o = 32'h06029263;
      10'h014: rdata_o = 32'h010a1293;
      10'h015: rdata_o = 32'h0102d293;
      10'h016: rdata_o = 32'h00010337;
      10'h017: rdata_o = 32'h40530333;
      10'h018: rdata_o = 32'h05536863;
      10'h019: rdata_o = 32'h000a8b13;
      10'h01a: rdata_o = 32'h000b0c63;
      10'h01b: rdata_o = 32'h088000ef;
      10'h01c: rdata_o = 32'h00aa0023;
      10'h01d: rdata_o = 32'h001a0a13;
      10'h01e: rdata_o = 32'hfffb0b13;
      10'h01f: rdata_o = 32'hfedff06f;
      10'h020: rdata_o = 32'h0bc000ef;
      10'h021: rdata_o = 32'hdebb22b7;
      10'h022: rdata_o = 32'h0e328293;
      10'h023: rdata_o = 32'h02591263;
      10'h024: rdata_o = 32'h04b00513;
      10'h025: rdata_o = 32'hf80a92e3;
      10'h026: rdata_o = 32'h048000ef;
      10'h027: rdata_o = 32'h00442283;
      10'h028: rdata_o = 32'h0022f293;
      10'h029: rdata_o = 32'hfe028ce3;
      10'h02a: rdata_o = 32'h0000100f;
      10'h02b: rdata_o = 32'h00000067;
      10'h02c: rdata_o = 32'h00098393;
      10'h02d: rdata_o = 32'h020000ef;
      10'h02e: rdata_o = 32'h00051a63;
      10'h02f: rdata_o = 32'hfff38393;
      10'h030: rdata_o = 32'hfe039ae3;
      10'h031: rdata_o = 32'h04500513;
      10'h032: rdata_o = 32'hf51ff06f;
      10'h033: rdata_o = 32'h00042503;
      10'h034: rdata_o = 32'hfe1ff06f;
      10'h035: rdata_o = 32'h00442503;
      10'h036: rdata_o = 32'h00157513;
      10'h037: rdata_o = 32'h00008067;
      10'h038: rdata_o = 32'h00442283;
      10'h039: rdata_o = 32'h0022f293;
      10'h03a: rdata_o = 32'hfe028ce3;
      10'h03b: rdata_o = 32'h00a42023;
      10'h03c: rdata_o = 32'h00008067;
      10'h03d: rdata_o = 32'h00098393;
      10'h03e: rdata_o = 32'h00442283;
      10'h03f: rdata_o = 32'h0012f293;
      10'h040: rdata_o = 32'h00029863;
      10'h041: rdata_o = 32'hfff38393;
      10'h042: rdata_o = 32'hfe0398e3;
      10'h043: rdata_o = 32'hfa5ff06f;
      10'h044: rdata_o = 32'h00042503;
      10'h045: rdata_o = 32'h00a94933;
      10'h046: rdata_o = 32'h00800293;
      10'h047: rdata_o = 32'h00197313;
      10'h048: rdata_o = 32'h40600333;
      10'h049: rdata_o = 32'h00937333;
      10'h04a: rdata_o = 32'h00195913;
      10'h04b: rdata_o = 32'h00694933;
      10'h04c: rdata_o = 32'hfff28293;
      10'h04d: rdata_o = 32'hfe0294e3;
      10'h04e: rdata_o = 32'h00008067;
      10'h04f: rdata_o = 32'h00008b93;
      10'h050: rdata_o = 32'h00400e13;
      10'h051: rdata_o = 32'hfb1ff0ef;
      10'h052: rdata_o = 32'h0085d593;
      10'h053: rdata_o = 32'h01851513;
      10'h054: rdata_o = 32'h00a5e5b3;
      10'h055: rdata_o = 32'hfffe0e13;
      10'h056: rdata_o = 32'hfe0e16e3;
      10'h057: rdata_o = 32'h000b8067;
      default: rdata_o = 32'h00000000;
    endcase
  end

endmodule
