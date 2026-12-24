// Memory map of docs/SPEC.md as riscv-formal's PMA module. It is written out
// again here, not shared with the RTL, so that a wrong map in the core shows.
module formal_map (
    input  [31:0] address,
    input  [ 1:0] log2len,
    output        R,
    output        W,
    output        X,
    output        IO
);
  wire iram = address[31:16] == 16'h0000;
  wire rom = address[31:12] == 20'h0001_0;
  wire dram = address[31:16] == 16'h1000;
  assign IO = address[31:16] == 16'h0200 || address[31:12] == 20'h2000_0 ||
              address[31:12] == 20'h2000_1;
  assign R = iram || rom || dram || IO;
  assign W = iram || dram || IO;
  assign X = iram || rom;
endmodule

// Accesses narrower than a word to a peripheral are access faults. The PMA
// module cannot express that: riscv-formal's log2len says 2 for a byte in lane
// 2 or 3. This decodes the retired instruction instead and drives the
// mem_fault signals, which demand a trap. Nothing here comes from the core's
// own trap decision.
module formal_subword_io (
    input         valid,
    input  [31:0] insn,
    input  [31:0] rs1_rdata,
    output        fault,
    output [31:0] addr,
    output [ 3:0] rmask,
    output [ 3:0] wmask
);
  wire load = insn[6:0] == 7'b0000011 && insn[14:12] != 3'b011 && insn[14:12] < 3'b110;
  wire store = insn[6:0] == 7'b0100011 && insn[14:12] < 3'b011;
  wire [31:0] ea = rs1_rdata +
      (store ? {{20{insn[31]}}, insn[31:25], insn[11:7]} : {{20{insn[31]}}, insn[31:20]});
  wire half = insn[13:12] == 2'b01;
  wire io;
  formal_map u_map (.address(ea), .log2len(2'd0), .R(), .W(), .X(), .IO(io));
  assign fault = valid && (load || store) && !insn[13] && !(half && ea[0]) && io;
  assign addr  = {ea[31:2], 2'b00};
  wire [3:0] lanes = (half ? 4'b0011 : 4'b0001) << ea[1:0];
  assign rmask = fault && load ? lanes : 4'b0000;
  assign wmask = fault && store ? lanes : 4'b0000;
endmodule
