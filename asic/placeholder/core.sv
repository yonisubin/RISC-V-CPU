// Stand-in for the finished core, used only to try out the layout flow before
// the multiplier, divider and CSRs exist. It is NOT a processor: it strings the
// core's modules, a 33x33 multiplier, an iterative divider and CSR-sized
// registers together so that cell count, path depth and routing are realistic.
module core
  import rv_pkg::*;
(
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic        imem_req_o,
    output logic [31:0] imem_addr_o,
    input  logic [31:0] imem_rdata_i,
    output logic        dmem_req_o,
    output logic        dmem_we_o,
    output logic [ 3:0] dmem_be_o,
    output logic [31:0] dmem_addr_o,
    output logic [31:0] dmem_wdata_o,
    input  logic [31:0] dmem_rdata_i,
    input  logic [ 2:0] irq_i
);

  // IF, ID
  logic [31:0] pc_f, pc_d, instr_d;
  ctrl_t ctrl_d, ctrl_x, ctrl_m, ctrl_w;
  logic [31:0] imm_d, rs1_d, rs2_d, pc_x, imm_x, rs1_x, rs2_x, instr_x;
  // EX
  logic [31:0] fwd1, fwd2, op_a, op_b, alu_x, res_x, target, store_x;
  logic taken, redirect, misaligned;
  logic [3:0] be_x;
  // MEM, WB
  logic [31:0] res_m, res_w, instr_m, instr_w, pc_m, pc_w, load_m, wb_m;

  decoder u_decoder (.instr_i(instr_d), .ctrl_o(ctrl_d));
  immgen u_immgen (.instr_i(instr_d[31:7]), .sel_i(ctrl_d.imm), .imm_o(imm_d));
  regfile u_regfile (
      .clk_i, .rst_ni,
      .rs1_addr_i(instr_d[19:15]), .rs1_data_o(rs1_d),
      .rs2_addr_i(instr_d[24:20]), .rs2_data_o(rs2_d),
      .we_i(ctrl_w.rd_we), .rd_addr_i(instr_w[11:7]), .rd_data_i(res_w)
  );

  always_comb begin
    fwd1 = rs1_x;
    fwd2 = rs2_x;
    if (ctrl_m.rd_we && instr_x[19:15] == instr_m[11:7]) fwd1 = res_m;
    else if (ctrl_w.rd_we && instr_x[19:15] == instr_w[11:7]) fwd1 = res_w;
    if (ctrl_m.rd_we && instr_x[24:20] == instr_m[11:7]) fwd2 = res_m;
    else if (ctrl_w.rd_we && instr_x[24:20] == instr_w[11:7]) fwd2 = res_w;
  end
  assign op_a = ctrl_x.op_a == OP_A_PC ? pc_x : ctrl_x.op_a == OP_A_ZERO ? '0 : fwd1;
  assign op_b = ctrl_x.op_b_imm ? imm_x : fwd2;

  alu u_alu (.op_i(ctrl_x.alu_op), .a_i(op_a), .b_i(op_b), .result_o(alu_x));
  branch u_branch (.funct3_i(instr_x[14:12]), .rs1_i(fwd1), .rs2_i(fwd2), .taken_o(taken));
  store_align u_store (
      .size_i(instr_x[13:12]), .offset_i(alu_x[1:0]), .data_i(fwd2),
      .be_o(be_x), .data_o(store_x), .misaligned_o(misaligned)
  );
  load_align u_load (
      .funct3_i(instr_m[14:12]), .offset_i(res_m[1:0]), .data_i(dmem_rdata_i), .data_o(load_m)
  );

  // Single-cycle multiplier
  logic signed [32:0] ma, mb;
  logic signed [65:0] prod;
  assign ma   = $signed({fwd1[31] && instr_x[13:12] != 2'd3, fwd1});
  assign mb   = $signed({fwd2[31] && !instr_x[13], fwd2});
  assign prod = ma * mb;

  // Restoring divider
  logic [31:0] quo, dvs;
  logic [32:0] rem, diff;
  logic [ 5:0] cnt;
  logic        is_md;
  assign is_md = instr_x[6:0] == 7'b0110011 && instr_x[25];
  assign diff  = {rem[31:0], quo[31]} - {1'b0, dvs};
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      quo <= '0;
      dvs <= '0;
      rem <= '0;
      cnt <= '0;
    end else if (cnt == 0) begin
      if (is_md && instr_x[14]) begin
        quo <= fwd1[31] ? -fwd1 : fwd1;
        dvs <= fwd2[31] ? -fwd2 : fwd2;
        rem <= '0;
        cnt <= 6'd32;
      end
    end else begin
      cnt <= cnt - 6'd1;
      quo <= {quo[30:0], !diff[32]};
      rem <= diff[32] ? {rem[31:0], quo[31]} : diff;
    end
  end

  // CSR-sized state: 13 words and two 64-bit counters
  logic [31:0] csr[13];
  logic [63:0] cyc, ret;
  logic [31:0] csr_rd;
  assign csr_rd = instr_x[23:20] < 4'd13 ? csr[instr_x[23:20]] :
                  instr_x[20] ? cyc[31:0] ^ ret[63:32] : cyc[63:32] ^ ret[31:0];
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      for (int i = 0; i < 13; i++) csr[i] <= '0;
      cyc <= '0;
      ret <= '0;
    end else begin
      cyc <= cyc + 64'd1;
      ret <= ret + 64'(ctrl_w.rd_we);
      if (instr_w[6:0] == 7'b1110011 && instr_w[23:20] < 4'd13) csr[instr_w[23:20]] <= res_w;
      if (|irq_i) begin
        csr[12] <= pc_w;
        csr[11] <= {29'b0, irq_i};
      end
    end
  end

  assign res_x = instr_x[6:0] == 7'b1110011 ? csr_rd :
                 !is_md ? (ctrl_x.wb == WB_PC4 ? pc_x + 32'd4 : alu_x) :
                 instr_x[14] ? (instr_x[13] ? rem[31:0] : quo) :
                 instr_x[13:12] == 0 ? prod[31:0] : prod[63:32];
  assign wb_m     = ctrl_m.wb == WB_MEM ? load_m : res_m;
  assign redirect = ctrl_x.jalr || (ctrl_x.branch && taken) || ctrl_x.jal;
  assign target   = ctrl_x.jalr ? {alu_x[31:1], 1'b0} : pc_x + imm_x;

  assign imem_req_o   = cnt == 0;
  assign imem_addr_o  = redirect ? target : pc_f + 32'd4;
  assign dmem_req_o   = ctrl_x.load || ctrl_x.store;
  assign dmem_we_o    = ctrl_x.store && !misaligned;
  assign dmem_be_o    = be_x;
  assign dmem_addr_o  = alu_x;
  assign dmem_wdata_o = store_x;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      {pc_f, pc_d, instr_d}                              <= '0;
      {pc_x, instr_x, imm_x, rs1_x, rs2_x}               <= '0;
      {res_m, instr_m, pc_m, res_w, instr_w, pc_w}       <= '0;
      {ctrl_x, ctrl_m, ctrl_w}                           <= '0;
    end else if (cnt == 0) begin
      {pc_f, pc_d, instr_d}                 <= {imem_addr_o, pc_f, imem_rdata_i};
      {pc_x, instr_x, imm_x, rs1_x, rs2_x}  <= {pc_d, instr_d, imm_d, rs1_d, rs2_d};
      ctrl_x                                <= redirect ? '0 : ctrl_d;
      {res_m, instr_m, pc_m}                <= {res_x, instr_x, pc_x};
      ctrl_m                                <= ctrl_x;
      {res_w, instr_w, pc_w}                <= {wb_m, instr_m, pc_m};
      ctrl_w                                <= ctrl_m;
    end
  end

endmodule
