// Decoder plus immediate generator, with the control struct split into ports.
module decoder_tb
  import rv_pkg::*;
(
    input  logic [31:0] instr_i,
    output logic [31:0] imm_o,
    output logic        illegal_o,
    output logic [ 3:0] alu_op_o,
    output logic [ 1:0] op_a_o,
    output logic        op_b_imm_o,
    output logic [ 1:0] wb_o,
    output logic        rd_we_o,
    output logic        uses_rs1_o,
    output logic        uses_rs2_o,
    output logic        branch_o,
    output logic        jal_o,
    output logic        jalr_o,
    output logic        load_o,
    output logic        store_o,
    output logic        fence_i_o,
    output logic        ecall_o,
    output logic        ebreak_o,
    output logic        mret_o,
    output logic        wfi_o,
    output logic        csr_o,
    output logic        mul_o,
    output logic        div_o,
    output logic        any_o
);
  ctrl_t c;
  decoder u_decoder (
      .instr_i,
      .ctrl_o(c)
  );
  immgen u_immgen (
      .instr_i(instr_i[31:7]),
      .sel_i  (c.imm),
      .imm_o
  );
  assign illegal_o  = c.illegal;
  assign alu_op_o   = c.alu_op;
  assign op_a_o     = c.op_a;
  assign op_b_imm_o = c.op_b_imm;
  assign wb_o       = c.wb;
  assign rd_we_o    = c.rd_we;
  assign uses_rs1_o = c.uses_rs1;
  assign uses_rs2_o = c.uses_rs2;
  assign branch_o   = c.branch;
  assign jal_o      = c.jal;
  assign jalr_o     = c.jalr;
  assign load_o     = c.load;
  assign store_o    = c.store;
  assign fence_i_o  = c.fence_i;
  assign ecall_o    = c.ecall;
  assign ebreak_o   = c.ebreak;
  assign mret_o     = c.mret;
  assign wfi_o      = c.wfi;
  assign csr_o      = c.csr;
  assign mul_o      = c.mul;
  assign div_o      = c.div;

  // Set if anything other than `illegal` is non-zero.
  ctrl_t rest;
  always_comb begin
    rest         = c;
    rest.illegal = 1'b0;
  end
  assign any_o = rest != '0;
endmodule
